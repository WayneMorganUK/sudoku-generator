# main.py
import json
import uuid
import os
from multiprocessing import Pool
from generator import make_minimal_puzzle

def generate_single_wrapper(_):
    """Wrapper function required for process pooling."""
    p_str, s_str, clues = make_minimal_puzzle()
    
    # Classify difficulty broadly based on how many clues were left over
    if clues <= 22:
        difficulty = "hard"
    elif clues <= 25:
        difficulty = "medium"
    else:
        difficulty = "easy"
        
    return {
        "id": str(uuid.uuid4())[:8],
        "difficulty": difficulty,
        "clues": clues,
        "puzzle": p_str,
        "solution": s_str
    }

def bulk_generate_minimal(total_target=2000):
    print(f"🚀 Initialising Multi-Core Minimality Engine...")
    print(f"💻 Utilizing {os.cpu_count()} CPU cores to process {total_target} minimal puzzles...")
    
    # Runs the generation in parallel across your computer's CPU cores
    with Pool() as pool:
        results = pool.map(generate_single_wrapper, range(total_target))
        
    output_filename = "minimal_puzzles.json"
    with open(output_filename, "w") as f:
        json.dump(results, f, indent=2)
        
    print(f"\n✅ Processing Complete!")
    print(f"📦 Saved {len(results)} strictly minimal puzzles to: {output_filename}")

if __name__ == "__main__":
    # Adjust this count to whatever you need! Start with 10 or 20 to test speed.
    bulk_generate_minimal(total_target=50)
