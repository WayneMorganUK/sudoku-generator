# test_techniques.py
"""
Soundness test for the human solver's techniques.

For every puzzle we know the true solution, so a technique is *unsound* if it ever
removes the true digit from a cell's candidates (or places a wrong digit).

Two checks are run per puzzle:
  1. a normal full solve, validating after every single step;
  2. snapshots of the solver's mid-solve pencil marks, on which EVERY technique is run
     to exhaustion - this exercises rare techniques the normal solve order never reaches.

Usage:  python test_techniques.py [number_of_random_puzzles] [technique,technique,...]
        (default 100 puzzles; the optional list limits the snapshot phase to those
         find_* methods, e.g.  python test_techniques.py 40 find_grouped_aic,find_als_chain)
Exit code is 1 if any technique is unsound.
"""
import collections
import copy
import json
import os
import re
import sys
from multiprocessing import Pool

from generator import make_minimal_puzzle
from human_solver import AdvancedHumanSolver

ALL_TECHNIQUES = sorted(n for n in dir(AdvancedHumanSolver) if n.startswith("find_"))
SNAPSHOT_EVERY = 6      # take a snapshot every N solver steps
MAX_SNAPSHOTS = 8       # per puzzle


def to_grid(s):
    return [[int(ch) for ch in s[r * 9:(r + 1) * 9]] for r in range(9)]


def label_of(step):
    head = step.split(":")[0]
    return re.sub(r" \(\d+ links\)", "", head)    # keep e.g. "Unique Rectangle (Type 4)" distinct


def violation(solver, solution):
    """Returns a description if the solver state contradicts the solution, else None."""
    for r in range(9):
        for c in range(9):
            if solver.board[r][c]:
                if solver.board[r][c] != solution[r][c]:
                    return f"wrong placement at {(r, c)}"
            elif solution[r][c] not in solver.candidates[r][c]:
                return f"true digit {solution[r][c]} removed at {(r, c)}"
    return None


def test_puzzle(item):
    puzzle, solution_str, snapshot_techniques = item
    solution = to_grid(solution_str)
    fired, unsound = collections.Counter(), collections.Counter()
    snapshots = []

    solver = AdvancedHumanSolver(to_grid(puzzle))
    steps_taken = [0]

    for name in ALL_TECHNIQUES:
        original = getattr(solver, name)

        def wrapped(original=original):
            before = len(solver.log_steps)
            result = original()
            if result:
                step = solver.log_steps[-1]
                fired[("solve", label_of(step))] += 1
                if violation(solver, solution):
                    unsound[label_of(step)] += 1
                    raise StopIteration
                steps_taken[0] += 1
                if steps_taken[0] % SNAPSHOT_EVERY == 0 and len(snapshots) < MAX_SNAPSHOTS:
                    snapshots.append((copy.deepcopy(solver.board), copy.deepcopy(solver.candidates)))
            return result
        setattr(solver, name, wrapped)

    try:
        solver.solve_logically()
    except StopIteration:
        pass

    # Run every technique to exhaustion on each snapshot
    for board, candidates in snapshots:
        for name in snapshot_techniques:
            probe = AdvancedHumanSolver(to_grid(puzzle))
            probe.board, probe.candidates = copy.deepcopy(board), copy.deepcopy(candidates)
            for _ in range(40):
                if not getattr(probe, name)():
                    break
                step = probe.log_steps[-1]
                fired[("snapshot", label_of(step))] += 1
                if violation(probe, solution):
                    unsound[label_of(step)] += 1
                    break
    return fired, unsound


def build_puzzles(n_random, techniques):
    items = []
    path = "human_solved_puzzles_00001.json"       # includes puzzles older versions couldn't finish
    if os.path.exists(path):
        items += [(x["puzzle"], x["solution"], techniques) for x in json.load(open(path))]
    for _ in range(n_random):
        p, s, _clues = make_minimal_puzzle()
        items.append((p, s, techniques))
    return items


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    snapshot_techniques = ALL_TECHNIQUES
    if len(sys.argv) > 2:
        snapshot_techniques = [t.strip() for t in sys.argv[2].split(",")]
        unknown = [t for t in snapshot_techniques if t not in ALL_TECHNIQUES]
        if unknown:
            sys.exit(f"Unknown technique(s): {unknown}")
    items = build_puzzles(n, snapshot_techniques)
    print(f"Testing {len(items)} puzzles; {len(snapshot_techniques)} techniques on snapshots...")

    fired, unsound = collections.Counter(), collections.Counter()
    with Pool() as pool:
        for f, u in pool.imap_unordered(test_puzzle, items, chunksize=2):
            fired.update(f)
            unsound.update(u)

    totals = collections.Counter()
    for (_, label), count in fired.items():
        totals[label] += count
    print("\nTimes each technique fired (normal solves + snapshots):")
    for label, count in totals.most_common():
        flag = "   <-- UNSOUND" if unsound[label] else ""
        print(f"  {count:6d}  {label}{flag}")

    if unsound:
        print("\nUNSOUND techniques:", dict(unsound))
        sys.exit(1)
    print("\nAll techniques sound: no true solution digit was ever removed.")
