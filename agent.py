import random
import chess

# Piece-Square Tables (from White's perspective, index 0 = a1, 63 = h8)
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

ROOK_PST = [
    0,  0,  0,  5,  5,  0,  0,  0,
   -5,  0,  0,  0,  0,  0,  0, -5,
   -5,  0,  0,  0,  0,  0,  0, -5,
   -5,  0,  0,  0,  0,  0,  0, -5,
   -5,  0,  0,  0,  0,  0,  0, -5,
   -5,  0,  0,  0,  0,  0,  0, -5,
    5, 10, 10, 10, 10, 10, 10,  5,
    0,  0,  0,  0,  0,  0,  0,  0,
]

QUEEN_PST = [
   -20,-10,-10, -5, -5,-10,-10,-20,
   -10,  0,  5,  0,  0,  0,  0,-10,
   -10,  5,  5,  5,  5,  5,  0,-10,
     0,  0,  5,  5,  5,  5,  0, -5,
    -5,  0,  5,  5,  5,  5,  0, -5,
   -10,  0,  5,  5,  5,  5,  0,-10,
   -10,  0,  0,  0,  0,  0,  0,-10,
   -20,-10,-10, -5, -5,-10,-10,-20,
]

KING_PST_MG = [
    20, 30, 10,  0,  0, 10, 30, 20,
    20, 20,  0,  0,  0,  0, 20, 20,
   -10,-20,-20,-20,-20,-20,-20,-10,
   -20,-30,-30,-40,-40,-30,-30,-20,
   -30,-40,-40,-50,-50,-40,-40,-30,
   -30,-40,-40,-50,-50,-40,-40,-30,
   -30,-40,-40,-50,-50,-40,-40,-30,
   -30,-40,-40,-50,-50,-40,-40,-30,
]

KING_PST_EG = [
   -50,-30,-30,-30,-30,-30,-30,-50,
   -30,-30,  0,  0,  0,  0,-30,-30,
   -30,-10, 20, 30, 30, 20,-10,-30,
   -30,-10, 30, 40, 40, 30,-10,-30,
   -30,-10, 30, 40, 40, 30,-10,-30,
   -30,-10, 20, 30, 30, 20,-10,-30,
   -30,-20,-10,  0,  0,-10,-20,-30,
   -50,-40,-30,-20,-20,-30,-40,-50,
]

PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 0,
}

PHASE_WEIGHTS = {
    chess.KNIGHT: 1,
    chess.BISHOP: 1,
    chess.ROOK: 2,
    chess.QUEEN: 4,
}

CENTER_SQUARES = {chess.D4, chess.E4, chess.D5, chess.E5}
EXTENDED_CENTER = {
    chess.C3, chess.D3, chess.E3, chess.F3,
    chess.C4, chess.D4, chess.E4, chess.F4,
    chess.C5, chess.D5, chess.E5, chess.F5,
    chess.C6, chess.D6, chess.E6, chess.F6,
}

# Compact opening book: tuple of prior UCI moves -> list of candidate SAN responses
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
        """Return the best legal move using an opening book + Alpha-Beta Minimax with Quiescence."""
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
            return self.quiescence(board, alpha, beta, maximizing_player)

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

    def quiescence(
        self,
        board: chess.Board,
        alpha: float,
        beta: float,
        maximizing_player: bool,
        qs_depth: int = 4,
    ) -> float:
        """Extend search on captures until the position is tactically quiet."""
        if board.is_checkmate():
            return -(99999 + qs_depth) if maximizing_player else (99999 + qs_depth)
        if board.is_stalemate() or board.is_insufficient_material():
            return 0.0

        stand_pat = self.evaluate_board(board)
        if qs_depth == 0:
            return stand_pat

        captures = [m for m in board.legal_moves if board.is_capture(m)]
        ordered_captures = self._order_moves(board, captures)

        if maximizing_player:
            if stand_pat >= beta:
                return beta
            alpha = max(alpha, stand_pat)
            for move in ordered_captures:
                board.push(move)
                score = self.quiescence(board, alpha, beta, False, qs_depth - 1)
                board.pop()
                if score >= beta:
                    return beta
                alpha = max(alpha, score)
            return alpha
        else:
            if stand_pat <= alpha:
                return alpha
            beta = min(beta, stand_pat)
            for move in ordered_captures:
                board.push(move)
                score = self.quiescence(board, alpha, beta, True, qs_depth - 1)
                board.pop()
                if score <= alpha:
                    return alpha
                beta = min(beta, score)
            return beta

    def _order_moves(self, board: chess.Board, moves: list[chess.Move]) -> list[chess.Move]:
        """Search captures (MVV-LVA), promotions, checks, and central pawn pushes first."""
        def move_priority(move: chess.Move) -> int:
            score = 0
            if board.is_capture(move):
                victim = board.piece_at(move.to_square)
                attacker = board.piece_at(move.from_square)
                victim_val = PIECE_VALUES.get(victim.piece_type, 100) if victim else 100
                attacker_val = PIECE_VALUES.get(attacker.piece_type, 0) if attacker else 0
                score += 10000 + (victim_val * 10 - attacker_val)
            if move.promotion:
                score += 8000
            if board.gives_check(move):
                score += 4000
            if board.piece_type_at(move.from_square) == chess.PAWN and move.to_square in CENTER_SQUARES:
                score += 250
            return score

        return sorted(moves, key=move_priority, reverse=True)

    def _pst_score(self, board: chess.Board, piece_type: chess.PieceType, table: list[int]) -> float:
        score = 0.0
        for sq in board.pieces(piece_type, chess.WHITE):
            score += table[sq]
        for sq in board.pieces(piece_type, chess.BLACK):
            score -= table[chess.square_mirror(sq)]
        return score

    def _game_phase(self, board: chess.Board) -> float:
        """Return 1.0 in full middlegame, toward 0.0 in the endgame."""
        total = 24.0
        phase = 0
        for pt, w in PHASE_WEIGHTS.items():
            phase += (len(board.pieces(pt, chess.WHITE)) + len(board.pieces(pt, chess.BLACK))) * w
        return min(phase, total) / total

    def _is_opening(self, board: chess.Board) -> bool:
        if board.fullmove_number > 12:
            return False
        developed = 0
        for color in (chess.WHITE, chess.BLACK):
            back_rank = 0 if color == chess.WHITE else 7
            for pt in (chess.KNIGHT, chess.BISHOP, chess.QUEEN):
                for sq in board.pieces(pt, color):
                    if chess.square_rank(sq) != back_rank:
                        developed += 1
        return developed < 6

    def evaluate_board(self, board: chess.Board) -> float:
        """Evaluate from self.color's perspective (material + tapered PST + opening/middlegame terms)."""
        if board.is_checkmate():
            return -99999.0 if board.turn == self.color else 99999.0
        if board.is_stalemate() or board.is_insufficient_material():
            return 0.0

        white_score = 0.0
        black_score = 0.0
        for pt, val in PIECE_VALUES.items():
            white_score += len(board.pieces(pt, chess.WHITE)) * val
            black_score += len(board.pieces(pt, chess.BLACK)) * val

        phase = self._game_phase(board)
        king_pst_diff = (
            phase * self._pst_score(board, chess.KING, KING_PST_MG)
            + (1.0 - phase) * self._pst_score(board, chess.KING, KING_PST_EG)
        )

        pst_diff = (
            self._pst_score(board, chess.PAWN, PAWN_PST)
            + self._pst_score(board, chess.KNIGHT, KNIGHT_PST)
            + self._pst_score(board, chess.BISHOP, BISHOP_PST)
            + self._pst_score(board, chess.ROOK, ROOK_PST)
            + self._pst_score(board, chess.QUEEN, QUEEN_PST)
            + king_pst_diff
        )

        opening_diff = 0.0
        if self._is_opening(board):
            opening_diff = self._opening_bonus(board, chess.WHITE) - self._opening_bonus(board, chess.BLACK)

        mg_diff = self._middlegame_terms(board, chess.WHITE) - self._middlegame_terms(board, chess.BLACK)

        raw_white_advantage = (white_score - black_score) + pst_diff + opening_diff + mg_diff
        return raw_white_advantage if self.color == chess.WHITE else -raw_white_advantage

    def _opening_bonus(self, board: chess.Board, color: chess.Color) -> float:
        bonus = 0.0
        back_rank = 0 if color == chess.WHITE else 7
        home_e_pawn = chess.E2 if color == chess.WHITE else chess.E7
        home_d_pawn = chess.D2 if color == chess.WHITE else chess.D7

        for sq in board.pieces(chess.KNIGHT, color):
            if chess.square_rank(sq) != back_rank:
                bonus += 25.0
        for sq in board.pieces(chess.BISHOP, color):
            if chess.square_rank(sq) != back_rank:
                bonus += 30.0

        for home_sq in (home_e_pawn, home_d_pawn):
            piece = board.piece_at(home_sq)
            if piece is None:
                bonus += 15.0
            elif piece.color == color and piece.piece_type != chess.PAWN:
                bonus -= 20.0

        undeveloped_minors = sum(
            1
            for pt in (chess.KNIGHT, chess.BISHOP)
            for sq in board.pieces(pt, color)
            if chess.square_rank(sq) == back_rank
        )
        for sq in board.pieces(chess.QUEEN, color):
            if chess.square_rank(sq) != back_rank:
                bonus -= 15.0 * undeveloped_minors

        for sq in CENTER_SQUARES:
            piece = board.piece_at(sq)
            if piece and piece.color == color:
                bonus += 25.0 if piece.piece_type == chess.PAWN else 12.0
            bonus += 4.0 * len(board.attackers(color, sq))

        for sq in EXTENDED_CENTER:
            bonus += 1.5 * len(board.attackers(color, sq))

        king_sq = board.king(color)
        if king_sq is not None:
            king_file = chess.square_file(king_sq)
            if chess.square_rank(king_sq) == back_rank and king_file in (6, 2):
                bonus += 55.0
            elif board.has_castling_rights(color):
                bonus += 18.0
            else:
                bonus -= 25.0

        saved_turn = board.turn
        board.turn = color
        bonus += 1.2 * board.legal_moves.count()
        board.turn = saved_turn

        return bonus

    def _middlegame_terms(self, board: chess.Board, color: chess.Color) -> float:
        enemy = not color
        score = 0.0

        # we love bishop pairs
        if len(board.pieces(chess.BISHOP, color)) >= 2:
            score += 30.0

        # Rooks on open and semi-opem files
        all_pawns = board.pieces(chess.PAWN, chess.WHITE) | board.pieces(chess.PAWN, chess.BLACK)
        own_pawns = board.pieces(chess.PAWN, color)
        for sq in board.pieces(chess.ROOK, color):
            file_mask = chess.BB_FILES[chess.square_file(sq)]
            if not (all_pawns & file_mask):
                score += 20.0
            elif not (own_pawns & file_mask):
                score += 10.0

        # isolated nd doubled pawnd penalties
        for sq in own_pawns:
            f = chess.square_file(sq)
            adj_mask = chess.BB_EMPTY
            if f > 0:
                adj_mask |= chess.BB_FILES[f - 1]
            if f < 7:
                adj_mask |= chess.BB_FILES[f + 1]
            if not (own_pawns & adj_mask):
                score -= 15.0
            if len(own_pawns & chess.BB_FILES[f]) > 1:
                score -= 12.0

        # king pawn shield n direct attackers
        king_sq = board.king(color)
        if king_sq is not None:
            kf, kr = chess.square_file(king_sq), chess.square_rank(king_sq)
            direction = 1 if color == chess.WHITE else -1
            shield_ranks = [r for r in (kr + direction, kr + 2 * direction) if 0 <= r <= 7]
            for df in (-1, 0, 1):
                f = kf + df
                if 0 <= f <= 7:
                    for r in shield_ranks:
                        p = board.piece_at(chess.square(f, r))
                        if p and p.color == color and p.piece_type == chess.PAWN:
                            score += 8.0 if r == kr + direction else 4.0
            score -= 10.0 * len(board.attackers(enemy, king_sq))

        return score
