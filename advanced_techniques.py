# advanced_techniques.py
"""
More human-solving techniques, mixed into AdvancedHumanSolver:

    * Unique Rectangle types 2, 2B, 3, 4, 5, 6   (type 1 lives in human_solver.py)
    * Hidden Rectangle
    * Avoidable Rectangle
    * Sue de Coq
    * Finned / Sashimi Swordfish and Jellyfish, plus column-based plain fish

The rectangle techniques assume the puzzle has exactly one solution (the generator
guarantees that). Like everything else here, each method makes ONE change, logs it
and returns True, so the solver loop restarts from the simplest strategy.
"""
from itertools import combinations

from extra_techniques import PEERS, UNITS, _short


class AdvancedTechniquesMixin:
    """Expects self.candidates, self.board, self.log_steps and (optionally) self.givens."""

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _two_box_rectangles():
        """Rectangles whose corners lie in exactly two boxes, as (P, Q, R, S) with
        P=(r1,c1) Q=(r1,c2) R=(r2,c1) S=(r2,c2)."""
        for r1, r2 in combinations(range(9), 2):
            for c1, c2 in combinations(range(9), 2):
                if (r1 // 3 == r2 // 3) == (c1 // 3 == c2 // 3):
                    continue
                yield (r1, c1), (r1, c2), (r2, c1), (r2, c2)

    def _clear(self, items):
        """Removes (r, c, digit) candidates and returns text labels of what was removed."""
        removed = []
        for r, c, d in items:
            if d in self.candidates[r][c]:
                self.candidates[r][c].discard(d)
                removed.append(f"{d}@{_short(r, c)}")
        return removed

    # ------------------------------------------------- Unique Rectangles 2 - 6
    def find_unique_rectangle_variants(self):
        """Types 2, 2B, 3, 4, 5 and 6. A 'deadly pattern' (four corners that could swap
        two digits) cannot exist in a puzzle with a single solution."""
        cand = self.candidates
        for corners in self._two_box_rectangles():
            if any(not cand[r][c] for r, c in corners):
                continue
            common = set.intersection(*(cand[r][c] for r, c in corners))
            if len(common) < 2:
                continue
            rect = "/".join(_short(r, c) for r, c in corners)

            for pair in combinations(sorted(common), 2):
                ab = set(pair)
                floors = [p for p in corners if cand[p[0]][p[1]] == ab]
                roofs = [p for p in corners if p not in floors]

                if len(floors) == 2:
                    roof1, roof2 = roofs
                    extra1 = cand[roof1[0]][roof1[1]] - ab
                    extra2 = cand[roof2[0]][roof2[1]] - ab
                    adjacent = floors[0][0] == floors[1][0] or floors[0][1] == floors[1][1]

                    # Type 2 / 2B: both roof cells carry the same single extra digit,
                    # so one of them must hold it.
                    if extra1 == extra2 and len(extra1) == 1:
                        x = next(iter(extra1))
                        removed = self._clear((r, c, x) for r, c in sorted(PEERS[roof1] & PEERS[roof2]))
                        if removed:
                            kind = "Type 2" if adjacent else "Type 2B"
                            self.log_steps.append(
                                f"Unique Rectangle ({kind}): {rect} on {sorted(ab)}, roof extra {x}. "
                                f"Cleared: {', '.join(removed)}")
                            return True

                    if adjacent:
                        shared_units = [u for u in UNITS if roof1 in u and roof2 in u]

                        # Type 3: the roof extras act like one cell in a naked subset.
                        extras = extra1 | extra2
                        if 2 <= len(extras) <= 4:
                            size = len(extras) - 1
                            for unit in shared_units:
                                others = [p for p in unit if p not in roofs and cand[p[0]][p[1]]]
                                pool = [p for p in others if cand[p[0]][p[1]] <= extras]
                                for subset in combinations(pool, size):
                                    items = [(r, c, d) for r, c in others if (r, c) not in subset for d in sorted(extras)]
                                    removed = self._clear(items)
                                    if removed:
                                        self.log_steps.append(
                                            f"Unique Rectangle (Type 3): {rect} on {sorted(ab)}, roof extras "
                                            f"{sorted(extras)} pair with {', '.join(_short(*p) for p in subset)}. "
                                            f"Cleared: {', '.join(removed)}")
                                        return True

                        # Type 4: one digit is locked into the two roof cells, so the
                        # other digit cannot be in either of them.
                        for unit in shared_units:
                            for x in sorted(ab):
                                spots = [p for p in unit if x in cand[p[0]][p[1]]]
                                if sorted(spots) == sorted(roofs):
                                    y = next(iter(ab - {x}))
                                    removed = self._clear((r, c, y) for r, c in roofs)
                                    if removed:
                                        self.log_steps.append(
                                            f"Unique Rectangle (Type 4): {rect} on {sorted(ab)}, {x} is locked "
                                            f"into the roof cells. Cleared: {', '.join(removed)}")
                                        return True
                    else:
                        # Type 6: diagonal floors plus an X-Wing on one of the digits.
                        # That digit cannot be in the (diagonal) roof cells.
                        rect_rows = sorted({p[0] for p in corners})
                        rect_cols = sorted({p[1] for p in corners})
                        for x in sorted(ab):
                            rows_ok = all([c for c in range(9) if x in cand[r][c]] == rect_cols for r in rect_rows)
                            cols_ok = all([r for r in range(9) if x in cand[r][c]] == rect_rows for c in rect_cols)
                            if rows_ok or cols_ok:
                                removed = self._clear((r, c, x) for r, c in roofs)
                                if removed:
                                    self.log_steps.append(
                                        f"Unique Rectangle (Type 6): {rect} on {sorted(ab)}, X-Wing on {x} "
                                        f"through the rectangle. Cleared: {', '.join(removed)}")
                                    return True

                elif len(floors) == 1:
                    # Type 5: three roof cells share one extra digit, so one of them holds it.
                    extras = [cand[r][c] - ab for r, c in roofs]
                    if all(e == extras[0] and len(e) == 1 for e in extras):
                        x = next(iter(extras[0]))
                        seen = PEERS[roofs[0]] & PEERS[roofs[1]] & PEERS[roofs[2]]
                        removed = self._clear((r, c, x) for r, c in sorted(seen))
                        if removed:
                            self.log_steps.append(
                                f"Unique Rectangle (Type 5): {rect} on {sorted(ab)}, three roof cells share "
                                f"extra {x}. Cleared: {', '.join(removed)}")
                            return True
        return False

    # -------------------------------------------------------- Hidden Rectangle
    def find_hidden_rectangle(self):
        """One floor corner holds exactly {a,b}. If a is a strong link along both the row
        and the column of the opposite corner, that corner cannot be b."""
        cand = self.candidates
        for corners in self._two_box_rectangles():
            if any(not cand[r][c] for r, c in corners):
                continue
            common = set.intersection(*(cand[r][c] for r, c in corners))
            for pair in combinations(sorted(common), 2):
                ab = set(pair)
                for floor in corners:
                    if cand[floor[0]][floor[1]] != ab:
                        continue
                    opposite = next(p for p in corners if p[0] != floor[0] and p[1] != floor[1])
                    in_row = next(p for p in corners if p[0] == opposite[0] and p != opposite)
                    in_col = next(p for p in corners if p[1] == opposite[1] and p != opposite)
                    for a in sorted(ab):
                        b = next(iter(ab - {a}))
                        row_spots = sorted(c for c in range(9) if a in cand[opposite[0]][c])
                        col_spots = sorted(r for r in range(9) if a in cand[r][opposite[1]])
                        if row_spots == sorted([opposite[1], in_row[1]]) and col_spots == sorted([opposite[0], in_col[0]]):
                            removed = self._clear([(opposite[0], opposite[1], b)])
                            if removed:
                                self.log_steps.append(
                                    f"Hidden Rectangle: {'/'.join(_short(r, c) for r, c in corners)} on "
                                    f"{sorted(ab)}, {a} is a strong link through {_short(*opposite)}. "
                                    f"Cleared: {', '.join(removed)}")
                                return True
        return False

    # ---------------------------------------------------- Avoidable Rectangle
    def find_avoidable_rectangle(self):
        """Three corners solved by logic (not given as clues) in a swappable layout mean
        the empty fourth corner cannot take the value that would complete the swap."""
        givens = getattr(self, "givens", None)
        if givens is None:
            return False
        for corners in self._two_box_rectangles():
            for empty in corners:
                if self.board[empty[0]][empty[1]] != 0:
                    continue
                others = [p for p in corners if p != empty]
                if any(self.board[r][c] == 0 or (r, c) in givens for r, c in others):
                    continue
                diagonal = next(p for p in others if p[0] != empty[0] and p[1] != empty[1])
                first, second = [p for p in others if p != diagonal]
                if self.board[first[0]][first[1]] != self.board[second[0]][second[1]]:
                    continue
                removed = self._clear([(empty[0], empty[1], self.board[diagonal[0]][diagonal[1]])])
                if removed:
                    self.log_steps.append(
                        f"Avoidable Rectangle: {'/'.join(_short(r, c) for r, c in corners)}, the solved "
                        f"corners would allow a swap. Cleared: {', '.join(removed)}")
                    return True
        return False

    # -------------------------------------------------------------- Sue de Coq
    def find_sue_de_coq(self):
        """The unsolved cells where a box crosses a line (set I) hold the digits U.
        Extra cells A (rest of the line) and B (rest of the box) using only digits of U,
        with |U| = |I| + |A| + |B| and A, B sharing no digits, force every digit of U
        into I+A+B. Digits B cannot take leave the rest of the line; digits A cannot
        take leave the rest of the box."""
        cand = self.candidates
        for box in range(9):
            br, bc = (box // 3) * 3, (box % 3) * 3
            box_cells = [(r, c) for r in range(br, br + 3) for c in range(bc, bc + 3)]
            box_set = set(box_cells)
            for is_row in (True, False):
                for i in (range(br, br + 3) if is_row else range(bc, bc + 3)):
                    line = [(i, c) for c in range(9)] if is_row else [(r, i) for r in range(9)]
                    line_set = set(line)
                    inter = [p for p in box_cells if p in line_set and cand[p[0]][p[1]]]
                    if len(inter) < 2:
                        continue
                    union = set().union(*(cand[r][c] for r, c in inter))
                    need = len(union) - len(inter)
                    if need < 2 or need > 4:
                        continue
                    line_pool = [p for p in line if p not in box_set and cand[p[0]][p[1]] and cand[p[0]][p[1]] <= union]
                    box_pool = [p for p in box_cells if p not in line_set and cand[p[0]][p[1]] and cand[p[0]][p[1]] <= union]

                    for n_line in range(need + 1):
                        n_box = need - n_line
                        if n_line > len(line_pool) or n_box > len(box_pool):
                            continue
                        for a_cells in combinations(line_pool, n_line):
                            digits_a = set().union(*(cand[r][c] for r, c in a_cells)) if a_cells else set()
                            for b_cells in combinations(box_pool, n_box):
                                digits_b = set().union(*(cand[r][c] for r, c in b_cells)) if b_cells else set()
                                if digits_a & digits_b:
                                    continue
                                items = []
                                for r, c in line:
                                    if (r, c) not in box_set and (r, c) not in a_cells:
                                        items += [(r, c, d) for d in sorted(union - digits_b)]
                                for r, c in box_cells:
                                    if (r, c) not in line_set and (r, c) not in b_cells:
                                        items += [(r, c, d) for d in sorted(union - digits_a)]
                                removed = self._clear(items)
                                if removed:
                                    extra = ", ".join(_short(*p) for p in list(a_cells) + list(b_cells)) or "no extra cells"
                                    self.log_steps.append(
                                        f"Sue de Coq: cells {', '.join(_short(*p) for p in inter)} in Box {box + 1} "
                                        f"and {'Row' if is_row else 'Col'} {i + 1} hold {sorted(union)}, with "
                                        f"{extra}. Cleared: {', '.join(removed)}")
                                    return True
        return False

    # ---------------------------------------- Finned / Sashimi Swordfish, Jellyfish
    def find_finned_fish(self):
        """Fish of size 3 (Swordfish) and 4 (Jellyfish) in both orientations.
        'Fins' are base-line candidates outside the cover lines. If all fins sit in one box,
        cells of that box inside a cover line (and outside the base lines) are cleared.
        Also handles plain column-based fish, which the older row-only functions miss."""
        for size in (3, 4):
            name = "Swordfish" if size == 3 else "Jellyfish"
            for num in range(1, 10):
                for transposed in (False, True):
                    def has(a, b):
                        return num in (self.candidates[b][a] if transposed else self.candidates[a][b])

                    def real(a, b):
                        return (b, a) if transposed else (a, b)

                    base_lines = {}
                    for r in range(9):
                        cols = {c for c in range(9) if has(r, c)}
                        if len(cols) >= 2:
                            base_lines[r] = cols

                    for base in combinations(sorted(base_lines), size):
                        union = set().union(*(base_lines[r] for r in base))
                        if len(union) < size or len(union) > size + 3:
                            continue
                        for cover in combinations(sorted(union), size):
                            cover_set = set(cover)
                            if any(not (base_lines[r] & cover_set) for r in base):
                                continue
                            fins = [(r, c) for r in base for c in sorted(base_lines[r]) if c not in cover_set]

                            if not fins:
                                if not transposed:
                                    continue  # the original row-based functions cover this
                                targets = [(r, c) for c in cover for r in range(9) if r not in base and has(r, c)]
                                label, fin_text = f"{name} (columns)", ""
                            else:
                                if len({(r // 3, c // 3) for r, c in fins}) != 1:
                                    continue
                                fin_r, fin_c = fins[0]
                                band = (fin_r // 3) * 3
                                targets = [(r, c) for c in cover if c // 3 == fin_c // 3
                                           for r in range(band, band + 3) if r not in base and has(r, c)]
                                sashimi = any(len(base_lines[r] & cover_set) < 2 for r in base)
                                label = ("Sashimi " if sashimi else "Finned ") + name
                                fin_text = f" with fin(s) at {', '.join(_short(*real(r, c)) for r, c in fins)}"

                            removed = self._clear((*real(r, c), num) for r, c in targets)
                            if removed:
                                base_kind, cover_kind = ("Cols", "Rows") if transposed else ("Rows", "Cols")
                                self.log_steps.append(
                                    f"{label}: digit {num}, base {base_kind} {', '.join(str(b + 1) for b in base)}, "
                                    f"cover {cover_kind} {', '.join(str(c + 1) for c in cover)}{fin_text}. "
                                    f"Cleared: {', '.join(removed)}")
                                return True
        return False
