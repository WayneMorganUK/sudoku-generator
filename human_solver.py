# human_solver.py
from itertools import combinations
from extra_techniques import ExtraTechniquesMixin
from advanced_techniques import AdvancedTechniquesMixin
from chain_techniques import ChainTechniquesMixin

class AdvancedHumanSolver(ExtraTechniquesMixin, AdvancedTechniquesMixin, ChainTechniquesMixin):
    def __init__(self, board):
        # Keep a working board array
        self.board = [row[:] for row in board]
        # Keep a 9x9 grid of sets representing pencil marks (candidates 1-9)
        self.candidates = [
            [set(range(1, 10)) if self.board[r][c] == 0 else set() for c in range(9)]
            for r in range(9)
        ]
        self.log_steps = []
        # Cells that were clues in the original puzzle (used by Avoidable Rectangle)
        self.givens = {(r, c) for r in range(9) for c in range(9) if self.board[r][c] != 0}
        self.prune_initial_candidates()

    def get_cell_ref(self, r, c):
        """Converts zero-indexed coordinates into Human Grid Reference format, e.g., (4,4) -> E5 (5,5)."""
        row_letters = ["A", "B", "C", "D", "E", "F", "G", "H", "J"]
        return f"{row_letters[r]}{c+1} ({r+1},{c+1})"

    def get_box_cells(self, box_idx):
        """Returns the 9 (r, c) coordinates for a given 3x3 box index (0-8)."""
        start_r = (box_idx // 3) * 3
        start_c = (box_idx % 3) * 3
        return [(start_r + r, start_c + c) for r in range(3) for c in range(3)]

    def prune_initial_candidates(self):
        """Removes values from pencil marks that conflict with initially filled cells."""
        for r in range(9):
            for c in range(9):
                val = self.board[r][c]
                if val != 0:
                    self.eliminate_candidate_from_peers(r, c, val)

    def eliminate_candidate_from_peers(self, r, c, val):
        """Removes a value from all candidate sets in the same row, col, and box."""
        for i in range(9):
            self.candidates[r][i].discard(val)
            self.candidates[i][c].discard(val)
        box_idx = (r // 3) * 3 + (c // 3)
        for br, bc in self.get_box_cells(box_idx):
            self.candidates[br][bc].discard(val)

    # -------------------------------------------------------------------------
    # STRATEGY 1: Naked Singles (Easiest)
    # -------------------------------------------------------------------------
    def find_naked_singles(self):
        for r in range(9):
            for c in range(9):
                if self.board[r][c] == 0 and len(self.candidates[r][c]) == 1:
                    # FIX: Extract the actual integer out of the set list
                    val = list(self.candidates[r][c])[0]
                    self.board[r][c] = val
                    self.candidates[r][c].clear()
                    self.eliminate_candidate_from_peers(r, c, val)
                    self.log_steps.append(f"Naked Single: Placed {val} at {self.get_cell_ref(r, c)}")
                    return True
        return False

    # -------------------------------------------------------------------------
    # STRATEGY 2: Hidden Singles
    # -------------------------------------------------------------------------
    def find_hidden_singles(self):
        def check_house(cells, house_name):
            for num in range(1, 10):
                possible_cells = [(r, c) for r, c in cells if num in self.candidates[r][c]]
                if len(possible_cells) == 1:
                    r, c = possible_cells[0]
                    if self.board[r][c] == 0:
                        self.board[r][c] = num
                        self.candidates[r][c].clear()
                        self.eliminate_candidate_from_peers(r, c, num)
                        self.log_steps.append(f"Hidden Single: Placed {num} in {house_name} at {self.get_cell_ref(r, c)}")
                        return True
            return False

        for i in range(9):
            if check_house([(i, c) for c in range(9)], f"Row {i+1}"): return True
            if check_house([(r, i) for r in range(9)], f"Col {i+1}"): return True
            if check_house(self.get_box_cells(i), f"Box {i+1}"): return True
        return False

    # -------------------------------------------------------------------------
    # STRATEGY 3: Pointing Pairs / Triples (Locked Candidates Type 1)
    # -------------------------------------------------------------------------
    def find_pointing_candidates(self):
        for box_idx in range(9):
            cells = self.get_box_cells(box_idx)
            for num in range(1, 10):
                matching_cells = [(r, c) for r, c in cells if num in self.candidates[r][c]]
                if 2 <= len(matching_cells) <= 3:
                    rows = {r for r, c in matching_cells}
                    cols = {c for r, c in matching_cells}
                    
                    if len(rows) == 1:
                        # FIX: Extract the structural row integer out of the set
                        target_r = list(rows)[0]
                        eliminated_cells = []
                        for c in range(9):
                            if (target_r, c) not in matching_cells and num in self.candidates[target_r][c]:
                                self.candidates[target_r][c].remove(num)
                                eliminated_cells.append(self.get_cell_ref(target_r, c))
                        if eliminated_cells:
                            pointers = ', '.join(self.get_cell_ref(r, c) for r, c in matching_cells)
                            self.log_steps.append(f"Pointing Line: In Box {box_idx+1}, candidate {num} is confined to Row {target_r+1} ({pointers}). Removed {num} from cells: {', '.join(eliminated_cells)}")
                            return True
                            
                    if len(cols) == 1:
                        # FIX: Extract the structural column integer out of the set
                        target_c = list(cols)[0]
                        eliminated_cells = []
                        for r in range(9):
                            if (r, target_c) not in matching_cells and num in self.candidates[r][target_c]:
                                self.candidates[r][target_c].remove(num)
                                eliminated_cells.append(self.get_cell_ref(r, target_c))
                        if eliminated_cells:
                            pointers = ', '.join(self.get_cell_ref(r, c) for r, c in matching_cells)
                            self.log_steps.append(f"Pointing Line: In Box {box_idx+1}, candidate {num} is confined to Col {target_c+1} ({pointers}). Removed {num} from cells: {', '.join(eliminated_cells)}")
                            return True
        return False

    # -------------------------------------------------------------------------
    # STRATEGY 4: Box-Line Reductions (Locked Candidates Type 2)
    # -------------------------------------------------------------------------
    def find_box_line_reductions(self):
        for num in range(1, 10):
            for r in range(9):
                matching_cells = [(r, c) for c in range(9) if num in self.candidates[r][c]]
                if 2 <= len(matching_cells) <= 3:
                    boxes = {(cell_r // 3) * 3 + (cell_c // 3) for cell_r, cell_c in matching_cells}
                    if len(boxes) == 1:
                        box_idx = list(boxes)[0]
                        eliminated_cells = []
                        for br, bc in self.get_box_cells(box_idx):
                            if br != r and num in self.candidates[br][bc]:
                                self.candidates[br][bc].remove(num)
                                eliminated_cells.append(self.get_cell_ref(br, bc))
                        if eliminated_cells:
                            self.log_steps.append(f"Box-Line Reduction: In Row {r+1}, candidate {num} is confined to Box {box_idx+1}. Removed {num} from cells: {', '.join(eliminated_cells)}")
                            return True
            for c in range(9):
                matching_cells = [(r, c) for r in range(9) if num in self.candidates[r][c]]
                if 2 <= len(matching_cells) <= 3:
                    boxes = {(cell_r // 3) * 3 + (cell_c // 3) for cell_r, cell_c in matching_cells}
                    if len(boxes) == 1:
                        box_idx = list(boxes)[0]
                        eliminated_cells = []
                        for br, bc in self.get_box_cells(box_idx):
                            if bc != c and num in self.candidates[br][bc]:
                                self.candidates[br][bc].remove(num)
                                eliminated_cells.append(self.get_cell_ref(br, bc))
                        if eliminated_cells:
                            self.log_steps.append(f"Box-Line Reduction: In Col {c+1}, candidate {num} is confined to Box {box_idx+1}. Removed {num} from cells: {', '.join(eliminated_cells)}")
                            return True
        return False

    # -------------------------------------------------------------------------
    # STRATEGY 5: Naked Subsets (Pairs & Triples)
    # -------------------------------------------------------------------------
    def find_naked_subsets(self):
        def process_unit(cells, unit_name):
            empty_cells = [(r, c) for r, c in cells if self.board[r][c] == 0]
            # Explicit targets for subset pairs [2] and triples [3]
            for size in [2, 3]:
                if len(empty_cells) <= size: continue
                for combo in combinations(empty_cells, size):
                    union_candidates = set().union(*(self.candidates[r][c] for r, c in combo))
                    if len(union_candidates) == size:
                        eliminated_cells = []
                        for r, c in empty_cells:
                            if (r, c) not in combo:
                                removed = [num for num in sorted(union_candidates) if num in self.candidates[r][c]]
                                for num in removed:
                                    self.candidates[r][c].remove(num)
                                if removed:
                                    eliminated_cells.append(f"{self.get_cell_ref(r, c)} (-{''.join(map(str, removed))})")
                        if eliminated_cells:
                            subset_type = "Pair" if size == 2 else "Triple"
                            combo_refs = ', '.join(self.get_cell_ref(r, c) for r, c in combo)
                            self.log_steps.append(f"Naked {subset_type}: {sorted(union_candidates)} locked in [{combo_refs}] inside {unit_name}. Pruned from cells: {', '.join(eliminated_cells)}")
                            return True
            return False

        for i in range(9):
            if process_unit([(i, c) for c in range(9)], f"Row {i+1}"): return True
            if process_unit([(r, i) for r in range(9)], f"Col {i+1}"): return True
            if process_unit(self.get_box_cells(i), f"Box {i+1}"): return True
        return False


    # -------------------------------------------------------------------------
    # STRATEGY 6: Hidden Subsets (Pairs, Triples & Quads)
    # -------------------------------------------------------------------------
    def find_hidden_subsets(self):
        """Finds Hidden Pairs, Triples, and Quads and details exactly where prunings happen."""
        def process_house(cells, house_name):
            all_candidates = set().union(*(self.candidates[r][c] for r, c in cells if self.board[r][c] == 0))
            # Check sizes N=2 (Pairs), N=3 (Triples), N=4 (Quads)
            for size in [2, 3, 4]:
                if len(all_candidates) < size: continue
                for combo in combinations(all_candidates, size):
                    matching_cells = [(r, c) for r, c in cells if self.candidates[r][c].intersection(combo)]
                    
                    if len(matching_cells) == size:
                        eliminated_cells = []
                        for r, c in matching_cells:
                            extraneous = self.candidates[r][c] - set(combo)
                            if extraneous:
                                self.candidates[r][c] &= set(combo)
                                eliminated_cells.append(self.get_cell_ref(r, c))
                                
                        if eliminated_cells:
                            names = {2: "Pair", 3: "Triple", 4: "Quad"}
                            # E.g., "Hidden Pair: Isolated [3, 7] by clearing extra numbers from cells: E2 (5,2), E8 (5,8)"
                            self.log_steps.append(f"Hidden {names[size]}: Isolated {list(combo)} by clearing extra numbers from cells: {', '.join(eliminated_cells)}")
                            return True
            return False

        for i in range(9):
            if process_house([(i, c) for c in range(9)], f"Row {i+1}"): return True
            if process_house([(r, i) for r in range(9)], f"Col {i+1}"): return True
            if process_house(self.get_box_cells(i), f"Box {i+1}"): return True
        return False


    # -------------------------------------------------------------------------
    # STRATEGY 7: Naked Quads
    # -------------------------------------------------------------------------
    def find_naked_quads(self):
        """Finds Naked Quads and lists every peer cell affected by the pruning."""
        def process_house(cells, house_name):
            empty_cells = [(r, c) for r, c in cells if self.board[r][c] == 0]
            if len(empty_cells) <= 4: return False
            
            for combo in combinations(empty_cells, 4):
                union_candidates = set().union(*(self.candidates[r][c] for r, c in combo))
                if len(union_candidates) == 4:
                    eliminated_cells = []
                    for r, c in empty_cells:
                        if (r, c) not in combo:
                            for num in union_candidates:
                                if num in self.candidates[r][c]:
                                    self.candidates[r][c].remove(num)
                                    if self.get_cell_ref(r, c) not in eliminated_cells:
                                        eliminated_cells.append(self.get_cell_ref(r, c))
                    if eliminated_cells:
                        combo_refs = [self.get_cell_ref(r, c) for r, c in combo]
                        # E.g., "Naked Quad: Locked [1, 2, 4, 5] at [A1 (1,1), A2 (1,2)...], pruned from: A5 (1,5), A9 (1,9)"
                        self.log_steps.append(f"Naked Quad: Locked {list(union_candidates)} at [{', '.join(combo_refs)}], pruned from: {', '.join(eliminated_cells)}")
                        return True
            return False

        for i in range(9):
            if process_house([(i, c) for c in range(9)], f"Row {i+1}"): return True
            if process_house([(r, i) for r in range(9)], f"Col {i+1}"): return True
            if process_house(self.get_box_cells(i), f"Box {i+1}"): return True
        return False

    # -------------------------------------------------------------------------
    # STRATEGY 8: X-Wing
    # -------------------------------------------------------------------------
    def find_x_wing(self):
        """Finds X-Wings and highlights every specific target coordinate cleared."""
        for num in range(1, 10):
            row_map = {}
            for r in range(9):
                cols = [c for c in range(9) if num in self.candidates[r][c]]
                if len(cols) == 2:
                    row_map[r] = tuple(cols)
                    
            for r1, r2 in combinations(row_map.keys(), 2):
                if row_map[r1] == row_map[r2]:
                    c1, c2 = row_map[r1]
                    eliminated_cells = []
                    for r in range(9):
                        if r != r1 and r != r2:
                            if num in self.candidates[r][c1]: 
                                self.candidates[r][c1].remove(num)
                                eliminated_cells.append(self.get_cell_ref(r, c1))
                            if num in self.candidates[r][c2]: 
                                self.candidates[r][c2].remove(num)
                                eliminated_cells.append(self.get_cell_ref(r, c2))
                    if eliminated_cells:
                        # E.g., "X-Wing: Locked candidate 4 corners at Row 2 & 7. Cleared 4 from cells: C1 (3,1), J1 (9,1)"
                        self.log_steps.append(f"X-Wing: Locked candidate {num} corners at Rows {r1+1} & {r2+1}. Cleared {num} from cells: {', '.join(eliminated_cells)}")
                        return True
        return False


    # -------------------------------------------------------------------------
    # STRATEGY 9: Swordfish
    # -------------------------------------------------------------------------
    def find_swordfish(self):
        """Finds Swordfish patterns and prints the full impacted destination list."""
        for num in range(1, 10):
            row_map = {}
            for r in range(9):
                cols = [c for c in range(9) if num in self.candidates[r][c]]
                if 2 <= len(cols) <= 3:
                    row_map[r] = set(cols)
                    
            if len(row_map) < 3: continue
            
            for r1, r2, r3 in combinations(row_map.keys(), 3):
                union_cols = row_map[r1] | row_map[r2] | row_map[r3]
                if len(union_cols) == 3:
                    c_list = list(union_cols)
                    eliminated_cells = []
                    for r in range(9):
                        if r not in [r1, r2, r3]:
                            for c in c_list:
                                if num in self.candidates[r][c]:
                                    self.candidates[r][c].remove(num)
                                    eliminated_cells.append(self.get_cell_ref(r, c))
                    if eliminated_cells:
                        # E.g., "Swordfish: 3-line grid lock for 6 across Rows (2, 5, 8). Pruned 6 from cells: B3 (2,3), E3 (5,3)"
                        self.log_steps.append(f"Swordfish: 3-line grid lock for {num} across Rows ({r1+1}, {r2+1}, {r3+1}). Pruned {num} from cells: {', '.join(eliminated_cells)}")
                        return True
        return False

    # -------------------------------------------------------------------------
    # STRATEGY 10: XY-Wing
    # -------------------------------------------------------------------------
    def find_xy_wing(self):
        """Finds XY-Wings using a bivalue pivot and twin wing cells."""
        bivalue_cells = [(r, c) for r in range(9) for c in range(9) if len(self.candidates[r][c]) == 2]
        
        for pivot in bivalue_cells:
            pr, pc = pivot
            p_candidates = list(self.candidates[pr][pc])
            x, y = p_candidates[0], p_candidates[1]
            
            # Find candidate wing cells that see the pivot
            wings_x = []
            wings_y = []
            for wr, wc in bivalue_cells:
                if (wr, wc) == pivot: continue
                # Check if they share row, col, or box (line of sight)
                sees_pivot = (wr == pr or wc == pc or (wr//3 == pr//3 and wc//3 == pc//3))
                if sees_pivot:
                    w_cand = self.candidates[wr][wc]
                    if x in w_cand and len(w_cand - {x}) == 1:
                        wings_x.append(((wr, wc), list(w_cand - {x})[0]))
                    if y in w_cand and len(w_cand - {y}) == 1:
                        wings_y.append(((wr, wc), list(w_cand - {y})[0]))
                        
            # Pair them up to check for a common target value 'z'
            for w1, z1 in wings_x:
                for w2, z2 in wings_y:
                    if z1 == z2 and w1 != w2:
                        z = z1 # The shared target digit to eliminate
                        w1r, w1c = w1
                        w2r, w2c = w2
                        
                        eliminated_cells = []
                        # Find cells that see BOTH wing 1 and wing 2
                        for r in range(9):
                            for c in range(9):
                                if (r, c) not in [pivot, w1, w2] and self.board[r][c] == 0:
                                    sees_w1 = (r == w1r or c == w1c or (r//3 == w1r//3 and c//3 == w1c//3))
                                    sees_w2 = (r == w2r or c == w2c or (r//3 == w2r//3 and c//3 == w2c//3))
                                    if sees_w1 and sees_w2 and z in self.candidates[r][c]:
                                        self.candidates[r][c].remove(z)
                                        eliminated_cells.append(self.get_cell_ref(r, c))
                        if eliminated_cells:
                            self.log_steps.append(
                                f"XY-Wing: Pivot at {self.get_cell_ref(pr, pc)} {sorted(p_candidates)} with wings "
                                f"{self.get_cell_ref(w1r, w1c)} and {self.get_cell_ref(w2r, w2c)}. "
                                f"Eliminated candidate {z} from cells: {', '.join(eliminated_cells)}")
                            return True
        return False

    # -------------------------------------------------------------------------
    # STRATEGY 11: XYZ-Wing
    # -------------------------------------------------------------------------
    def find_xyz_wing(self):
        """Finds XYZ-Wings (3-value pivot cells connecting intersecting houses)."""
        trivalue_cells = [(r, c) for r in range(9) for c in range(9) if len(self.candidates[r][c]) == 3]
        bivalue_cells = [(r, c) for r in range(9) for c in range(9) if len(self.candidates[r][c]) == 2]
        
        for pivot in trivalue_cells:
            pr, pc = pivot
            p_cand = self.candidates[pr][pc] # Contains X, Y, Z
            
            # Find eligible wings that share line of sight and hold exactly 2 of those values
            valid_wings = []
            for wr, wc in bivalue_cells:
                sees_pivot = (wr == pr or wc == pc or (wr//3 == pr//3 and wc//3 == pc//3))
                if sees_pivot and self.candidates[wr][wc].issubset(p_cand):
                    valid_wings.append((wr, wc))
                    
            if len(valid_wings) < 2: continue
            
            # Check combinations of two wings
            for w1, w2 in combinations(valid_wings, 2):
                w1r, w1c = w1
                w2r, w2c = w2
                intersect_candidates = self.candidates[w1r][w1c] & self.candidates[w2r][w2c] & p_cand
                
                if len(intersect_candidates) == 1:
                    z = list(intersect_candidates)[0] # The target common 'Z' value
                    eliminated_cells = []
                    for r in range(9):
                        for c in range(9):
                            if (r, c) not in [pivot, w1, w2] and self.board[r][c] == 0:
                                # Must see pivot AND both wings to trigger elimination
                                sees_p = (r == pr or c == pc or (r//3 == pr//3 and c//3 == pc//3))
                                sees_w1 = (r == w1r or c == w1c or (r//3 == w1r//3 and c//3 == w1c//3))
                                sees_w2 = (r == w2r or c == w2c or (r//3 == w2r//3 and c//3 == w2c//3))
                                if sees_p and sees_w1 and sees_w2 and z in self.candidates[r][c]:
                                    self.candidates[r][c].remove(z)
                                    eliminated_cells.append(self.get_cell_ref(r, c))
                    if eliminated_cells:
                        self.log_steps.append(
                            f"XYZ-Wing: Pivot at {self.get_cell_ref(pr, pc)} {sorted(p_cand)} with wings "
                            f"{self.get_cell_ref(w1r, w1c)} and {self.get_cell_ref(w2r, w2c)}. "
                            f"Eliminated candidate {z} from cells: {', '.join(eliminated_cells)}")
                        return True
        return False

    # -------------------------------------------------------------------------
    # STRATEGY 12: Simple Coloring
    # -------------------------------------------------------------------------
    def find_simple_colouring(self):
        """Applies Simple Colouring chains using graph theory logic models across single digits."""
        for num in range(1, 10):
            # Find all cells containing this digit candidate
            nodes = [(r, c) for r in range(9) for c in range(9) if num in self.candidates[r][c]]
            if not nodes: continue
            
            # Map out bidirectional strong links
            adj = {node: [] for node in nodes}
            for i, h_cells in enumerate([[(r, c) for c in range(9)] for r in range(9)] + 
                                       [[(r, c) for r in range(9)] for c in range(9)] + 
                                       [self.get_box_cells(b) for b in range(9)]):
                # Count how many nodes sit in this house
                active_in_house = [n for n in nodes if n in h_cells]
                if len(active_in_house) == 2: # Strong link confirmed!
                    n1, n2 = active_in_house[0], active_in_house[1]
                    adj[n1].append(n2)
                    adj[n2].append(n1)
                    
            # Color networks using standard BFS graph expansion paths
            visited = set()
            for start_node in nodes:
                if start_node in visited or not adj[start_node]: continue
                
                # Colors represented as 1 and -1
                colors = {start_node: 1}
                queue = [start_node]
                visited.add(start_node)
                component = [start_node]
                
                while queue:
                    curr = queue.pop(0)
                    for neighbor in adj[curr]:
                        if neighbor not in colors:
                            colors[neighbor] = -colors[curr] # Alternate colors
                            visited.add(neighbor)
                            component.append(neighbor)
                            queue.append(neighbor)
                            
                # Test Rule A: Contradiction inside the same color block
                for n1, n2 in combinations(component, 2):
                    if colors[n1] == colors[n2]:
                        # Do they see each other?
                        if n1[0] == n2[0] or n1[1] == n2[1] or (n1[0]//3 == n2[0]//3 and n1[1]//3 == n2[1]//3):
                            bad_color = colors[n1]
                            eliminated_cells = []
                            for target in component:
                                if colors[target] == bad_color:
                                    self.candidates[target[0]][target[1]].remove(num)
                                    eliminated_cells.append(self.get_cell_ref(*target))
                            if eliminated_cells:
                                self.log_steps.append(f"Colouring Contradiction: {self.get_cell_ref(*n1)} and {self.get_cell_ref(*n2)} share a colour and see each other, so that colour is false. Erased candidate {num} from cells: {', '.join(eliminated_cells)}")
                                return True
                                
                # Test Rule B: Uncolored cells seeing both alternating colors
                color_1_nodes = [n for n in component if colors[n] == 1]
                color_2_nodes = [n for n in component if colors[n] == -1]
                
                for r in range(9):
                    for c in range(9):
                        if (r, c) not in component and num in self.candidates[r][c]:
                            sees_c1 = any(r == n[0] or c == n[1] or (r//3 == n[0]//3 and c//3 == n[1]//3) for n in color_1_nodes)
                            sees_c2 = any(r == n[0] or c == n[1] or (r//3 == n[0]//3 and c//3 == n[1]//3) for n in color_2_nodes)
                            if sees_c1 and sees_c2:
                                self.candidates[r][c].remove(num)
                                self.log_steps.append(f"Colouring Intersight: Removed candidate {num} at {self.get_cell_ref(r, c)}")
                                return True
        return False

    # -------------------------------------------------------------------------
    # STRATEGY 13: Unique Rectangles (Type 1)
    # -------------------------------------------------------------------------
    def find_unique_rectangle_type1(self):
        """Finds Unique Rectangles (Type 1) to prevent deadly multi-solution loops."""
        # Find all empty cells with exactly 2 candidates
        bival_cells = [(r, c) for r in range(9) for c in range(9) if len(self.candidates[r][c]) == 2]
        
        # Look for pairs of cells in the same row
        for c1, c2 in combinations(range(9), 2):
            for r1, r2 in combinations(range(9), 2):
                # Coordinates of the 4 corners of our rectangle
                corners = [(r1, c1), (r1, c2), (r2, c1), (r2, c2)]
                
                # Ensure the rectangle spans exactly 2 distinct 3x3 boxes
                boxes = {(r // 3) * 3 + (c // 3) for r, c in corners}
                if len(boxes) != 2: continue
                
                # Count how many corners are currently bivalue cells
                bival_corners = [p for p in corners if p in bival_cells]
                if len(bival_corners) != 3: continue
                
                # Find the single corner that has extra candidates
                extra_corner = list(set(corners) - set(bival_corners))[0]
                ec_r, ec_c = extra_corner
                if self.board[ec_r][ec_c] != 0: continue
                
                # Check if the three bivalue corners share the exact same two candidates
                bc1_r, bc1_c = bival_corners[0]
                shared_candidates = self.candidates[bc1_r][bc1_c]
                if not all(self.candidates[r][c] == shared_candidates for r, c in bival_corners):
                    continue
                    
                # If the extra corner contains both shared candidates + extra digits
                if shared_candidates.issubset(self.candidates[ec_r][ec_c]):
                    # Wipe away the shared digits! The extra corner must be one of its remaining values
                    eliminated = False
                    for num in shared_candidates:
                        if num in self.candidates[ec_r][ec_c]:
                            self.candidates[ec_r][ec_c].remove(num)
                            eliminated = True
                    if eliminated:
                        self.log_steps.append(f"Unique Rectangle (Type 1): Cleaned {list(shared_candidates)} from {self.get_cell_ref(ec_r, ec_c)}")
                        return True
        return False

    # -------------------------------------------------------------------------
    # STRATEGY 14: Bivalue Universal Grave (BUG +1)
    # -------------------------------------------------------------------------
    def find_bug_plus_one(self):
        """Finds Bivalue Universal Grave (BUG +1) states and forces a true placement."""
        empty_cells = [(r, c) for r in range(9) for c in range(9) if self.board[r][c] == 0]
        if not empty_cells: return False
        
        # Verify that ALL empty cells except exactly ONE are bivalue
        tri_cells = [p for p in empty_cells if len(self.candidates[p[0]][p[1]]) == 3]
        bi_cells = [p for p in empty_cells if len(self.candidates[p[0]][p[1]]) == 2]
        
        if len(tri_cells) != 1 or len(bi_cells) != len(empty_cells) - 1:
            return False
            
        tr, tc = tri_cells[0]
        # Count candidate frequencies in the row of the tri-value cell
        for num in self.candidates[tr][tc]:
            row_count = sum(1 for c in range(9) if num in self.candidates[tr][c])
            # In a clean BUG state, cells have a frequency count of 2. 
            # The single valid value will present a frequency count of 3.
            if row_count == 3:
                self.board[tr][tc] = num
                self.candidates[tr][tc].clear()
                self.eliminate_candidate_from_peers(tr, tc, num)
                self.log_steps.append(f"BUG +1: Forced true value {num} at {self.get_cell_ref(tr, tc)}")
                return True
        return False

    # -------------------------------------------------------------------------
    # STRATEGY 15: Jellyfish (4x4 fish pattern)
    # -------------------------------------------------------------------------
    def find_jellyfish(self):
        """Finds Jellyfish configurations (4x4 matrix structure lines)."""
        for num in range(1, 10):
            row_map = {}
            for r in range(9):
                cols = [c for c in range(9) if num in self.candidates[r][c]]
                if 2 <= len(cols) <= 4:
                    row_map[r] = set(cols)
                    
            if len(row_map) < 4: continue
            
            # Look at all combinations of 4 rows
            for r1, r2, r3, r4 in combinations(row_map.keys(), 4):
                union_cols = row_map[r1] | row_map[r2] | row_map[r3] | row_map[r4]
                if len(union_cols) == 4: # Locked inside exactly 4 columns!
                    c_list = list(union_cols)
                    eliminated_cells = []
                    for r in range(9):
                        if r not in [r1, r2, r3, r4]:
                            for c in sorted(c_list):
                                if num in self.candidates[r][c]:
                                    self.candidates[r][c].remove(num)
                                    eliminated_cells.append(self.get_cell_ref(r, c))
                    if eliminated_cells:
                        cols_txt = ','.join(str(c+1) for c in sorted(c_list))
                        self.log_steps.append(f"Jellyfish: Candidate {num} in Rows ({r1+1},{r2+1},{r3+1},{r4+1}) is locked to Cols ({cols_txt}). Eliminated {num} from cells: {', '.join(eliminated_cells)}")
                        return True
        return False

    # -------------------------------------------------------------------------
    # STRATEGY 16 Squirmbag (5x5 fish pattern)
    # -------------------------------------------------------------------------
    def find_squirmbag(self):
        """Finds Squirmbag configurations (5x5 matrix structure lines)."""
        for num in range(1, 10):
            row_map = {}
            for r in range(9):
                cols = [c for c in range(9) if num in self.candidates[r][c]]
                if 2 <= len(cols) <= 5:
                    row_map[r] = set(cols)
                    
            if len(row_map) < 5: continue
            
            for r_combo in combinations(row_map.keys(), 5):
                union_cols = set().union(*(row_map[r] for r in r_combo))
                if len(union_cols) == 5: # Locked inside exactly 5 columns!
                    c_list = list(union_cols)
                    eliminated_cells = []
                    for r in range(9):
                        if r not in r_combo:
                            for c in sorted(c_list):
                                if num in self.candidates[r][c]:
                                    self.candidates[r][c].remove(num)
                                    eliminated_cells.append(self.get_cell_ref(r, c))
                    if eliminated_cells:
                        rows_txt = ','.join(str(r+1) for r in r_combo)
                        cols_txt = ','.join(str(c+1) for c in sorted(c_list))
                        self.log_steps.append(f"Squirmbag: Candidate {num} in Rows ({rows_txt}) is locked to Cols ({cols_txt}). Cleared {num} from cells: {', '.join(eliminated_cells)}")
                        return True
        return False

    # -------------------------------------------------------------------------
    # STRATEGY 17: Finned Fish (Finned X-Wing)
    # -------------------------------------------------------------------------
    def find_finned_x_wing(self):
        """Finned X-Wing (row and column orientations). The base row holds the digit in
        exactly two columns; the fin row holds it in those two columns plus fins that all
        sit in one box with a base column. Cells in that box and base column are cleared."""
        for num in range(1, 10):
            for transposed in (False, True):
                def has(a, b):
                    return num in (self.candidates[b][a] if transposed else self.candidates[a][b])

                def real(a, b):
                    return (b, a) if transposed else (a, b)

                for fin_row in range(9):
                    row_cols = [c for c in range(9) if has(fin_row, c)]
                    for base_row in range(9):
                        if base_row == fin_row:
                            continue
                        base_cols = [c for c in range(9) if has(base_row, c)]
                        if len(base_cols) != 2 or not set(base_cols) <= set(row_cols):
                            continue
                        fins = [c for c in row_cols if c not in base_cols]
                        if not fins or len({c // 3 for c in fins}) != 1:
                            continue
                        fin_box_col = fins[0] // 3
                        for target_c in base_cols:
                            if target_c // 3 != fin_box_col:
                                continue
                            band = (fin_row // 3) * 3
                            eliminated_cells = []
                            for r in range(band, band + 3):
                                if r in (fin_row, base_row) or not has(r, target_c):
                                    continue
                                rr, cc = real(r, target_c)
                                self.candidates[rr][cc].remove(num)
                                eliminated_cells.append(self.get_cell_ref(rr, cc))
                            if eliminated_cells:
                                fin_refs = [self.get_cell_ref(*real(fin_row, fc)) for fc in fins]
                                self.log_steps.append(f"Finned X-Wing: Candidate {num} has an escaping fin at [{', '.join(fin_refs)}]. Cleared {num} from cells: {', '.join(eliminated_cells)}")
                                return True
        return False


    # -------------------------------------------------------------------------
    # STRATEGY 18: W-Wing
    # -------------------------------------------------------------------------
    def find_w_wing(self):
        """W-Wing: two non-seeing bivalue cells {a,b}, joined by a strong link on a
        (a digit with exactly two spots in a unit) whose ends each see one of the cells.
        One of the two cells must be b, so cells seeing both cannot be b."""
        from extra_techniques import PEERS, UNITS
        bival_cells = [(r, c) for r in range(9) for c in range(9) if len(self.candidates[r][c]) == 2]

        for p1, p2 in combinations(bival_cells, 2):
            if p2 in PEERS[p1] or self.candidates[p1[0]][p1[1]] != self.candidates[p2[0]][p2[1]]:
                continue

            a, b = sorted(self.candidates[p1[0]][p1[1]])
            for link_digit, target_digit in [(a, b), (b, a)]:
                for unit in UNITS:
                    matching = [p for p in unit if link_digit in self.candidates[p[0]][p[1]]]
                    if len(matching) != 2:
                        continue
                    for s1, s2 in (matching, matching[::-1]):
                        # each link end must be a different cell from the bivalue cell it attaches to
                        if s1 == p1 or s2 == p2 or s1 not in PEERS[p1] or s2 not in PEERS[p2]:
                            continue
                        eliminated_cells = []
                        for r, c in sorted((PEERS[p1] & PEERS[p2]) - {p1, p2}):
                            if target_digit in self.candidates[r][c]:
                                self.candidates[r][c].remove(target_digit)
                                eliminated_cells.append(self.get_cell_ref(r, c))
                        if eliminated_cells:
                            self.log_steps.append(f"W-Wing: Identical pairs [{self.get_cell_ref(*p1)}, {self.get_cell_ref(*p2)}] linked by strong connection of {link_digit}. Erased candidate {target_digit} from cells: {', '.join(eliminated_cells)}")
                            return True
        return False


    # -------------------------------------------------------------------------
    # STRATEGY 19: XY-Chain
    # -------------------------------------------------------------------------
    def find_xy_chain(self):
        """Finds XY-Chains and records the intersection targets of the terminal points."""
        bival_cells = [(r, c) for r in range(9) for c in range(9) if len(self.candidates[r][c]) == 2]
        
        def dfs(curr, start_cell, start_digit, target_digit, visited, path):
            cr, cc = curr
            for nr, nc in bival_cells:
                if (nr, nc) in visited: continue
                if nr == cr or nc == cc or (nr//3 == cr//3 and nc//3 == cc//3):
                    ncand = self.candidates[nr][nc]
                    if start_digit in ncand:
                        next_digit = list(ncand - {start_digit})[0]
                        if next_digit == target_digit and len(path) >= 2:
                            eliminated_cells = []
                            for r in range(9):
                                for c in range(9):
                                    if self.board[r][c] == 0 and target_digit in self.candidates[r][c]:
                                        sees_start = (r==start_cell[0] or c==start_cell[1] or (r//3==start_cell[0]//3 and c//3==start_cell[1]//3))
                                        sees_end = (r==nr or c==nc or (r//3==nr//3 and c//3==nc//3))
                                        if sees_start and sees_end and (r, c) not in path and (r, c) != (nr, nc):
                                            self.candidates[r][c].remove(target_digit)
                                            eliminated_cells.append(self.get_cell_ref(r, c))
                            if eliminated_cells:
                                path_string = " -> ".join([self.get_cell_ref(pr, pc) for pr, pc in path + [(nr, nc)]])
                                # E.g., "XY-Chain: Loop [C2 -> C5 -> E5] proved start/end overlap. Cleared 3 from cells: E2 (5,2)"
                                self.log_steps.append(f"XY-Chain: Loop [{path_string}] proved start/end overlap. Cleared {target_digit} from cells: {', '.join(eliminated_cells)}")
                                return True
                        if dfs((nr, nc), start_cell, next_digit, target_digit, visited | {(nr, nc)}, path + [(nr, nc)]):
                            return True
            return False

        for r, c in bival_cells:
            cand = list(self.candidates[r][c])
            for start_d, target_d in [(cand[0], cand[1]), (cand[1], cand[0])]:
                if dfs((r, c), (r, c), start_d, target_d, {(r, c)}, [(r, c)]):
                    return True
        return False


    # -------------------------------------------------------------------------
    # STRATEGY 20: 3D Medusa (Advanced Colouring)
    # -------------------------------------------------------------------------
    def find_3d_medusa(self):
        """Applies multi-digit 3D Medusa graph structures and details exactly which cells broke the loop."""
        nodes = [(r, c, num) for r in range(9) for c in range(9) for num in range(1, 10) if num in self.candidates[r][c]]
        if not nodes: return False
        
        adj = {node: [] for node in nodes}
        for r in range(9):
            for c in range(9):
                if len(self.candidates[r][c]) == 2:
                    d1, d2 = list(self.candidates[r][c])
                    n1, n2 = (r, c, d1), (r, c, d2)
                    if n1 in adj and n2 in adj:
                        adj[n1].append(n2); adj[n2].append(n1)
                        
        for num in range(1, 10):
            for h_cells in [[(r, c) for c in range(9)] for r in range(9)] + [[(r, c) for r in range(9)] for c in range(9)]:
                matching = [(r, c, num) for r, c in h_cells if num in self.candidates[r][c]]
                if len(matching) == 2:
                    n1, n2 = matching
                    adj[n1].append(n2); adj[n2].append(n1)
                    
        visited = set()
        for start_node in nodes:
            if start_node in visited or not adj[start_node]: continue
            colors = {start_node: 1}
            queue, component = [start_node], [start_node]
            visited.add(start_node)
            
            while queue:
                curr = queue.pop(0)
                for neighbor in adj[curr]:
                    if neighbor not in colors:
                        colors[neighbor] = -colors[curr]
                        visited.add(neighbor)
                        component.append(neighbor)
                        queue.append(neighbor)
                        
            for n1, n2 in combinations(component, 2):
                if colors[n1] == colors[n2]:
                    r1, c1, d1 = n1
                    r2, c2, d2 = n2
                    if (d1 == d2 and (r1 == r2 or c1 == c2 or (r1//3 == r2//3 and c1//3 == c2//3))) or (r1 == r2 and c1 == c2 and d1 != d2):
                        bad_color = colors[n1]
                        eliminated_cells = {}
                        for r, c, num in component:
                            if colors[(r, c, num)] == bad_color:
                                self.candidates[r][c].remove(num)
                                cell_ref = self.get_cell_ref(r, c)
                                if cell_ref not in eliminated_cells:
                                    eliminated_cells[cell_ref] = []
                                eliminated_cells[cell_ref].append(str(num))
                                
                        if eliminated_cells:
                            details = [f"{cell} (removed {', '.join(digits)})" for cell, digits in eliminated_cells.items()]
                            # E.g., "3D Medusa Chaining: Color contradiction found. Erased nodes from cells: E5 (5,5) (removed 9), J2 (9,2) (removed 4)"
                            self.log_steps.append(f"3D Medusa Chaining: Color contradiction found. Erased nodes from cells: {', '.join(details)}")
                            return True
        return False

    # -------------------------------------------------------------------------
    # STRATEGY 21: Almost Locked Sets (ALS-XZ)
    # -------------------------------------------------------------------------
    def find_als_xz(self):
        """Finds Almost Locked Sets (ALS-XZ) and details exactly which rows are modified."""
        houses = [[(i, c) for c in range(9)] for i in range(9)] + \
                 [[(r, i) for r in range(9)] for i in range(9)] + \
                 [self.get_box_cells(b) for b in range(9)]
                 
        all_als = []
        for h in houses:
            empty = [p for p in h if self.board[p[0]][p[1]] == 0]
            for size in range(1, 5):
                if len(empty) < size: continue
                for combo in combinations(empty, size):
                    union_cand = set().union(*(self.candidates[r][c] for r, c in combo))
                    if len(union_cand) == size + 1:
                        all_als.append({'cells': set(combo), 'candidates': union_cand})
                        
        if len(all_als) < 2: return False
        
        for als1, als2 in combinations(all_als, 2):
            if als1['cells'] & als2['cells']: continue
            shared_digits = als1['candidates'] & als2['candidates']
            if not shared_digits: continue
            
            for x in shared_digits:
                cells_x1 = [p for p in als1['cells'] if x in self.candidates[p[0]][p[1]]]
                cells_x2 = [p for p in als2['cells'] if x in self.candidates[p[0]][p[1]]]
                
                connected = all((r1==r2 or c1==c2 or (r1//3==r2//3 and c1//3==c2//3)) for r1, c1 in cells_x1 for r2, c2 in cells_x2)
                if not connected: continue
                
                other_digits = (als1['candidates'] & als2['candidates']) - {x}
                for z in other_digits:
                    cells_z1 = [p for p in als1['cells'] if z in self.candidates[p[0]][p[1]]]
                    cells_z2 = [p for p in als2['cells'] if z in self.candidates[p[0]][p[1]]]
                    
                    eliminated_cells = []
                    for r in range(9):
                        for c in range(9):
                            if (r, c) not in als1['cells'] and (r, c) not in als2['cells'] and z in self.candidates[r][c]:
                                see_z1 = all((r==z1r or c==z1c or (r//3==z1r//3 and c//3==z1c//3)) for z1r, z1c in cells_z1)
                                see_z2 = all((r==z2r or c==z2c or (r//3==z2r//3 and c//3==z2c//3)) for z2r, z2c in cells_z2)
                                if see_z1 and see_z2:
                                    self.candidates[r][c].remove(z)
                                    eliminated_cells.append(self.get_cell_ref(r, c))
                    if eliminated_cells:
                        # E.g., "ALS-XZ: Interlocking link via connecting number 2. Erased target candidate 7 from cells: D4 (4,4), F4 (6,4)"
                        self.log_steps.append(f"ALS-XZ: Interlocking link via connecting number {x}. Erased target candidate {z} from cells: {', '.join(eliminated_cells)}")
                        return True
        return False

    # -------------------------------------------------------------------------
    # CORE ENGINE LOOP
    # -------------------------------------------------------------------------
    def solve_logically(self):
        """Runs human logic loops sequentially by strict priority order."""
        safety_counter = 0
        max_loops = 150 
        
        while safety_counter < max_loops:
            safety_counter += 1
            
            # Techniques are tried cheapest-first, in the same tiers pipeline grading uses
            # (see grading.py), so the logged path uses the simplest technique that works.

            # Tier 1 (easy): singles
            if self.find_naked_singles(): safety_counter = 0; continue
            if self.find_hidden_singles(): safety_counter = 0; continue

            # Tier 2 (medium): intersections, naked/hidden pairs and triples
            if self.find_pointing_candidates(): safety_counter = 0; continue
            if self.find_box_line_reductions(): safety_counter = 0; continue
            if self.find_naked_subsets(): safety_counter = 0; continue
            if self.find_hidden_subsets(): safety_counter = 0; continue

            # Tier 3 (hard): wings, single-digit patterns, quads, simple fish, colouring
            if self.find_bug_plus_one(): safety_counter = 0; continue
            if self.find_x_wing(): safety_counter = 0; continue
            if self.find_unique_rectangle_type1(): safety_counter = 0; continue
            if self.find_xy_wing(): safety_counter = 0; continue
            if self.find_w_wing(): safety_counter = 0; continue
            if self.find_skyscraper(): safety_counter = 0; continue
            if self.find_two_string_kite(): safety_counter = 0; continue
            if self.find_empty_rectangle(): safety_counter = 0; continue
            if self.find_simple_colouring(): safety_counter = 0; continue
            if self.find_naked_quads(): safety_counter = 0; continue
            if self.find_swordfish(): safety_counter = 0; continue
            if self.find_xyz_wing(): safety_counter = 0; continue

            # Tier 4 (expert): chains, rectangles beyond type 1, finned/large fish, ALS, AIC
            if self.find_xy_chain(): safety_counter = 0; continue
            if self.find_3d_medusa(): safety_counter = 0; continue
            if self.find_unique_rectangle_variants(): safety_counter = 0; continue
            if self.find_hidden_rectangle(): safety_counter = 0; continue
            if self.find_avoidable_rectangle(): safety_counter = 0; continue
            if self.find_extended_unique_rectangle(): safety_counter = 0; continue
            if self.find_bug_variants(): safety_counter = 0; continue
            if self.find_jellyfish(): safety_counter = 0; continue
            if self.find_als_xz(): safety_counter = 0; continue
            if self.find_aic(): safety_counter = 0; continue
            if self.find_finned_x_wing(): safety_counter = 0; continue
            if self.find_finned_fish(): safety_counter = 0; continue
            if self.find_sue_de_coq(): safety_counter = 0; continue
            if self.find_squirmbag(): safety_counter = 0; continue
            if self.find_grouped_aic(): safety_counter = 0; continue
            if self.find_als_chain(): safety_counter = 0; continue

            break 
            
        is_solved = all(self.board[r][c] != 0 for r in range(9) for c in range(9))
        return is_solved, self.log_steps
