# process_puzzles.py
import json
from human_solver import AdvancedHumanSolver

def parse_string_to_grid(puzzle_str):
    """Converts an 81-character string into a 9x9 numerical grid list."""
    grid = []
    for r in range(9):
        row_chars = puzzle_str[r*9 : (r+1)*9]
        grid.append([int(char) for char in row_chars])
    return grid

def grade_puzzle_collection():
    input_filename = "minimal_puzzles.json"
    output_filename = "human_solved_puzzles.json"
    
    print(f"📦 Loading pre-generated minimal puzzles from {input_filename}...")
    try:
        with open(input_filename, "r") as f:
            puzzles = json.load(f)
    except FileNotFoundError:
        print(f"❌ Error: Could not find {input_filename}. Please run main.py first!")
        return

    processed_collection = []
    diabolical_count = 0

    print(f"🧠 Analyzing structural human logic pathways for {len(puzzles)} puzzles...\n")
    
    for item in puzzles:
        # Convert the flat string into the matrix format required by the AdvancedHumanSolver
        grid_matrix = parse_string_to_grid(item["puzzle"])
        
        # Instantiate your custom human logic engine
        solver = AdvancedHumanSolver(grid_matrix)
        solved_by_human_logic, steps = solver.solve_logically()
        
        # ---------------------------------------------------------------------
        # GRADING METRICS
        # ---------------------------------------------------------------------
        if not solved_by_human_logic:
            # If the 5 base human strategies fail, it requires advanced methods 
            # like X-Wing, Swordfish, XY-Wing, or forced guessing.
            difficulty_grade = "diabolical"
            diabolical_count += 1
        elif any("Naked Triple" in s or "Box-Line" in s for s in steps):
            difficulty_grade = "hard"
        elif any("Pointing" in s or "Naked Pair" in s for s in steps):
            difficulty_grade = "medium"
        else:
            difficulty_grade = "easy"

        # Append the new logic-specific attributes alongside your core puzzle data
        processed_collection.append({
            "id": item["id"],
            "clues": item["clues"],
            "human_solvable": solved_by_human_logic,
            "difficulty": difficulty_grade,
            "puzzle": item["puzzle"],
            "solution": item["solution"],
            "solution_steps": steps  # Array containing the step-by-step cognitive deduction trace
        })

    # Save your fully enriched puzzle database
    with open(output_filename, "w") as f:
        json.dump(processed_collection, f, indent=2)

    print("=" * 50)
    print(f"✅ Success! Processed and catalogued database saved to: {output_filename}")
    print(f"⚠️  Note: Found {diabolical_count} 'diabolical' puzzles that require human rules beyond Level 5.")
    print("=" * 50)

if __name__ == "__main__":
    grade_puzzle_collection()
