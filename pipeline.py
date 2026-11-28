# pipeline.py
import json
import uuid
import os
import sys
import time
import shutil
import subprocess
from pathlib import Path
from multiprocessing import Pool, Manager
from generator import make_minimal_puzzle
from human_solver import AdvancedHumanSolver

def parse_string_to_grid(puzzle_str):
    """Converts an 81-character string into a 9x9 numerical grid matrix."""
    grid = []
    for r in range(9):
        row_chars = puzzle_str[r*9 : (r+1)*9]
        grid.append([int(char) for char in row_chars])
    return grid

def generate_and_grade_single(_):
    """
    Worker function executed in parallel across CPU cores.
    Generates a minimal puzzle, grades it instantly, and filters out non-human-solvable ones.
    """
    while True:
        # 1. Generate the minimal layout
        p_str, s_str, clues = make_minimal_puzzle()
        grid_matrix = parse_string_to_grid(p_str)
        
        # 2. Grade the layout instantly via your Human Logic engine
        solver = AdvancedHumanSolver(grid_matrix)
        solved_by_human_logic, steps = solver.solve_logically()
        
        # If it requires guessing/expert rules beyond your 5 steps, skip it and try again
        if not solved_by_human_logic:
            continue

        # Safety net: the logic solver must reproduce the generator's known solution exactly.
        # If a technique ever removed a valid candidate, the grid would differ (or the step log be wrong).
        if solver.board != parse_string_to_grid(s_str):
            continue
            
        # 3. Categorize the validated puzzle by difficulty
        # ---------------------------------------------------------------------
        # CATEGORIZE BY NEW ADVANCED DIFFICULTIES
        # ---------------------------------------------------------------------
        # Level 5 Check (Extreme Advanced Systems)
        if any(t in s for s in steps for t in ["Unique Rectangle", "BUG +1", "Jellyfish", "Squirmbag", "Finned", "W-Wing", "XY-Chain", "Medusa", "ALS-XZ", "AIC", "Sue de Coq", "Sashimi", "Hidden Rectangle", "Avoidable Rectangle", "ALS", "BUG Type", "BUG+"]):
            difficulty_grade = "expert"
        # Level 4 Check (Master Fish & Standard Wings)
        elif any(t in s for s in steps for t in ["X-Wing", "Swordfish", "XY-Wing", "XYZ-Wing", "Colouring", "Skyscraper", "2-String Kite", "Empty Rectangle"]):
            difficulty_grade = "hard"
        # Level 2 & 3 Check (Intersections & Hidden Subsets)
        elif any(t in s for s in steps for t in ["Pointing", "Box-Line", "Naked Pair", "Naked Triple", "Hidden", "Naked Quad"]):
            difficulty_grade = "medium"
        # Level 1 Check (Only Naked and Hidden Singles)
        else:
            difficulty_grade = "easy"
            
        return {
            "id": str(uuid.uuid4())[:8],
            "difficulty": difficulty_grade,
            "clues": clues,
            "puzzle": p_str,
            "solution": s_str,
            "solution_steps": steps
        }

D1_DATABASE = "sudoku_db"
D1_PROJECT_DIR = Path(__file__).resolve().parent.parent / "sk3_sudoku"  # holds wrangler.jsonc

def offer_database_update(json_path):
    """Asks whether to load the new puzzles into the Cloudflare D1 database."""
    if not sys.stdin.isatty():
        return
    print()
    print(f"🗄️  Update the '{D1_DATABASE}' database with these puzzles?")
    print("   New puzzles are ADDED to the existing 'puzzles' table (nothing is deleted).")
    try:
        choice = input("   [r] remote (live)   [l] local   [n] no (default): ").strip().lower()
    except EOFError:
        return
    if choice not in ("r", "l"):
        print("Skipped database update.")
        return

    pnpm = shutil.which("pnpm")
    if not pnpm or not D1_PROJECT_DIR.exists():
        print(f"❌ Need pnpm on PATH and the project folder {D1_PROJECT_DIR}. Skipping.")
        return
    if choice == "r" and input("   Type 'yes' to add these puzzles to the LIVE table: ").strip().lower() != "yes":
        print("Skipped database update.")
        return

    from make_sql import convert_json_to_sql
    sql_path = Path(json_path).resolve().with_suffix(".sql")
    convert_json_to_sql(str(json_path), str(sql_path), append=True)

    cmd = [pnpm, "dlx", "wrangler", "d1", "execute", D1_DATABASE,
           "--remote" if choice == "r" else "--local", "--file", str(sql_path)]
    print(f"▶ Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=D1_PROJECT_DIR)
    print("✅ Database updated." if result.returncode == 0 else f"❌ wrangler exited with code {result.returncode}.")

def run_production_pipeline(target_count=500, output_filename=None):
    start_time = time.time()
    cores = os.cpu_count()
    
    print("=" * 60)
    print(f"🚀 INITIALISING SUDOKU PRODUCTION PIPELINE")
    print(f"💻 Utilizing {cores} parallel CPU threads to harvest {target_count} validated puzzles...")
    print("=" * 60)

    results = []
    seen = set()
    completed = 0

    # Using pool.imap_unordered ensures puzzles are returned immediately as they finish,
    # letting us track real-time incremental counts safely across all threads.
    with Pool(cores) as pool:
        # Over-request slightly so duplicates can be dropped; stop once the target is met.
        for result in pool.imap_unordered(generate_and_grade_single, range(int(target_count * 1.05) + 5), chunksize=5):
            if result["puzzle"] in seen:
                continue
            seen.add(result["puzzle"])
            results.append(result)
            completed += 1
            if completed >= target_count:
                pool.terminate()
                break
            
            # Print update every 100 puzzles, or when the final target is hit
            if completed % 100 == 0 or completed == target_count:
                current_elapsed = time.time() - start_time
                puzzles_per_sec = completed / current_elapsed
                # \r moves the cursor back to the start of the line to update the progress dynamically
                print(f"⏳ Progress: {completed}/{target_count} puzzles harvested | "
                      f"Speed: {puzzles_per_sec:.1f} pz/sec | "
                      f"Elapsed: {current_elapsed/60:.1f} mins", end="\r", flush=True)
        
    print("\n" + "=" * 60)
    print(f"✅ PIPELINE PROCESSING COMPLETE!")
    print(f"📦 Total Puzzles Generated & Human-Graded: {len(results)}")
    
    # Save compilation directly to disk
    output_filename = output_filename or "puzzles_database.json"
    with open(output_filename, "w") as f:
        json.dump(results, f, indent=2)
        
    elapsed_time = time.time() - start_time
    print(f"💾 File saved successfully to: {output_filename}")
    print(f"⏱️ Total Execution Time: {elapsed_time:.2f} seconds ({elapsed_time/60:.2f} minutes)")
    print("=" * 60)

    offer_database_update(output_filename)

if __name__ == "__main__":
    import argparse, sys
    sys.stdout.reconfigure(encoding="utf-8")  # emoji in progress output fail on cp1252 consoles
    parser = argparse.ArgumentParser(description="Generate and human-grade Sudoku puzzles.")
    parser.add_argument("--count", type=int, help="number of puzzles (1-5000); prompted if omitted")
    parser.add_argument("--out", default="puzzles_database.json", help="output JSON file")
    args = parser.parse_args()

    count = args.count
    if count is not None and not 1 <= count <= 5000:
        parser.error("--count must be between 1 and 5000")
    while count is None:
        answer = input("How many puzzles do you want to generate (1-5000)? ").strip()
        if answer.isdigit() and 1 <= int(answer) <= 5000:
            count = int(answer)
        else:
            print("Please enter a whole number from 1 to 5000.")

    run_production_pipeline(target_count=count, output_filename=args.out)
