import chess
import random

# Simplified Piece-Square Tables (from White's perspective, index 0 = a1, 63 = h8)
PAWN_PST = [
    0,  0,  0,  0,  0,  0,  0,  0,
    5, 10, 10,-20,-20, 10, 10,  5,
    5, -5,-10,  0,  0,-10, -5,  5,
    0,  0,  0, 20, 20,  0,  0,  0,
    5,  5, 10, 25, 25, 10,  5,  5,
   10, 10, 20, 30, 30, 20, 10, 10,
   50, 50, 50, 50, 50, 50, 50, 50,
    0,  0,  0,  0,  0,  0,  0,  0,
]

KNIGHT_PST = [
   -50,-40,-30,-30,-30,-30,-40,-50,
   -40,-20,  0,  5,  5,  0,-20,-40,
   -30,  5, 10, 15, 15, 10,  5,-30,
   -30,  0, 15, 20, 20, 15,  0,-30,
   -30,  5, 15, 20, 20, 15,  5,-30,
   -30,  0, 10, 15, 15, 10,  0,-30,
   -40,-20,  0,  0,  0,  0,-20,-40,
   -50,-40,-30,-30,-30,-30,-40,-50,
]

BISHOP_PST = [
   -20,-10,-10,-10,-10,-10,-10,-20,
   -10,  5,  0,  0,  0,  0,  5,-10,
   -10, 10, 10, 10, 10, 10, 10,-10,
   -10,  0, 10, 10, 10, 10,  0,-10,
   -10,  5,  5, 10, 10,  5,  5,-10,
   -10,  0,  5, 10, 10,  5,  0,-10,
   -10,  0,  0,  0,  0,  0,  0,-10,
   -20,-10,-10,-10,-10,-10,-10,-20,
]

CENTER_SQUARES = {chess.D4, chess.E4, chess.D5, chess.E5}
EXTENDED_CENTER = {
    chess.C3, chess.D3, chess.E3, chess.F3,
    chess.C4, chess.D4, chess.E4, chess.F4,
    chess.C5, chess.D5, chess.E5, chess.F5,
    chess.C6, chess.D6, chess.E6, chess.F6,
}

# Compact SAN opening book: tuple of prior moves (UCI) -> list of candidate SAN responses
OPENING_BOOK: dict[tuple[str, ...], list[str]] = {
    (): ["e4", "d4", "c4", "Nf3"],
    ("e2e4",): ["e5", "c5", "e6", "c6"],
    ("e2e4", "e7e5"): ["Nf3", "Nc3"],
    ("e2e4", "e7e5", "g1f3"): ["Nc6", "Nf6"],
    ("e2e4", "e7e5", "g1f3", "b8c6"): ["Bb5", "Bc4", "d4"],
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5"): ["a6", "Nf6"],
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4"): ["Bc5", "Nf6"],
    ("e2e4", "c7c5"): ["Nf3", "Nc3", "d4"],
    ("d2d4",): ["d5", "Nf6", "e6"],
    ("d2d4", "d7d5"): ["c4", "Nf3"],
    ("d2d4", "g8f6"): ["c4", "Nf3"],
    ("c2c4",): ["e5", "c5", "Nf6"],
    ("g1f3",): ["d5", "Nf6", "c5"],
}


class ChessAgent:
    def __init__(self, color: chess.Color, max_depth: int = 3, use_book: bool = True):
        self.color = color
        self.max_depth = max_depth
        self.use_book = use_book

    def _book_move(self, board: chess.Board) -> chess.Move | None:
        if not self.use_book or board.fullmove_number > 8:
            return None
        history = tuple(m.uci() for m in board.move_stack)
        candidates = OPENING_BOOK.get(history)
        if not candidates:
            return None
        for san in random.sample(candidates, len(candidates)):
            try:
                move = board.parse_san(san)
                if move in board.legal_moves:
                    return move
            except ValueError:
                continue
        return None

    def get_move(self, board: chess.Board) -> chess.Move:
        """Return the best legal move using an opening book (if enabled) + Alpha-Beta Minimax."""
        legal_moves = list(board.legal_moves)
        if not legal_moves:
            raise ValueError("No legal moves available.")

        book_move = self._book_move(board)
        if book_move is not None:
            return book_move

        ordered_moves = self._order_moves(board, legal_moves)
        maximizing = board.turn == self.color

        best_move = ordered_moves[0]
        alpha = float("-inf")
        beta = float("inf")

        if maximizing:
            best_score = float("-inf")
            for move in ordered_moves:
                board.push(move)
                score = self.minimax(board, self.max_depth - 1, alpha, beta, False)
                board.pop()
                if score > best_score:
                    best_score = score
                    best_move = move
                alpha = max(alpha, best_score)
        else:
            best_score = float("inf")
            for move in ordered_moves:
                board.push(move)
                score = self.minimax(board, self.max_depth - 1, alpha, beta, True)
                board.pop()
                if score < best_score:
                    best_score = score
                    best_move = move
                beta = min(beta, best_score)

        return best_move

    def minimax(
        self,
        board: chess.Board,
        depth: int,
        alpha: float,
        beta: float,
        maximizing_player: bool,
    ) -> float:
        """Alpha-Beta Minimax from self.color's perspective (positive = good for self.color)."""
        if board.is_checkmate():
            return -(99999 + depth) if maximizing_player else (99999 + depth)
        if board.is_stalemate() or board.is_insufficient_material() or board.can_claim_draw():
            return 0.0
        if depth == 0:
            return self.evaluate_board(board)

        ordered_moves = self._order_moves(board, list(board.legal_moves))

        if maximizing_player:
            value = float("-inf")
            for move in ordered_moves:
                board.push(move)
                value = max(value, self.minimax(board, depth - 1, alpha, beta, False))
                board.pop()
                alpha = max(alpha, value)
                if alpha >= beta:
                    break
            return value
        else:
            value = float("inf")
            for move in ordered_moves:
                board.push(move)
                value = min(value, self.minimax(board, depth - 1, alpha, beta, True))
                board.pop()
                beta = min(beta, value)
                if beta <= alpha:
                    break
            return value

    def _order_moves(self, board: chess.Board, moves: list[chess.Move]) -> list[chess.Move]:
        """Search captures, promotions, checks, and central pawn moves first."""
        piece_values = {
            chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3,
            chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0,
        }

        def move_priority(move: chess.Move) -> int:
            score = 0
            if board.is_capture(move):
                victim = board.piece_at(move.to_square)
                attacker = board.piece_at(move.from_square)
                victim_val = piece_values.get(victim.piece_type, 0) if victim else 1
                attacker_val = piece_values.get(attacker.piece_type, 0) if attacker else 0
                score += 100 + (victim_val * 10 - attacker_val)
            if move.promotion:
                score += 80
            if board.gives_check(move):
                score += 40
            if board.piece_type_at(move.from_square) == chess.PAWN and move.to_square in CENTER_SQUARES:
                score += 25
            return score

        return sorted(moves, key=move_priority, reverse=True)

    def _pst_score(self, board: chess.Board, piece_type: chess.PieceType, table: list[int]) -> float:
        score = 0.0
        for sq in board.pieces(piece_type, chess.WHITE):
            score += table[sq]
        for sq in board.pieces(piece_type, chess.BLACK):
            score -= table[chess.square_mirror(sq)]
        return score

    def _is_opening(self, board: chess.Board) -> bool:
        if board.fullmove_number > 12:
            return False
        developed_minor_or_queen = 0
        for color in (chess.WHITE, chess.BLACK):
            back_rank = 0 if color == chess.WHITE else 7
            for pt in (chess.KNIGHT, chess.BISHOP, chess.QUEEN):
                for sq in board.pieces(pt, color):
                    if chess.square_rank(sq) != back_rank:
                        developed_minor_or_queen += 1
        return developed_minor_or_queen < 6

    def evaluate_board(self, board: chess.Board) -> float:
        """Evaluate from self.color's perspective (material + PST + opening heuristics)."""
        if board.is_checkmate():
            return -99999.0 if board.turn == self.color else 99999.0
        if board.is_stalemate() or board.is_insufficient_material():
            return 0.0

        piece_values = {
            chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330,
            chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0,
        }

        white_score = 0.0
        black_score = 0.0
        for pt, val in piece_values.items():
            white_score += len(board.pieces(pt, chess.WHITE)) * val
            black_score += len(board.pieces(pt, chess.BLACK)) * val

        pst_diff = (
            self._pst_score(board, chess.PAWN, PAWN_PST)
            + self._pst_score(board, chess.KNIGHT, KNIGHT_PST)
            + self._pst_score(board, chess.BISHOP, BISHOP_PST)
        )

        opening_diff = 0.0
        if self._is_opening(board):
            opening_diff = self._opening_bonus(board, chess.WHITE) - self._opening_bonus(board, chess.BLACK)

        raw_white_advantage = (white_score - black_score) + pst_diff + opening_diff
        return raw_white_advantage if self.color == chess.WHITE else -raw_white_advantage

    def _opening_bonus(self, board: chess.Board, color: chess.Color) -> float:
        bonus = 0.0
        back_rank = 0 if color == chess.WHITE else 7
        home_e_pawn = chess.E2 if color == chess.WHITE else chess.E7
        home_d_pawn = chess.D2 if color == chess.WHITE else chess.D7

        # Develop both knights and bishops off the back rank
        for sq in board.pieces(chess.KNIGHT, color):
            if chess.square_rank(sq) != back_rank:
                bonus += 25.0
        for sq in board.pieces(chess.BISHOP, color):
            if chess.square_rank(sq) != back_rank:
                bonus += 30.0

        # Encourage central pawns & penalize blocking unmoved e/d pawns
        for home_sq in (home_e_pawn, home_d_pawn):
            piece = board.piece_at(home_sq)
            if piece is None:
                bonus += 15.0
            elif piece.color == color and piece.piece_type != chess.PAWN:
                bonus -= 20.0

        # Penalize early queen sorties before minor pieces develop
        undeveloped_minors = sum(
            1
            for pt in (chess.KNIGHT, chess.BISHOP)
            for sq in board.pieces(pt, color)
            if chess.square_rank(sq) == back_rank
        )
        for sq in board.pieces(chess.QUEEN, color):
            if chess.square_rank(sq) != back_rank:
                bonus -= 15.0 * undeveloped_minors

        # Center control (occupied + attacked)
        for sq in CENTER_SQUARES:
            piece = board.piece_at(sq)
            if piece and piece.color == color:
                bonus += 25.0 if piece.piece_type == chess.PAWN else 12.0
            bonus += 4.0 * len(board.attackers(color, sq))

        for sq in EXTENDED_CENTER:
            bonus += 1.5 * len(board.attackers(color, sq))

        # King safety & castling
        king_sq = board.king(color)
        if king_sq is not None:
            king_file = chess.square_file(king_sq)
            if chess.square_rank(king_sq) == back_rank and king_file in (6, 2):
                bonus += 55.0
            elif board.has_castling_rights(color):
                bonus += 18.0
            else:
                bonus -= 25.0

        # Piece activity
        saved_turn = board.turn
        board.turn = color
        bonus += 1.2 * board.legal_moves.count()
        board.turn = saved_turn

        return bonus
