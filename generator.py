# generator.py
import random
from solver import BitmaskSolver

solver = BitmaskSolver()

def generate_completed_grid():
    """Generates a base baseline solved Sudoku grid cleanly using shifts."""
    # Start with a valid seed row
    base = [1, 2, 3, 4, 5, 6, 7, 8, 9]
    random.shuffle(base)
    
    grid = []
    for r in range(9):
        # Shift rows systematically to ensure no box/row overlaps
        shift = (3 * (r % 3) + r // 3) % 9
        grid.append(base[shift:] + base[:shift])

    return shuffle_grid(grid)

def shuffle_grid(grid):
    """Applies validity-preserving transforms so grids are not all the same pattern:
    row shuffles within bands, band shuffles, then the same for columns (via transpose)."""
    def shuffle_rows(g):
        bands = [list(range(b * 3, b * 3 + 3)) for b in range(3)]
        for band in bands:
            random.shuffle(band)
        random.shuffle(bands)
        return [g[r][:] for band in bands for r in band]

    grid = shuffle_rows(grid)
    grid = [list(col) for col in zip(*grid)]  # transpose
    grid = shuffle_rows(grid)                 # shuffles columns/stacks
    if random.random() < 0.5:
        grid = [list(col) for col in zip(*grid)]
    return grid

def make_minimal_puzzle():
    """Removes cells systematically until removing any more breaks uniqueness."""
    solution = generate_completed_grid()
    puzzle = [row[:] for row in solution]
    
    # Generate list of all 81 coordinates and shuffle them
    cells = [(r, c) for r in range(9) for c in range(9)]
    random.shuffle(cells)
    
    for r, c in cells:
        backup = puzzle[r][c]
        puzzle[r][c] = 0 # Tentatively remove clue
        
        # Test board uniqueness
        if solver.count_solutions(puzzle, limit=2) != 1:
            # If it has 0 or 2+ solutions, this clue is load-bearing! Put it back.
            puzzle[r][c] = backup
            
    puzzle_str = "".join(str(n) for row in puzzle for n in row)
    solution_str = "".join(str(n) for row in solution for n in row)
    
    # Calculate exact clue count (typically between 17 and 30 for minimal grids)
    clues_count = 81 - puzzle_str.count('0')
    
    return puzzle_str, solution_str, clues_count
