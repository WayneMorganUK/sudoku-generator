# chain_techniques.py
"""
Chain-style and deadly-pattern techniques, mixed into AdvancedHumanSolver:

    * Grouped AIC            alternating inference chains whose nodes may be groups of
                             cells (also finds X-Cycle style loops)
    * ALS-XY-Wing / ALS Chain  chains of almost-locked sets linked by restricted commons
    * BUG types 2, 3, 4      Bivalue Universal Grave with more than one extra candidate
    * Extended Unique Rectangle   unique "loops" of 6 or 8 cells (hexagon, wrapped
                             rectangles); the 4-cell case is in advanced_techniques.py

Every method makes ONE change, logs it, and returns True (like the rest of the solver).
The BUG and loop techniques rely on the puzzle having exactly one solution.
"""
from itertools import combinations, product

from extra_techniques import PEERS, UNITS, _short


class _SearchBudgetExceeded(Exception):
    """Raised internally when a chain search hits its work limit."""


class ChainTechniquesMixin:

    def _clear(self, items):
        removed = []
        for r, c, d in items:
            if d in self.candidates[r][c]:
                self.candidates[r][c].discard(d)
                removed.append(f"{d}@{_short(r, c)}")
        return removed

    # =========================================================================
    # Grouped AIC
    # =========================================================================
    def find_grouped_aic(self, max_links=9):
        """AIC where a node is a digit in one cell OR in several cells of one box-line
        intersection. Strong link: in a unit a digit has exactly two such nodes.
        Weak link: nodes of one digit whose cells all see each other, or two digits of one
        cell. If the chain's two ends are not both false, anything weakly linked to both
        ends is removed. A chain that returns to its own start proves the start true."""
        cand = self.candidates

        # ---- nodes and strong links -------------------------------------------------
        strong = {}

        def add_strong(a, b):
            strong.setdefault(a, set()).add(b)
            strong.setdefault(b, set()).add(a)

        def valid_group(group, kind):
            if len(group) == 1:
                return True
            if kind < 2:  # row / column: every cell in the same box
                return len({(r // 3) * 3 + c // 3 for r, c in group}) == 1
            return len({r for r, _ in group}) == 1 or len({c for _, c in group}) == 1

        for r in range(9):
            for c in range(9):
                if len(cand[r][c]) == 2:
                    d1, d2 = sorted(cand[r][c])
                    add_strong((d1, frozenset([(r, c)])), (d2, frozenset([(r, c)])))

        for u, unit in enumerate(UNITS):
            kind = u % 3  # UNITS lists row, column, box for each index
            for d in range(1, 10):
                spots = [p for p in unit if d in cand[p[0]][p[1]]]
                if not 2 <= len(spots) <= 6:
                    continue
                first, rest = spots[0], spots[1:]
                for mask in range(2 ** len(rest)):
                    group_a = [first] + [rest[i] for i in range(len(rest)) if (mask >> i) & 1]
                    if len(group_a) == len(spots):
                        continue
                    group_b = [p for p in spots if p not in group_a]
                    if valid_group(group_a, kind) and valid_group(group_b, kind):
                        add_strong((d, frozenset(group_a)), (d, frozenset(group_b)))
        if not strong:
            return False

        by_digit = {}
        for node in strong:
            by_digit.setdefault(node[0], []).append(node)

        # ---- weak links ----------------------------------------------------------------
        weak_cache = {}

        def weak_nodes(node):
            if node not in weak_cache:
                d, cells = node
                out = []
                if len(cells) == 1:
                    (cell,) = cells
                    out += [(d2, cells) for d2 in sorted(cand[cell[0]][cell[1]]) if d2 != d and (d2, cells) in strong]
                for other in by_digit[d]:
                    ocells = other[1]
                    if ocells & cells:
                        continue
                    if all(b in PEERS[a] for a in cells for b in ocells):
                        out.append(other)
                weak_cache[node] = out
            return weak_cache[node]

        victim_cache = {}

        def victims_of(node):
            """Every candidate that must be false if this node is true."""
            if node not in victim_cache:
                d, cells = node
                out = set()
                if len(cells) == 1:
                    (cell,) = cells
                    out.update((cell[0], cell[1], d2) for d2 in cand[cell[0]][cell[1]] if d2 != d)
                common = None
                for cell in cells:
                    common = set(PEERS[cell]) if common is None else common & PEERS[cell]
                out.update((r, c, d) for r, c in common if d in cand[r][c])
                victim_cache[node] = out
            return victim_cache[node]

        def fmt(node):
            d, cells = node
            return f"{d}@" + "+".join(_short(r, c) for r, c in sorted(cells))

        def node_key(node):
            return (node[0], sorted(node[1]))

        # ---- breadth-first search of chains, one start at a time ---------------------
        for start in sorted(strong, key=node_key):
            parent = {(start, False): None}
            layer = [(start, False)]
            for links in range(1, max_links + 1):
                nxt = []
                for node, is_on in layer:
                    neighbours = weak_nodes(node) if is_on else sorted(strong.get(node, ()), key=node_key)
                    for nb in neighbours:
                        state = (nb, not is_on)
                        if state not in parent and (is_on is False or nb in strong):
                            parent[state] = (node, is_on)
                            nxt.append(state)
                layer = nxt
                if not layer:
                    break
                if links < 3 or links % 2 == 0:
                    continue

                for end, _ in layer:
                    path, state = [], (end, True)
                    while state is not None:
                        path.append(state[0])
                        state = parent[state]
                    path.reverse()
                    if end == start:
                        victims = victims_of(start)
                        kind = "loop proves the start true"
                    else:
                        if len(set(path)) != len(path):
                            continue
                        in_chain = {(r, c, node[0]) for node in path for r, c in node[1]}
                        victims = (victims_of(start) & victims_of(end)) - in_chain
                        kind = "one end must be true"
                    victims = {v for v in victims if v[2] in cand[v[0]][v[1]]}
                    if not victims:
                        continue
                    chain = fmt(path[0])
                    for i in range(1, len(path)):
                        chain += (" = " if i % 2 == 1 else " - ") + fmt(path[i])
                    removed = self._clear(sorted(victims))
                    self.log_steps.append(f"Grouped AIC ({links} links): {chain}. {kind}, cleared: {', '.join(removed)}")
                    return True
        return False

    # =========================================================================
    # ALS-XY-Wing and ALS chains
    # =========================================================================
    def _find_all_als(self, max_size=4):
        """Almost locked sets: N unsolved cells in one unit holding exactly N+1 digits."""
        cand = self.candidates
        found = {}
        for unit in UNITS:
            empties = [p for p in unit if cand[p[0]][p[1]]]
            for size in range(1, min(max_size, len(empties) - 1) + 1):
                for cells in combinations(empties, size):
                    digits = set().union(*(cand[r][c] for r, c in cells))
                    if len(digits) == size + 1:
                        found[(frozenset(cells), frozenset(digits))] = None
        return list(found)

    def find_als_chain(self, max_als=None, max_ops=150_000):
        """Chain of almost locked sets A1 -x1- A2 -x2- ... -Ak linked by restricted common
        digits (every x-cell of one set sees every x-cell of the next). Consecutive link
        digits differ. A digit z shared by the two end sets (and different from the
        first and last link digits) can be removed from cells seeing every z-cell of both
        ends: if such a cell held z, each set in turn would lose a digit and the last
        set would be left with too few digits for its cells.

        Kept cheap on purpose: sets have at most 3 cells, chains have 3 sets (the
        ALS-XY-Wing) unless few candidates remain (then 4), and the search gives up after
        max_ops steps so a stuck puzzle can never stall the pipeline."""
        cand = self.candidates
        if max_als is None:
            total = sum(len(cand[r][c]) for r in range(9) for c in range(9))
            max_als = 4 if total <= 90 else 3
        als = self._find_all_als(max_size=3)
        if len(als) < 3:
            return False

        # cells of each set that hold each of its digits
        holders = [{d: [p for p in cells if d in cand[p[0]][p[1]]] for d in digits} for cells, digits in als]
        by_digit = {}
        for i, (_, digits) in enumerate(als):
            for d in sorted(digits):
                by_digit.setdefault(d, []).append(i)

        ops = 0
        links = {i: [] for i in range(len(als))}
        for d, members in sorted(by_digit.items()):
            for pos, i in enumerate(members):
                for j in members[pos + 1:]:
                    ops += 1
                    if ops > max_ops:
                        return False
                    if als[i][0] & als[j][0]:
                        continue
                    if all(b in PEERS[a] for a in holders[i][d] for b in holders[j][d]):
                        links[i].append((j, d))
                        links[j].append((i, d))

        budget = [ops]

        def try_chain(chain, digits):
            first, last = chain[0], chain[-1]
            for z in sorted(als[first][1] & als[last][1]):
                if z == digits[0] or z == digits[-1]:
                    continue
                zs = holders[first][z] + holders[last][z]
                used = set().union(*(als[i][0] for i in chain))
                victims = [(r, c, z) for r in range(9) for c in range(9)
                           if (r, c) not in used and z in cand[r][c] and all((r, c) in PEERS[p] for p in zs)]
                removed = self._clear(victims)
                if removed:
                    names = " | ".join("+".join(_short(*p) for p in sorted(als[i][0])) for i in chain)
                    label = "ALS-XY-Wing" if len(chain) == 3 else f"ALS Chain ({len(chain)} sets)"
                    self.log_steps.append(
                        f"{label}: sets [{names}] linked by {digits}. Digit {z} cannot be in cells seeing "
                        f"both ends. Cleared: {', '.join(removed)}")
                    return True
            return False

        def extend(chain, digits, used):
            budget[0] += 1
            if budget[0] > max_ops:
                raise _SearchBudgetExceeded
            if len(chain) >= 3 and try_chain(chain, digits):
                return True
            if len(chain) >= max_als:
                return False
            for j, x in links[chain[-1]]:
                if j in chain or (digits and x == digits[-1]) or (als[j][0] & used):
                    continue
                if extend(chain + [j], digits + [x], used | als[j][0]):
                    return True
            return False

        try:
            for i in range(len(als)):
                if extend([i], [], set(als[i][0])):
                    return True
        except _SearchBudgetExceeded:
            return False
        return False

    # =========================================================================
    # BUG types 2, 3 and 4
    # =========================================================================
    def find_bug_variants(self):
        """Bivalue Universal Grave with a few extra candidates. If removing the extras
        leaves every cell with two candidates and every digit exactly twice in every
        unit, that state has no unique solution - so at least one extra must be true."""
        cand = self.candidates
        unsolved = [(r, c) for r in range(9) for c in range(9) if cand[r][c]]
        if not unsolved or any(len(cand[r][c]) < 2 for r, c in unsolved):
            return False
        multi = [p for p in unsolved if len(cand[p[0]][p[1]]) > 2]
        if not multi or len(multi) > 3 or any(len(cand[r][c]) > 4 for r, c in multi):
            return False

        options = [list(combinations(sorted(cand[r][c]), len(cand[r][c]) - 2)) for r, c in multi]
        for choice in product(*options):
            extras = [(r, c, d) for (r, c), rem in zip(multi, choice) for d in rem]
            extra_set = set(extras)
            if not self._is_bug_pattern(extra_set):
                continue
            extra_cells = sorted({(r, c) for r, c, _ in extras})
            digits = {d for _, _, d in extras}
            shown = ", ".join(f"{d}@{_short(r, c)}" for r, c, d in extras)

            # Generic rule (covers Type 2): anything that sees every extra is false
            victims = []
            for r, c in unsolved:
                for d in sorted(cand[r][c]):
                    if (r, c, d) in extra_set:
                        continue
                    if all(((r, c) == (xr, xc) and d != xd) or
                           ((r, c) != (xr, xc) and d == xd and (xr, xc) in PEERS[(r, c)])
                           for xr, xc, xd in extras):
                        victims.append((r, c, d))
            removed = self._clear(victims)
            if removed:
                kind = "Type 1" if len(extras) == 1 else ("Type 2" if len(digits) == 1 else f"+{len(extra_cells)}")
                self.log_steps.append(f"BUG {kind}: extras [{shown}], one must be true. Cleared: {', '.join(removed)}")
                return True

            if len(extra_cells) < 2:
                continue
            shared = [u for u in UNITS if all(p in u for p in extra_cells)]

            # Type 3: the extras act like one cell of a naked subset in a shared unit
            if 2 <= len(digits) <= 4:
                size = len(digits) - 1
                for unit in shared:
                    others = [p for p in unit if p not in extra_cells and cand[p[0]][p[1]]]
                    pool = [p for p in others if cand[p[0]][p[1]] <= digits]
                    for subset in combinations(pool, size):
                        removed = self._clear([(r, c, d) for r, c in others if (r, c) not in subset for d in sorted(digits)])
                        if removed:
                            self.log_steps.append(
                                f"BUG Type 3: extras [{shown}] pair with {', '.join(_short(*p) for p in subset)}. "
                                f"Cleared: {', '.join(removed)}")
                            return True

            # Type 4: two extra cells share a unit where one digit is locked into them
            if len(extra_cells) == 2:
                pattern = {p: cand[p[0]][p[1]] - {d for r, c, d in extras if (r, c) == p} for p in extra_cells}
                for unit in shared:
                    for y in sorted(pattern[extra_cells[0]] & pattern[extra_cells[1]]):
                        spots = [p for p in unit if y in cand[p[0]][p[1]]]
                        if sorted(spots) == extra_cells:
                            items = [(p[0], p[1], d) for p in extra_cells for d in sorted(pattern[p] - {y})]
                            removed = self._clear(items)
                            if removed:
                                self.log_steps.append(
                                    f"BUG Type 4: extras [{shown}], {y} is locked into the two cells. "
                                    f"Cleared: {', '.join(removed)}")
                                return True
        return False

    def _is_bug_pattern(self, extra_set):
        """True if, ignoring extra_set, every digit occurs 0 or 2 times in every unit."""
        cand = self.candidates
        for unit in UNITS:
            counts = [0] * 10
            for r, c in unit:
                for d in cand[r][c]:
                    if (r, c, d) not in extra_set:
                        counts[d] += 1
            if any(n not in (0, 2) for n in counts[1:]):
                return False
        return True

    # =========================================================================
    # Extended Unique Rectangles (6 and 8 cell unique loops)
    # =========================================================================
    @staticmethod
    def _deadly_loops(pool, sizes=(6, 8)):
        """Yields sets of cells from pool where every row, column and box holds exactly
        0 or 2 of them (connected). If all held only digits a,b, swapping a and b in
        every cell would give a second solution."""
        index = {p: i for i, p in enumerate(pool)}
        by_unit = {}
        for p in pool:
            for key in (("r", p[0]), ("c", p[1]), ("b", (p[0] // 3) * 3 + p[1] // 3)):
                by_unit.setdefault(key, []).append(p)
        biggest = max(sizes)

        def keys(p):
            return (("r", p[0]), ("c", p[1]), ("b", (p[0] // 3) * 3 + p[1] // 3))

        def grow(chosen, counts, floor):
            open_units = sorted(k for k, n in counts.items() if n == 1)
            if not open_units:
                if len(chosen) in sizes:
                    yield tuple(chosen)
                return
            if len(chosen) >= biggest:
                return
            for p in by_unit[open_units[0]]:
                if index[p] <= floor or p in chosen:
                    continue
                if any(counts.get(k, 0) >= 2 for k in keys(p)):
                    continue
                for k in keys(p):
                    counts[k] = counts.get(k, 0) + 1
                chosen.append(p)
                yield from grow(chosen, counts, floor)
                chosen.pop()
                for k in keys(p):
                    counts[k] -= 1

        for start in pool:
            counts = {k: 1 for k in keys(start)}
            yield from grow([start], counts, index[start])

    def find_extended_unique_rectangle(self):
        """Types 1-4 on unique loops of 6 or 8 cells (the hexagon and wrapped rectangles).
        Cells holding exactly {a,b} are floors; the others are roofs, and at least one
        roof must take a digit outside {a,b}."""
        cand = self.candidates
        empties = [(r, c) for r in range(9) for c in range(9) if cand[r][c]]
        for a, b in combinations(range(1, 10), 2):
            ab = {a, b}
            pool = [p for p in empties if a in cand[p[0]][p[1]] and b in cand[p[0]][p[1]]]
            if len(pool) < 6:
                continue
            for loop in self._deadly_loops(pool):
                roofs = [p for p in loop if cand[p[0]][p[1]] != ab]
                if not roofs:
                    continue
                name = f"Extended Unique Rectangle ({len(loop)}-cell loop"
                cells = "/".join(_short(*p) for p in sorted(loop))
                extras = [cand[r][c] - ab for r, c in roofs]

                # Type 1: a single roof cannot keep a or b
                if len(roofs) == 1:
                    removed = self._clear([(roofs[0][0], roofs[0][1], d) for d in sorted(ab)])
                    if removed:
                        self.log_steps.append(f"{name}, Type 1): {cells} on {sorted(ab)}. Cleared: {', '.join(removed)}")
                        return True
                    continue

                # Type 2: every roof has the same single extra digit
                if all(e == extras[0] and len(e) == 1 for e in extras):
                    x = next(iter(extras[0]))
                    seen = set.intersection(*(set(PEERS[p]) for p in roofs)) - set(roofs)
                    removed = self._clear((r, c, x) for r, c in sorted(seen))
                    if removed:
                        self.log_steps.append(
                            f"{name}, Type 2): {cells} on {sorted(ab)}, roof extra {x}. Cleared: {', '.join(removed)}")
                        return True

                shared = [u for u in UNITS if all(p in u for p in roofs)]
                if not shared:
                    continue

                # Type 3: roof extras act as one cell of a naked subset in a shared unit
                union = set().union(*extras)
                if 2 <= len(union) <= 4:
                    size = len(union) - 1
                    for unit in shared:
                        others = [p for p in unit if p not in roofs and cand[p[0]][p[1]]]
                        pool3 = [p for p in others if cand[p[0]][p[1]] <= union]
                        for subset in combinations(pool3, size):
                            removed = self._clear([(r, c, d) for r, c in others if (r, c) not in subset for d in sorted(union)])
                            if removed:
                                self.log_steps.append(
                                    f"{name}, Type 3): {cells} on {sorted(ab)}, roof extras {sorted(union)} pair with "
                                    f"{', '.join(_short(*p) for p in subset)}. Cleared: {', '.join(removed)}")
                                return True

                # Type 4: two roofs share a unit where one digit is locked into them
                if len(roofs) == 2:
                    for unit in shared:
                        for x in sorted(ab):
                            spots = [p for p in unit if x in cand[p[0]][p[1]]]
                            if sorted(spots) == sorted(roofs):
                                other = next(iter(ab - {x}))
                                removed = self._clear((r, c, other) for r, c in roofs)
                                if removed:
                                    self.log_steps.append(
                                        f"{name}, Type 4): {cells} on {sorted(ab)}, {x} is locked into the roof "
                                        f"cells. Cleared: {', '.join(removed)}")
                                    return True
        return False
