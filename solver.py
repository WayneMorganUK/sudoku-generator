# solver.py

class BitmaskSolver:
    def __init__(self):
        self.clear_state()

    def clear_state(self):
        # Arrays of size 9 storing which numbers (bits 1-9) are used
        self.rows = [0] * 9
        self.cols = [0] * 9
        self.boxes = [0] * 9

    def get_box_idx(self, r, c):
        return (r // 3) * 3 + (c // 3)

    def init_from_board(self, board):
        self.clear_state()
        for r in range(9):
            for c in range(9):
                val = board[r][c]
                if val != 0:
                    mask = 1 << val
                    self.rows[r] |= mask
                    self.cols[c] |= mask
                    self.boxes[self.get_box_idx(r, c)] |= mask

    def count_solutions(self, board, limit=2):
        """Quickly counts solutions up to the safety limit (2)."""
        self.init_from_board(board)
        return self._backtrack(board, 0, 0, limit)

    def _backtrack(self, board, cell_idx, count, limit):
        if cell_idx == 81:
            return count + 1
        
        r, c = cell_idx // 9, cell_idx % 9
        if board[r][c] != 0:
            return self._backtrack(board, cell_idx + 1, count, limit)

        box_idx = self.get_box_idx(r, c)
        # Combined mask of taken values in this row, col, and box
        taken = self.rows[r] | self.cols[c] | self.boxes[box_idx]
        
        for num in range(1, 10):
            mask = 1 << num
            if not (taken & mask): # If number is free to use
                # Set bits
                board[r][c] = num
                self.rows[r] |= mask
                self.cols[c] |= mask
                self.boxes[box_idx] |= mask

                count = self._backtrack(board, cell_idx + 1, count, limit)

                # Reset bits (Backtrack)
                board[r][c] = 0
                self.rows[r] &= ~mask
                self.cols[c] &= ~mask
                self.boxes[box_idx] &= ~mask

                if count >= limit:
                    return count
        return count
