# Sudoku Generator

A Python toolchain that generates **minimal Sudoku puzzles** (every clue is load-bearing, and the solution is unique), then **grades them by the human techniques needed to solve them**. It can export the results as JSON or as a SQL seed file for Cloudflare D1 / SQLite.

It uses the standard library only, so there is nothing to `pip install`.

## How it works

```
generator.py ──► main.py ──────────► minimal_puzzles.json ──► process_puzzles.py ──► human_solved_puzzles.json
     │
     └────────► pipeline.py ───────► puzzles_database.json ──► make_sql.py ──────────► seed_puzzles.sql
                  (generate + grade                                                      (DROP/CREATE + INSERTs)
                   + filter in one pass)
```

1. **Generate a solved grid.** `generator.py` shuffles the digits 1–9 for the first row and builds the other eight rows by shifting it (the classic `3*(r%3) + r//3` pattern). It then shuffles rows within bands, the bands, and the same for columns (via transposes), so grids come out structurally varied.
2. **Carve out clues.** Cells are visited in random order and each is blanked. If the puzzle no longer has exactly one solution, the clue goes back. When the pass finishes, the puzzle is *minimal*.
3. **Check uniqueness.** `solver.py` is a bitmask backtracking solver that counts solutions and stops at 2.
4. **Grade by human logic.** `human_solver.py` (`AdvancedHumanSolver`) solves with pencil-mark logic only, never guessing, and logs each step. It tries techniques cheapest-first, tier by tier, so the logged path uses the simplest technique that works. Each tier is also a difficulty grade (see step 5):

   | Tier | Grade | Techniques |
   |---|---|---|
   | 1 | easy | Naked Singles, Hidden Singles |
   | 2 | medium | Pointing Pairs/Triples, Box-Line Reduction, Naked and Hidden Pairs/Triples |
   | 3 | hard | BUG+1, X-Wing, Chute Remote Pairs, Unique Rectangle type 1, XY-Wing, Rectangle Elimination, W-Wing, Skyscraper, 2-String Kite, Empty Rectangle, Simple Colouring, Naked and Hidden Quads, Swordfish, XYZ-Wing |
   | 4 | expert | XY-Chain, 3D Medusa, Unique Rectangle types 2-6, Hidden Rectangle, Avoidable Rectangle, Extended Unique Rectangle (6 and 8 cell loops), BUG types 2-4, Jellyfish, ALS-XZ, AIC (alternating inference chains up to 11 links), Finned X-Wing, Finned/Sashimi Swordfish and Jellyfish, Sue de Coq, Squirmbag, Grouped AIC (group nodes, also covers X-Cycle loops), ALS-XY-Wing and ALS Chains (up to 4 sets) |

   The Unique Rectangle family, Hidden Rectangle, Avoidable Rectangle, Extended Unique Rectangle and the BUG techniques rely on every puzzle having exactly one solution, which the generator guarantees.

5. **Assign difficulty.** `grading.py` labels each puzzle by the *hardest* technique on its solution path, using the explicit technique-to-tier table in that file (a technique that isn't listed counts as expert). The tiers follow SudokuWiki's strategy groups: easy = singles; medium = its pairs/pointing/triples group; hard = its "Tough" group plus Skyscraper, 2-String Kite and Empty Rectangle; expert = its "Diabolical" and "Extreme" groups. Puzzles the solver can't finish without guessing are discarded and regenerated.

## Files

| File | Purpose |
|---|---|
| `solver.py` | `BitmaskSolver`: fast solution counter used for uniqueness checks |
| `generator.py` | `make_minimal_puzzle()` returns `(puzzle, solution, clue_count)` |
| `human_solver.py` | `AdvancedHumanSolver`: logic-only solver that returns `(solved, steps)` |
| `extra_techniques.py` | Skyscraper, 2-String Kite, Empty Rectangle and AIC, mixed into the solver |
| `advanced_techniques.py` | Unique Rectangle types 2-6, Hidden/Avoidable Rectangle, Sue de Coq, Finned/Sashimi fish, mixed into the solver |
| `chain_techniques.py` | Grouped AIC, ALS-XY-Wing / ALS Chains, BUG types 2-4, Extended Unique Rectangle, mixed into the solver |
| `test_techniques.py` | Soundness test: checks that no technique ever removes a true solution digit |
| `main.py` | Quick multi-core generation, difficulty by clue count only → `minimal_puzzles.json` |
| `process_puzzles.py` | Grades `minimal_puzzles.json` → `human_solved_puzzles.json` (adds `diabolical` for unsolved) |
| `grading.py` | `grade_steps()`: the technique-to-tier table that decides easy / medium / hard / expert |
| `trace_dump.py` | Records the solver's step-by-step output as test fixtures for the JavaScript port (see below) |
| `pipeline.py` | **Main production script.** Generate, grade and filter in parallel → `puzzles_database.json` |
| `run.cmd` | Launcher: checks/creates the venv, then runs `pipeline.py` |
| `make_sql.py` | Converts `puzzles_database.json` → `seed_puzzles.sql` |

### Data files

| File | Contents |
|---|---|
| `puzzles_100.json`, `puzzles_100.sql` | The 100 puzzles currently live in the D1 `puzzles` table (59 easy / 16 medium / 11 hard / 14 expert), generated 2026-11-28 and regraded with `grading.py`. The `.sql` was built without `--append`, so it drops and rebuilds the table |
| `d1_backup_2026-11-28.sql` | Export of the live table taken just before it was replaced (5,020 puzzles). Restore with `wrangler d1 execute sudoku_db --remote --file=d1_backup_2026-11-28.sql` |
| `seed_puzzles.sql` | An older 5,000-puzzle set (155 easy / 3,677 medium / 422 hard / 746 expert); its source JSON no longer exists. 618 of these puzzles used the since-fixed Finned X-Wing / W-Wing |
| `human_solved_puzzles_00001.json` | Sample puzzles read by `test_techniques.py`; keep it |

`main.py`, `process_puzzles.py` and `pipeline.py` write `minimal_puzzles.json`, `human_solved_puzzles.json` and `puzzles_database.json` (and `make_sql.py` writes a `.sql` next to it) when run. Those are disposable outputs and aren't kept in the folder.

## Usage

Requires Python 3.10+ (developed on 3.14).

```powershell
./run.cmd                         # prompts for 1-5000 puzzles
./run.cmd --count 500             # skip the prompt
./run.cmd --count 500 --out puzzles_database.json
```

`run.cmd` works from Command Prompt and PowerShell and checks the virtual environment first:

1. If a venv is already active (`VIRTUAL_ENV` set), it uses that.
2. Otherwise it uses the project `venv\`, with no activation needed.
3. If `venv\` is missing or broken, it creates (or rebuilds) it, then installs `requirements.txt` if one exists.

Then it runs `pipeline.py` with your arguments. You can also run the scripts directly:

```powershell
python pipeline.py                      # prompts for 1-5000 puzzles
python pipeline.py --count 500 --out puzzles_database.json   # or skip the prompt
python make_sql.py puzzles_database.json seed_puzzles.sql
```

`--count` (1–5000) is prompted for if omitted; `--out` defaults to `puzzles_database.json`. Generation uses every CPU core via `multiprocessing`, and duplicate puzzles are dropped. As a rough guide, a 20-puzzle run took about 26 seconds on this machine.

When `pipeline.py` finishes in an interactive terminal it asks whether to update the Cloudflare D1 database (`sudoku_db`, configured in `../sk3_sudoku/wrangler.jsonc`). Choose `r` (remote/live, needs a typed `yes` to confirm), `l` (local) or `n` (default, skip). It writes `<output>.sql` next to the JSON and runs `pnpm dlx wrangler d1 execute` from `sk3_sudoku`. The SQL creates the `puzzles` table if it is missing and uses `INSERT OR IGNORE`, so new puzzles are **added** to the existing ones and nothing is deleted (a puzzle whose `id` already exists is skipped). The same data can be produced manually with `python make_sql.py in.json out.sql --append`; without `--append` the script drops and rebuilds the table. You must be logged in to Wrangler (`pnpm dlx wrangler login`) for remote updates.

### Puzzle format

```json
{
  "id": "9354d555",
  "difficulty": "easy",
  "clues": 25,
  "puzzle":   "040190007000007200...",
  "solution": "246195837195837246...",
  "solution_steps": ["Hidden Single: Placed 2 in Box 2 at C4 (3,4)", "..."]
}
```

`puzzle` and `solution` are 81-character strings in row-major order, with `0` for an empty cell. Cell references in the steps use letter-and-number notation (rows A–J skipping I, columns 1–9) followed by `(row,col)`.

### Loading into Cloudflare D1

```powershell
pnpm wrangler d1 execute <DB_NAME> --file=seed_puzzles.sql --remote
```

The table is `puzzles(id, difficulty, clues, puzzle, solution, solution_steps)`, where `solution_steps` is a JSON string. Without `--append`, the script starts with `DROP TABLE IF EXISTS puzzles`, so it **replaces** any existing table. The file is about 13 MB. If D1 rejects it, split it into smaller batches.

## The JavaScript solver

The `../sk3_sudoku` app has its own TypeScript port of this solver (`src/lib/solver`) that powers
its "Next solve step" button and the rating of imported puzzles. The Python solver is now used for
generating and grading puzzles only (the app no longer reads the stored `solution_steps`). The two
are kept identical on purpose: the JavaScript tests replay fixtures produced by `trace_dump.py` and
require the same technique, eliminations and wording at every step. So when you change a technique
here, regenerate the fixtures and run `pnpm test` in `sk3_sudoku`; change it there too if the test
fails.

To make that comparison exact, the solver must not depend on Python `set` iteration order (which is
not always ascending for small integers). Wherever a set of digits or nodes is iterated, it is
wrapped in `sorted()`. Keep doing that in new techniques.

## Testing

```powershell
python test_techniques.py 60     # 60 fresh random puzzles + the stored sample puzzles
python test_techniques.py 40 find_grouped_aic,find_als_chain    # snapshot phase for chosen techniques only
```

Every technique is checked against each puzzle's known solution, both during a normal solve and on snapshots of mid-solve pencil marks, where each technique is run to exhaustion. A technique that ever removes a true digit is reported as unsound and the script exits with code 1. Run it after changing or adding any technique.

## Known limitations

- **Grades only roughly match SudokuWiki's.** For the 18 puzzles first graded expert, 15 now land in the matching SudokuWiki group (Tough → hard, Diabolical/Extreme → expert). The rest differ because the technique sets differ: SudokuWiki has Chute Remote Pairs, Rectangle Elimination, Aligned Pair Exclusion, WXYZ-Wing and Forcing Nets, which this solver lacks, and this solver has Skyscraper, Kites, ALS and AIC. Singles-only puzzles are graded easy, as in SudokuWiki; an earlier substring-matching grader mislabelled any puzzle containing a Hidden Single as medium.
- **Difficulty is only as good as the solver's technique list.** `main.py` grades by clue count alone, which correlates poorly with difficulty. Use `pipeline.py` for anything you ship. `process_puzzles.py` uses a different, coarser scheme, so its labels aren't comparable with `pipeline.py`.
- **Older data predates the fixes.** `seed_puzzles.sql` (and the 5,020-puzzle backup, which came from it) was graded before `Finned X-Wing` and `W-Wing` were fixed (they sometimes removed a true digit), so the step logs and difficulty of the 618 puzzles that used them are unreliable. The live set (`puzzles_100`) was generated after the fixes. All sets come from the same single-pattern grid generator and are structurally similar.
- **Small live set.** Only 100 puzzles are live, with just 11 hard and 16 medium, so those tiers repeat quickly. Generate more and add them with `--append` (the pipeline's database prompt does this).
- **Default output overwrites.** `pipeline.py` writes `puzzles_database.json` unless you pass `--out`.
- **Stale venv.** `venv/pyvenv.cfg` points to `_PROJECTS\sudoku-generator` (the folder was moved), so `activate` won't work. `run.cmd` still works because it calls the venv's `python.exe` directly. Recreate it with `python -m venv --clear venv` when convenient.
- **Solver-only tests.** `test_techniques.py` covers the human solver. The generator, SQL export and database update have no automated tests.
