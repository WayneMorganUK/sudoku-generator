# grading.py
"""Difficulty grading by the hardest technique on the solver's logged path.

Tiers follow SudokuWiki's strategy groups (https://www.sudokuwiki.org/sudoku.htm):

    easy    singles only                                    (SudokuWiki 1)
    medium  pointing/box-line, naked & hidden pairs/triples (SudokuWiki 2-5)
    hard    SudokuWiki "Tough": X-Wing, Swordfish, Y-Wing (XY-Wing), XYZ-Wing, W-Wing, Chute Remote Pairs, Rectangle Elimination,
            Simple Colouring, Unique Rectangle 1, BUG+1, quads; plus the single-digit
            patterns Skyscraper, 2-String Kite and Empty Rectangle
    expert  everything beyond that: SudokuWiki "Diabolical" and "Extreme" (XY-Chain, 3D Medusa,
            Jellyfish, Unique Rectangle 2+, hidden/avoidable/extended rectangles, BUG 2-4,
            finned/sashimi fish, ALS, AIC, Sue de Coq, ...)

A technique is identified by the text before the first ':' in a step. Anything not listed
below is graded expert, so a new technique can only make a puzzle look harder, never easier.
"""

TIERS = ["easy", "medium", "hard", "expert"]

TECHNIQUE_TIER = {
    # easy
    "Naked Single": "easy",
    "Hidden Single": "easy",
    # medium
    "Pointing Line": "medium",
    "Box-Line Reduction": "medium",
    "Naked Pair": "medium",
    "Naked Triple": "medium",
    "Hidden Pair": "medium",
    "Hidden Triple": "medium",
    # hard
    "Naked Quad": "hard",
    "Hidden Quad": "hard",
    "X-Wing": "hard",
    "Swordfish": "hard",
    "Skyscraper": "hard",
    "2-String Kite": "hard",
    "Empty Rectangle": "hard",
    "XY-Wing": "hard",
    "XYZ-Wing": "hard",
    "W-Wing": "hard",
    "Chute Remote Pair": "hard",
    "Rectangle Elimination": "hard",
    "Colouring Contradiction": "hard",
    "Colouring Intersight": "hard",
    "Unique Rectangle (Type 1)": "hard",
    "BUG +1": "hard",
}


def technique_name(step: str) -> str:
    return step.split(":", 1)[0].strip()


def technique_tier(step: str) -> str:
    return TECHNIQUE_TIER.get(technique_name(step), "expert")


def grade_steps(steps) -> str:
    """Return the tier of the hardest technique used in a solution path."""
    hardest = 0
    for step in steps:
        hardest = max(hardest, TIERS.index(technique_tier(step)))
    return TIERS[hardest]


def unlisted_techniques(steps) -> set:
    """Technique names in `steps` that aren't in TECHNIQUE_TIER (graded expert by default)."""
    return {technique_name(s) for s in steps if technique_name(s) not in TECHNIQUE_TIER}
