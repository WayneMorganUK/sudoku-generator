# trace_dump.py
"""Dump step-by-step solver traces for testing the JavaScript port of the solver.

For every puzzle the Python solver (human_solver.AdvancedHumanSolver) is run, and after each
logged step the change in its board and candidates is recorded:

    {"technique": "X-Wing", "text": "...", "placed": [[r, c, digit]], "elim": [[r, c, digit]]}

`elim` only lists *explicit* eliminations: candidates removed from the peers of a newly placed
digit (and the placed cell's own candidates) are implied by the placement and left out, because
the JavaScript solver applies those itself.

Usage:
    python trace_dump.py puzzles_100.json traces.json --easy 4 --medium 4 --hard 6 --expert 10

The input is a list of puzzles in the pipeline.py JSON format. Output goes to the given path,
typically sk3_sudoku/src/lib/solver/__fixtures__/traces.json.gz (a .gz extension compresses).

Snapshot mode (--snapshots PATH) additionally writes mid-solve states together with what every
technique in PORTED_TECHNIQUES returns when run on that state on its own. This exercises each
technique far more widely than a single solve path does:

    python trace_dump.py puzzles_100.json traces.json --easy 4 --medium 4 --hard 6 --expert 10 \
        --snapshots snapshots.json.gz --snap-every 3
"""
import argparse
import gzip
import json
import sys

from human_solver import AdvancedHumanSolver

# Python technique methods that have a JavaScript port (src/lib/solver); add names as they are ported.
PORTED_TECHNIQUES = [
    "find_naked_singles", "find_hidden_singles", "find_pointing_candidates", "find_box_line_reductions",
    "find_naked_subsets", "find_hidden_subsets", "find_naked_quads", "find_x_wing", "find_swordfish",
    "find_jellyfish", "find_squirmbag", "find_xy_wing", "find_xyz_wing", "find_w_wing",
    "find_skyscraper", "find_two_string_kite", "find_empty_rectangle", "find_chute_remote_pair",
    "find_rectangle_elimination", "find_unique_rectangle_type1", "find_bug_plus_one",
    "find_simple_colouring", "find_xy_chain", "find_3d_medusa", "find_unique_rectangle_variants",
    "find_hidden_rectangle", "find_avoidable_rectangle", "find_extended_unique_rectangle",
    "find_bug_variants", "find_als_xz", "find_aic", "find_finned_x_wing", "find_finned_fish",
    "find_sue_de_coq", "find_grouped_aic", "find_als_chain",
]

# Chain searches are slow on positions with many candidates, so they are only run (and only
# expected to match) on states with at most this many candidates in total.
HEAVY_TECHNIQUES = {"find_aic", "find_grouped_aic", "find_als_chain"}
HEAVY_MAX_CANDIDATES = 110


def same_box(r1, c1, r2, c2):
    return r1 // 3 == r2 // 3 and c1 // 3 == c2 // 3


class TraceList(list):
    """A log_steps replacement that snapshots the solver state every time a step is logged."""

    def __init__(self, solver):
        super().__init__()
        self.solver = solver
        self.records = []
        self._snapshot()

    def _snapshot(self):
        s = self.solver
        self.prev_board = [row[:] for row in s.board]
        self.prev_cands = [[set(cell) for cell in row] for row in s.candidates]

    def append(self, message):
        super().append(message)
        s = self.solver
        placed = []
        for r in range(9):
            for c in range(9):
                if s.board[r][c] != self.prev_board[r][c]:
                    placed.append([r, c, s.board[r][c]])
        placed_at = {(r, c): d for r, c, d in placed}

        elim = []
        for r in range(9):
            for c in range(9):
                if (r, c) in placed_at:
                    continue  # the placed cell's own candidates are cleared by the placement
                for d in sorted(self.prev_cands[r][c] - s.candidates[r][c]):
                    implied = any(
                        d == pd and (pr == r or pc == c or same_box(pr, pc, r, c))
                        for (pr, pc), pd in placed_at.items()
                    )
                    if not implied:
                        elim.append([r, c, d])

        self.records.append({
            "technique": message.split(":", 1)[0].strip(),
            "text": message,
            "placed": placed,
            "elim": elim,
        })
        self._snapshot()


def mask(cell):
    return sum(1 << (d - 1) for d in cell)


def capture(solver):
    """Plain-data copy of the solver state."""
    return {
        "values": "".join(str(solver.board[r][c]) for r in range(9) for c in range(9)),
        "cands": [mask(solver.candidates[r][c]) for r in range(9) for c in range(9)],
        "givens": "".join("1" if (r, c) in solver.givens else "0" for r in range(9) for c in range(9)),
    }


def restore(snapshot):
    solver = AdvancedHumanSolver([[0] * 9 for _ in range(9)])
    values = snapshot["values"]
    solver.board = [[int(values[r * 9 + c]) for c in range(9)] for r in range(9)]
    solver.candidates = [
        [{d for d in range(1, 10) if snapshot["cands"][r * 9 + c] >> (d - 1) & 1} for c in range(9)]
        for r in range(9)
    ]
    solver.givens = {(r, c) for r in range(9) for c in range(9) if snapshot["givens"][r * 9 + c] == "1"}
    return solver


def run_technique(snapshot, name):
    """Run one technique on a copy of the state; return its step record or None."""
    solver = restore(snapshot)
    solver.log_steps = TraceList(solver)
    fired = getattr(solver, name)()
    return solver.log_steps.records[0] if fired and solver.log_steps.records else None


def snapshot_cases(item, every):
    """Mid-solve states of one puzzle plus the result of each ported technique on each state."""
    grid = [[int(ch) for ch in item["puzzle"][r * 9:(r + 1) * 9]] for r in range(9)]
    solver = AdvancedHumanSolver(grid)
    log = TraceList(solver)
    solver.log_steps = log
    states = [capture(solver)]

    original_append = log.append

    def append(message):
        original_append(message)
        if len(log.records) % every == 0:
            states.append(capture(solver))

    log.append = append
    solver.solve_logically()

    cases = []
    for state in states:
        expect = {}
        skipped = []
        total_candidates = sum(bin(m).count("1") for m in state["cands"])
        for name in PORTED_TECHNIQUES:
            if name in HEAVY_TECHNIQUES and total_candidates > HEAVY_MAX_CANDIDATES:
                skipped.append(name)
                continue
            record = run_technique(state, name)
            if record:
                expect[name] = record
        cases.append({"puzzle": item["id"], **state, "expect": expect, "skipped": skipped})
    return cases


def trace_puzzle(item):
    grid = [[int(ch) for ch in item["puzzle"][r * 9:(r + 1) * 9]] for r in range(9)]
    solver = AdvancedHumanSolver(grid)
    solver.log_steps = TraceList(solver)
    solved, _ = solver.solve_logically()
    return {
        "id": item["id"],
        "difficulty": item["difficulty"],
        "puzzle": item["puzzle"],
        "solution": item["solution"],
        "solved": solved,
        "steps": solver.log_steps.records,
    }


def write_json(path, data):
    """Write compact JSON; paths ending in .gz are gzip-compressed."""
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "wt", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input")
    parser.add_argument("output")
    for tier in ("easy", "medium", "hard", "expert"):
        parser.add_argument(f"--{tier}", type=int, default=0, help=f"how many {tier} puzzles to include")
    parser.add_argument("--snapshots", help="also write per-technique snapshot cases to this path")
    parser.add_argument("--snap-every", type=int, default=6, help="snapshot after every N logged steps")
    args = parser.parse_args()

    puzzles = json.load(open(args.input, encoding="utf-8"))
    chosen = []
    for tier in ("easy", "medium", "hard", "expert"):
        chosen += [p for p in puzzles if p["difficulty"] == tier][: getattr(args, tier)]

    traces = [trace_puzzle(p) for p in chosen]
    for t in traces:
        print(f"{t['id']} {t['difficulty']:<7} steps={len(t['steps']):>3} solved={t['solved']}")
    write_json(args.output, traces)
    print(f"wrote {len(traces)} traces to {args.output}")

    if args.snapshots:
        cases = [case for p in chosen for case in snapshot_cases(p, args.snap_every)]
        fired = {}
        for case in cases:
            for name in case["expect"]:
                fired[name] = fired.get(name, 0) + 1
        write_json(args.snapshots, cases)
        print(f"wrote {len(cases)} snapshot states to {args.snapshots}")
        for name in PORTED_TECHNIQUES:
            print(f"  {name:<30} fired on {fired.get(name, 0)} states")


if __name__ == "__main__":
    main()
