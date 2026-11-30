# extra_techniques.py
"""
Additional human-solving techniques, mixed into AdvancedHumanSolver:

    * Skyscraper
    * 2-String Kite
    * Empty Rectangle
    * Chute Remote Pairs
    * Rectangle Elimination
    * AIC (Alternating Inference Chains)

Every technique only ever removes candidates that are logically impossible, and
returns True after making one change (so the solver loop can restart from the
simplest strategy), exactly like the techniques in human_solver.py.
"""
from itertools import combinations

ROW_LETTERS = "ABCDEFGHJ"


def _short(r, c):
    return f"{ROW_LETTERS[r]}{c + 1}"


def _build_peers():
    peers = {}
    for r in range(9):
        for c in range(9):
            s = set()
            for i in range(9):
                s.add((r, i))
                s.add((i, c))
            br, bc = (r // 3) * 3, (c // 3) * 3
            for rr in range(br, br + 3):
                for cc in range(bc, bc + 3):
                    s.add((rr, cc))
            s.discard((r, c))
            peers[(r, c)] = frozenset(s)
    return peers


PEERS = _build_peers()


def _units():
    units = []
    for i in range(9):
        units.append([(i, c) for c in range(9)])
        units.append([(r, i) for r in range(9)])
        br, bc = (i // 3) * 3, (i % 3) * 3
        units.append([(br + r, bc + c) for r in range(3) for c in range(3)])
    return units


UNITS = _units()


class ExtraTechniquesMixin:
    """Expects self.candidates (9x9 grid of sets), self.board and self.log_steps."""

    # -------------------------------------------------------------------------
    # Skyscraper
    # -------------------------------------------------------------------------
    def find_skyscraper(self):
        """Two rows (or columns) where a digit has exactly two spots each, and one
        spot in each lies in the same column (row). Any cell seeing both free
        'roof' ends cannot hold the digit."""
        for num in range(1, 10):
            for by_rows in (True, False):
                lines = {}
                for i in range(9):
                    if by_rows:
                        pos = [c for c in range(9) if num in self.candidates[i][c]]
                    else:
                        pos = [r for r in range(9) if num in self.candidates[r][i]]
                    if len(pos) == 2:
                        lines[i] = pos

                for a, b in combinations(sorted(lines), 2):
                    shared = set(lines[a]) & set(lines[b])
                    if len(shared) != 1:
                        continue
                    ea = [p for p in lines[a] if p not in shared][0]
                    eb = [p for p in lines[b] if p not in shared][0]
                    end_a = (a, ea) if by_rows else (ea, a)
                    end_b = (b, eb) if by_rows else (eb, b)

                    targets = (PEERS[end_a] & PEERS[end_b]) - {end_a, end_b}
                    removed = [t for t in sorted(targets) if num in self.candidates[t[0]][t[1]]]
                    if removed:
                        for r, c in removed:
                            self.candidates[r][c].discard(num)
                        kind = "Rows" if by_rows else "Cols"
                        self.log_steps.append(
                            f"Skyscraper: digit {num} in {kind} {a + 1} & {b + 1} with roof ends "
                            f"{_short(*end_a)} and {_short(*end_b)}. Cleared {num} from cells: "
                            f"{', '.join(_short(r, c) for r, c in removed)}"
                        )
                        return True
        return False

    # -------------------------------------------------------------------------
    # 2-String Kite
    # -------------------------------------------------------------------------
    def find_two_string_kite(self):
        """A row pair and a column pair of the same digit, joined by one cell of
        each sharing a box. The far ends cannot both be false, so the cell that
        sees both far ends is cleared."""
        for num in range(1, 10):
            rows = {}
            cols = {}
            for i in range(9):
                rpos = [c for c in range(9) if num in self.candidates[i][c]]
                if len(rpos) == 2:
                    rows[i] = rpos
                cpos = [r for r in range(9) if num in self.candidates[r][i]]
                if len(cpos) == 2:
                    cols[i] = cpos

            for r, rpos in rows.items():
                for c, cpos in cols.items():
                    for c1 in rpos:
                        for r1 in cpos:
                            if (r, c1) == (r1, c):
                                continue
                            if (r // 3, c1 // 3) != (r1 // 3, c // 3):
                                continue  # link cells must share a box
                            c2 = rpos[0] if rpos[1] == c1 else rpos[1]
                            r2 = cpos[0] if cpos[1] == r1 else cpos[1]
                            if r2 == r or c2 == c:
                                continue
                            if num in self.candidates[r2][c2]:
                                self.candidates[r2][c2].discard(num)
                                self.log_steps.append(
                                    f"2-String Kite: digit {num}, Row {r + 1} string and Col {c + 1} string "
                                    f"linked in a box at {_short(r, c1)}/{_short(r1, c)}. "
                                    f"Cleared {num} from cells: {_short(r2, c2)}"
                                )
                                return True
        return False

    # -------------------------------------------------------------------------
    # Empty Rectangle
    # -------------------------------------------------------------------------
    def find_empty_rectangle(self):
        """A box whose candidates for a digit all sit on one row + one column of the
        box (an 'L' or cross), combined with a strong link in a column (row)
        outside the box that touches the L's row (column)."""
        for num in range(1, 10):
            for transposed in (False, True):
                def has(a, b):
                    return num in (self.candidates[b][a] if transposed else self.candidates[a][b])

                def real(a, b):
                    return (b, a) if transposed else (a, b)

                for box in range(9):
                    br, bc = (box // 3) * 3, (box % 3) * 3
                    cells = [(r, c) for r in range(br, br + 3) for c in range(bc, bc + 3) if has(r, c)]
                    if len(cells) < 3:
                        continue
                    if len({r for r, _ in cells}) == 1 or len({c for _, c in cells}) == 1:
                        continue  # a single line is a pointing pair/triple, not an empty rectangle

                    for rr in range(br, br + 3):
                        for cc in range(bc, bc + 3):
                            if not all(r == rr or c == cc for r, c in cells):
                                continue
                            for x in range(9):
                                if bc <= x < bc + 3:
                                    continue
                                rows_in_x = [r for r in range(9) if has(r, x)]
                                if len(rows_in_x) != 2 or rr not in rows_in_x:
                                    continue
                                r2 = rows_in_x[0] if rows_in_x[1] == rr else rows_in_x[1]
                                if br <= r2 < br + 3:
                                    continue
                                if has(r2, cc):
                                    tr, tc = real(r2, cc)
                                    self.candidates[tr][tc].discard(num)
                                    line = "Row" if transposed else "Col"
                                    self.log_steps.append(
                                        f"Empty Rectangle: digit {num} in Box {box + 1} (L centred on "
                                        f"{_short(*real(rr, cc))}) with strong link in {line} {x + 1}. "
                                        f"Cleared {num} from cells: {_short(tr, tc)}"
                                    )
                                    return True
        return False

    # -------------------------------------------------------------------------
    # Chute Remote Pairs
    # -------------------------------------------------------------------------
    def find_chute_remote_pair(self):
        """Two bivalue cells with the same pair {x, y} in different boxes of one chute (a band or
        a stack) that cannot see each other. Call the third box of the chute the 'unused' box and
        its three cells in the one line the two pair cells don't use the 'yellow' cells.

        If x appears nowhere in the yellow cells (neither placed nor as a candidate), the pair
        cells can't both be x (the unused box would have nowhere left for x), so one is x and
        one is y, or both are y. Either way a cell seeing both pair cells can't be y: it would
        force both to x. The same argument with y absent clears x."""
        for horizontal in (True, False):
            def cand(a, b):
                return self.candidates[a][b] if horizontal else self.candidates[b][a]

            def placed(a, b):
                return self.board[a][b] if horizontal else self.board[b][a]

            def real(a, b):
                return (a, b) if horizontal else (b, a)

            for band in range(3):
                rows = range(band * 3, band * 3 + 3)
                bivalue = {}
                for a in rows:
                    for b in range(9):
                        if placed(a, b) == 0 and len(cand(a, b)) == 2:
                            bivalue.setdefault(frozenset(cand(a, b)), []).append((a, b))

                for pair, cells in bivalue.items():
                    for (a1, b1), (a2, b2) in combinations(cells, 2):
                        s1, s2 = b1 // 3, b2 // 3
                        if s1 == s2 or a1 == a2:
                            continue  # same box, or they would see each other
                        unused = 3 - s1 - s2
                        third_row = band * 3 + (3 - (a1 - band * 3) - (a2 - band * 3))
                        yellow = [(third_row, unused * 3 + k) for k in range(3)]

                        def absent(d):
                            return all(placed(a, b) != d and d not in cand(a, b) for a, b in yellow)

                        g1, g2 = real(a1, b1), real(a2, b2)
                        common = (PEERS[g1] & PEERS[g2]) - {g1, g2}
                        removed = []
                        absent_digits = []
                        for x in sorted(pair):
                            if not absent(x):
                                continue
                            absent_digits.append(x)
                            y = next(iter(pair - {x}))
                            for r, c in sorted(common):
                                if y in self.candidates[r][c]:
                                    removed.append((r, c, y))
                        if not removed:
                            continue
                        for r, c, y in removed:
                            self.candidates[r][c].discard(y)
                        digits = "/".join(str(d) for d in sorted(pair))
                        cleared = ", ".join(f"{y} from {_short(r, c)}" for r, c, y in removed)
                        yellow_txt = ",".join(_short(*real(a, b)) for a, b in yellow)
                        self.log_steps.append(
                            f"Chute Remote Pair: {{{digits}}} in {_short(*g1)} and {_short(*g2)}. "
                            f"{'/'.join(str(d) for d in absent_digits)} cannot be set in the unused "
                            f"box's cells {{{yellow_txt}}}. Cleared {cleared}"
                        )
                        return True
        return False

    # -------------------------------------------------------------------------
    # Rectangle Elimination
    # -------------------------------------------------------------------------
    def find_rectangle_elimination(self):
        """A digit with a strong link along a row (column) between a hinge H and a wing W1, and a
        second candidate W2 in the hinge's column (row). The fourth corner X of the rectangle
        H-W1-W2-X lies in a box of its own. If every candidate for the digit in that box sits in
        X's row or column, then W2 being true would make H false, so W1 true, and between them
        W1 and W2 clear that whole box. So W2 cannot be the digit."""
        for num in range(1, 10):
            for by_rows in (True, False):
                def has(a, b):
                    return num in (self.candidates[a][b] if by_rows else self.candidates[b][a])

                def placed(a, b):
                    return (self.board[a][b] if by_rows else self.board[b][a]) == num

                def real(a, b):
                    return (a, b) if by_rows else (b, a)

                for hr in range(9):
                    row_pos = [c for c in range(9) if has(hr, c)]
                    if len(row_pos) != 2:
                        continue  # no strong link along this line
                    for hc, c1 in (row_pos, row_pos[::-1]):
                        eliminated = []
                        for r2 in range(9):
                            if r2 == hr or not has(r2, hc):
                                continue
                            box = (r2 // 3, c1 // 3)  # box holding the fourth corner (r2, c1)
                            if box in {(hr // 3, hc // 3), (hr // 3, c1 // 3), (r2 // 3, hc // 3)}:
                                continue  # must be a box separate from the other three corners
                            cells = [(a, b) for a in range(box[0] * 3, box[0] * 3 + 3)
                                     for b in range(box[1] * 3, box[1] * 3 + 3)]
                            if any(placed(a, b) for a, b in cells):
                                continue
                            spots = [(a, b) for a, b in cells if has(a, b)]
                            if spots and all(a == r2 or b == c1 for a, b in spots):
                                eliminated.append((r2, box[0] * 3 + box[1] + 1))
                        if eliminated:
                            for r2, _ in eliminated:
                                tr, tc = real(r2, hc)
                                self.candidates[tr][tc].discard(num)
                            line = "Row" if by_rows else "Col"
                            targets = ", ".join(
                                f"{_short(*real(r2, hc))} (empties Box {bx})" for r2, bx in eliminated
                            )
                            self.log_steps.append(
                                f"Rectangle Elimination: digit {num}, hinge {_short(*real(hr, hc))} strongly "
                                f"linked in {line} {hr + 1} to {_short(*real(hr, c1))}. Cleared {num} from "
                                f"cells: {targets}"
                            )
                            return True
        return False

    # -------------------------------------------------------------------------
    # AIC: Alternating Inference Chains
    # -------------------------------------------------------------------------
    def find_aic(self, max_links=11):
        """Chains of candidates that alternate strong and weak links, starting and
        ending on a strong link. One end of such a chain must be true, so any
        candidate weakly linked to both ends can be removed. This generalises
        X-Chains, XY-Chains, W-Wings and Medusa-style eliminations."""
        cand = self.candidates

        # ---- strong links: bivalue cells and digits with exactly two spots in a unit
        strong = {}

        def add_strong(a, b):
            strong.setdefault(a, set()).add(b)
            strong.setdefault(b, set()).add(a)

        for r in range(9):
            for c in range(9):
                if len(cand[r][c]) == 2:
                    a, b = sorted(cand[r][c])
                    add_strong((r, c, a), (r, c, b))
        for unit in UNITS:
            for d in range(1, 10):
                spots = [(r, c) for r, c in unit if d in cand[r][c]]
                if len(spots) == 2:
                    add_strong((spots[0][0], spots[0][1], d), (spots[1][0], spots[1][1], d))
        if not strong:
            return False

        # ---- weak links: other digits in the same cell, same digit in a peer cell
        weak_cache = {}

        def weak(node):
            if node not in weak_cache:
                r, c, d = node
                out = {(r, c, d2) for d2 in cand[r][c] if d2 != d}
                out.update((pr, pc, d) for pr, pc in PEERS[(r, c)] if d in cand[pr][pc])
                weak_cache[node] = out
            return weak_cache[node]

        def fmt(node):
            return f"{node[2]}@{_short(node[0], node[1])}"

        for start in sorted(strong):
            # BFS over states (node, is_on); the start is 'off' (we assume it false)
            parent = {(start, False): None}
            layer = [(start, False)]
            for links in range(1, max_links + 1):
                nxt = []
                for node, is_on in layer:
                    if is_on:  # leave a true node through a weak link
                        for nb in sorted(weak(node)):
                            if nb in strong and (nb, False) not in parent:
                                parent[(nb, False)] = (node, True)
                                nxt.append((nb, False))
                    else:      # leave a false node through a strong link
                        for nb in sorted(strong.get(node, ())):
                            if (nb, True) not in parent:
                                parent[(nb, True)] = (node, False)
                                nxt.append((nb, True))
                layer = nxt
                if links >= 3 and links % 2 == 1:
                    for end, _ in layer:
                        if end == start:
                            continue
                        # rebuild path S ... E
                        path = []
                        state = (end, True)
                        while state is not None:
                            path.append(state[0])
                            state = parent[state]
                        path.reverse()
                        if len(set(path)) != len(path):
                            continue
                        victims = (weak(start) & weak(end)) - set(path)
                        if not victims:
                            continue
                        for r, c, d in victims:
                            cand[r][c].discard(d)
                        chain = fmt(path[0])
                        for i in range(1, len(path)):
                            chain += (" = " if i % 2 == 1 else " - ") + fmt(path[i])
                        removed = ", ".join(f"{d}@{_short(r, c)}" for r, c, d in sorted(victims, key=lambda v: (v[0], v[1], v[2])))
                        self.log_steps.append(
                            f"AIC ({links} links): {chain}. One end must be true, cleared: {removed}"
                        )
                        return True
                if not layer:
                    break
        return False
