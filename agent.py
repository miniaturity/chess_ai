import random
import time
import chess
import chess.polyglot

from tt import EXACT, LOWER, UPPER, SearchContext, TTEntry

MATE_SCORE = 99999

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
    chess.KING: 20000,
}

EVAL_PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 0,
}

PHASE_WEIGHTS = (
    (chess.KNIGHT, 1),
    (chess.BISHOP, 1),
    (chess.ROOK, 2),
    (chess.QUEEN, 4),
)

PASSED_PAWN_BONUS_BY_RANK = (0, 12, 18, 28, 45, 75, 120, 0)

ADJACENT_FILE_MASKS = tuple(
    (int(chess.BB_FILES[f - 1]) if f > 0 else 0)
    | (int(chess.BB_FILES[f + 1]) if f < 7 else 0)
    for f in range(8)
)

FILE_AND_ADJACENT_MASKS = tuple(
    int(chess.BB_FILES[f]) | ADJACENT_FILE_MASKS[f]
    for f in range(8)
)

WHITE_PASSER_MASKS = [0] * 64
BLACK_PASSER_MASKS = [0] * 64
WHITE_OUTPOST_MASKS = [0] * 64
BLACK_OUTPOST_MASKS = [0] * 64

for sq in chess.SQUARES:
    f = chess.square_file(sq)
    r = chess.square_rank(sq)
    mask_files = FILE_AND_ADJACENT_MASKS[f]
    adj_files = ADJACENT_FILE_MASKS[f]

    w_mask = 0
    w_outpost = 0
    for rr in range(r + 1, 8):
        rank_bb = int(chess.BB_RANKS[rr])
        w_mask |= rank_bb & mask_files
        w_outpost |= rank_bb & adj_files
    WHITE_PASSER_MASKS[sq] = w_mask
    WHITE_OUTPOST_MASKS[sq] = w_outpost

    b_mask = 0
    b_outpost = 0
    for rr in range(0, r):
        rank_bb = int(chess.BB_RANKS[rr])
        b_mask |= rank_bb & mask_files
        b_outpost |= rank_bb & adj_files
    BLACK_PASSER_MASKS[sq] = b_mask
    BLACK_OUTPOST_MASKS[sq] = b_outpost

CENTER_SQUARES = (chess.D4, chess.E4, chess.D5, chess.E5)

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


def _build_board_fen_book() -> dict[tuple[str, chess.Color], list[str]]:
    """Build a transposition-friendly book keyed by (piece placement, side to move)."""
    book: dict[tuple[str, chess.Color], list[str]] = {}
    for line, sans in OPENING_BOOK.items():
        b = chess.Board()
        ok = True
        for uci in line:
            move = chess.Move.from_uci(uci)
            if move not in b.legal_moves:
                ok = False
                break
            b.push(move)
        if ok:
            key = (b.board_fen(), b.turn)
            existing = book.setdefault(key, [])
            for san in sans:
                if san not in existing:
                    existing.append(san)
    return book


BOARD_FEN_BOOK: dict[tuple[str, chess.Color], list[str]] = _build_board_fen_book()


class _SearchTimeout(Exception):
    pass


class ChessAgent:
    def __init__(
        self,
        color: chess.Color,
        max_depth: int = 4,
        use_book: bool = True,
        time_limit_s: float | None = None,
        ctx: SearchContext | None = None,
    ):
        self.color = color
        self.max_depth = max_depth
        self.use_book = use_book
        self.time_limit_s = time_limit_s
        self.ctx = ctx if ctx is not None else SearchContext()
        self._deadline: float | None = None
        self.tricky_mode = True

    def _check_time(self) -> None:
        if self._deadline is not None and time.perf_counter() >= self._deadline:
            raise _SearchTimeout()

    @staticmethod
    def _to_tt_score(score: float, ply: int) -> float:
        if score >= MATE_SCORE - 500:
            return score + ply
        if score <= -MATE_SCORE + 500:
            return score - ply
        return score

    @staticmethod
    def _from_tt_score(score: float, ply: int) -> float:
        if score >= MATE_SCORE - 500:
            return score - ply
        if score <= -MATE_SCORE + 500:
            return score + ply
        return score

    @staticmethod
    def _attackers_to_square(
        board: chess.Board,
        square: chess.Square,
        occupancy: int,
    ) -> int:
        """Return bitboard of all pieces (both colors) attacking `square` given `occupancy`."""
        diag_sliders = board.bishops | board.queens
        orth_sliders = board.rooks | board.queens

        diag_attacks = chess.BB_DIAG_ATTACKS[square][occupancy & chess.BB_DIAG_MASKS[square]]
        orth_attacks = (
            chess.BB_RANK_ATTACKS[square][occupancy & chess.BB_RANK_MASKS[square]]
            | chess.BB_FILE_ATTACKS[square][occupancy & chess.BB_FILE_MASKS[square]]
        )

        return (
            (chess.BB_PAWN_ATTACKS[chess.BLACK][square] & board.pawns & board.occupied_co[chess.WHITE])
            | (chess.BB_PAWN_ATTACKS[chess.WHITE][square] & board.pawns & board.occupied_co[chess.BLACK])
            | (chess.BB_KNIGHT_ATTACKS[square] & board.knights)
            | (chess.BB_KING_ATTACKS[square] & board.kings)
            | (diag_attacks & diag_sliders)
            | (orth_attacks & orth_sliders)
        ) & occupancy

    def _see_capture(self, board: chess.Board, move: chess.Move) -> int:
        """X-ray-aware Static Exchange Evaluation (SEE) for a capture move."""
        if not board.is_capture(move):
            return 0

        from_sq = move.from_square
        to_sq = move.to_square
        side = board.turn

        attacker_pt = board.piece_type_at(from_sq)
        if attacker_pt is None:
            return 0

        if board.is_en_passant(move):
            victim_val = PIECE_VALUES[chess.PAWN]
        else:
            victim_pt = board.piece_type_at(to_sq)
            victim_val = PIECE_VALUES[victim_pt] if victim_pt is not None else 0

        promo_gain = (
            PIECE_VALUES[move.promotion] - PIECE_VALUES[chess.PAWN]
            if move.promotion
            else 0
        )
        current_piece_type = move.promotion if move.promotion else attacker_pt

        gain = [0] * 32
        depth = 0
        gain[0] = victim_val + promo_gain

        occupancy = int(board.occupied) & ~int(chess.BB_SQUARES[from_sq])
        if board.is_en_passant(move):
            ep_pawn_sq = chess.square(chess.square_file(to_sq), chess.square_rank(from_sq))
            occupancy &= ~int(chess.BB_SQUARES[ep_pawn_sq])

        turn = not side
        while True:
            all_attackers = self._attackers_to_square(board, to_sq, occupancy)
            side_attackers = all_attackers & board.occupied_co[turn]
            if not side_attackers:
                break

            # Find least valuable attacker for `turn`
            atk_sq = None
            atk_pt = None
            for pt, bb in (
                (chess.PAWN, board.pawns),
                (chess.KNIGHT, board.knights),
                (chess.BISHOP, board.bishops),
                (chess.ROOK, board.rooks),
                (chess.QUEEN, board.queens),
                (chess.KING, board.kings),
            ):
                subset = side_attackers & bb
                if subset:
                    atk_sq = chess.lsb(subset)
                    atk_pt = pt
                    break

            if atk_sq is None or atk_pt is None:
                break

            depth += 1
            gain[depth] = PIECE_VALUES[current_piece_type] - gain[depth - 1]
            if max(-gain[depth - 1], gain[depth]) < 0:
                break

            occupancy &= ~int(chess.BB_SQUARES[atk_sq])
            current_piece_type = atk_pt
            turn = not turn

        while depth > 0:
            depth -= 1
            gain[depth] = -max(-gain[depth], gain[depth + 1])

        return int(gain[0])

    def _opponent_error_bonus(self, board: chess.Board, move: chess.Move, reply_depth: int = 2) -> float:
        """
        Measure how easy it is for the opponent to blunder after `move`.
        Returns a bonus in centipawns based on how badly the opponent's 2nd/3rd best replies fail.
        """
        board.push(move)
        if board.is_checkmate():
            board.pop()
            return 0.0

        replies = list(board.legal_moves)
        if len(replies) <= 1:
            board.pop()
            return 0.0

        # Score each opponent reply from the OPPONENT'S perspective (higher = better for opponent)
        reply_scores: list[float] = []
        ordered_replies = self._order_moves(board, replies, ply=1)[:10]  # top 10 most plausible replies
        for reply in ordered_replies:
            board.push(reply)
            # Negamax returns score for side-to-move (us), so negate for opponent's view
            opp_score = -self._negamax(
                board,
                max(0, reply_depth - 1),
                float("-inf"),
                float("inf"),
                ply=2,
                allow_null=False,
            )
            board.pop()
            reply_scores.append(opp_score)

        board.pop()

        if len(reply_scores) < 2:
            return 0.0

        # sort from opponent's BEST reply to WORST reply
        reply_scores.sort(reverse=True)
        best_reply = reply_scores[0]
        second_reply = reply_scores[1]
        third_reply = reply_scores[2] if len(reply_scores) >= 3 else second_reply

        # how much the opponent loses if they miss the #1 defense
        drop_to_2nd = max(0.0, best_reply - second_reply)
        drop_to_3rd = max(0.0, best_reply - third_reply)

        # cap the drops so a single crazy blunder doesn't completely override objective play
        bonus = min(drop_to_2nd, 300.0) * 0.20 + min(drop_to_3rd, 300.0) * 0.10

        # extra nudge for forcing moves (checks) that narrow the opponent's options
        if board.gives_check(move):
            bonus += 15.0

        return bonus

    def _pick_tricky_move(
        self,
        board: chess.Board,
        best_move: chess.Move,
        best_score: float,
        max_concession: float = 65.0,
    ) -> chess.Move:
        """
        Re-rank top root moves by combining objective score with opponent-mistake potential.
        `max_concession` is the max centipawns we're willing to give up for a trickier position.
        """
        # don't mess with forced mates or completely lost/winning endgames
        if abs(best_score) > 500:
            return best_move

        # collect top 5 candidate moves via a fast shallow pass
        candidates: list[tuple[chess.Move, float]] = [(best_move, best_score)]
        ordered = self._order_moves(board, list(board.legal_moves), ply=0, tt_move=best_move)

        for move in ordered:
            if move == best_move:
                continue
            if len(candidates) >= 5:
                break
            board.push(move)
            # Only care if the move is within `max_concession` of best_score
            floor = best_score - max_concession
            score = -self._negamax(
                board,
                max(1, self.max_depth - 2),
                -best_score - 50,
                -floor,
                ply=1,
                allow_null=True,
            )
            board.pop()
            if score >= floor:
                candidates.append((move, score))

        if len(candidates) == 1:
            return best_move

        chosen_move = best_move
        chosen_practical_score = float("-inf")

        for move, obj_score in candidates:
            trap_bonus = self._opponent_error_bonus(board, move, reply_depth=2)
            practical_score = obj_score + trap_bonus
            if practical_score > chosen_practical_score:
                chosen_practical_score = practical_score
                chosen_move = move

        return chosen_move

    def _book_move(self, board: chess.Board) -> chess.Move | None:
        if not self.use_book or board.fullmove_number > 8:
            return None
        history = tuple(m.uci() for m in board.move_stack)
        candidates = OPENING_BOOK.get(history) or BOARD_FEN_BOOK.get((board.board_fen(), board.turn))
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
        """Return the best legal move using opening book + iterative deepening Negamax + TT."""
        legal_moves = list(board.legal_moves)
        if not legal_moves:
            raise ValueError("No legal moves available.")

        book_move = self._book_move(board)
        if book_move is not None:
            return book_move

        ordered_init = self._order_moves(board, legal_moves, ply=0)
        best_move = ordered_init[0]
        self._deadline = (
            time.perf_counter() + self.time_limit_s
            if self.time_limit_s is not None
            else None
        )

        prev_score: float | None = None
        completed_any_depth = False
        try:
            for depth in range(1, self.max_depth + 1):
                if depth > 1:
                    self._check_time()

                # Aspiration windows from depth 3 onward
                if prev_score is not None and depth >= 3 and abs(prev_score) < MATE_SCORE - 1000:
                    window = 50.0
                    alpha = prev_score - window
                    beta = prev_score + window
                    while True:
                        move, score = self._search_root(
                            board, depth, tt_move=best_move, alpha=alpha, beta=beta
                        )
                        if score <= alpha:
                            window *= 2.0
                            alpha = float("-inf") if window > 500.0 else prev_score - window
                        elif score >= beta:
                            window *= 2.0
                            beta = float("inf") if window > 500.0 else prev_score + window
                        else:
                            best_move = move
                            prev_score = score
                            completed_any_depth = True
                            break
                else:
                    move, score = self._search_root(
                        board, depth, tt_move=best_move, alpha=float("-inf"), beta=float("inf")
                    )
                    best_move = move
                    prev_score = score
                    completed_any_depth = True
        except _SearchTimeout:
            if not completed_any_depth:
                return best_move
        finally:
            self._deadline = None

        if self.tricky_mode and prev_score is not None:
            try:
                return self._pick_tricky_move(board, best_move, prev_score)
            except _SearchTimeout:
                return best_move

        return best_move

    def _search_root(
        self,
        board: chess.Board,
        depth: int,
        tt_move: chess.Move | None,
        alpha: float,
        beta: float,
    ) -> tuple[chess.Move, float]:
        ordered = self._order_moves(board, list(board.legal_moves), ply=0, tt_move=tt_move)
        best_move = ordered[0]
        best_score = float("-inf")
        alpha_orig = alpha
        flag = UPPER

        for idx, move in enumerate(ordered):
            board.push(move)
            if idx == 0:
                score = -self._negamax(board, depth - 1, -beta, -alpha, ply=1, allow_null=True)
            else:
                # Principal Variation Search (null-window scout)
                score = -self._negamax(board, depth - 1, -alpha - 1, -alpha, ply=1, allow_null=True)
                if alpha < score < beta:
                    score = -self._negamax(board, depth - 1, -beta, -alpha, ply=1, allow_null=True)
            board.pop()

            if score > best_score:
                best_score = score
                best_move = move
            if best_score > alpha:
                alpha = best_score
                flag = EXACT
            if alpha >= beta:
                flag = LOWER
                break
            self._check_time()

        if best_score <= alpha_orig:
            flag = UPPER

        key = chess.polyglot.zobrist_hash(board)
        self.ctx.tt_put(
            key,
            TTEntry(depth, self._to_tt_score(best_score, ply=0), flag, best_move),
        )
        return best_move, best_score

    def _negamax(
        self,
        board: chess.Board,
        depth: int,
        alpha: float,
        beta: float,
        ply: int,
        allow_null: bool,
    ) -> float:
        """Negamax with Alpha-Beta, TT, Check Extensions, NMP, PVS, LMR, killers, and history."""
        self._check_time()

        if (
            board.is_insufficient_material()
            or board.is_fifty_moves()
            or board.is_repetition(2)
        ):
            return 0.0

        alpha_orig = alpha
        key = chess.polyglot.zobrist_hash(board)
        entry = self.ctx.tt_get(key)
        tt_move = entry.best_move if entry is not None else None

        if entry is not None and entry.depth >= depth:
            tt_score = self._from_tt_score(entry.score, ply)
            if entry.flag == EXACT:
                return tt_score
            if entry.flag == LOWER:
                alpha = max(alpha, tt_score)
            elif entry.flag == UPPER:
                beta = min(beta, tt_score)
            if alpha >= beta:
                return tt_score

        in_check = board.is_check()
        legal_moves = list(board.legal_moves)
        if not legal_moves:
            return -(MATE_SCORE - ply) if in_check else 0.0

        # Check extension to prevent horizon-effect tactical blunders
        if in_check:
            depth += 1

        if depth <= 0:
            return self._quiescence(board, alpha, beta, ply=ply, qs_depth=10)

        turn = board.turn

        # Reverse Futility Pruning: if static eval is way above beta at shallow depth, prune
        if (
            not in_check
            and depth <= 2
            and ply > 0
            and abs(beta) < MATE_SCORE - 500
        ):
            static_eval = self.evaluate_side_to_move(board)
            if static_eval - 120 * depth >= beta:
                return static_eval

        # Null-move pruning (only when static eval is already >= beta)
        has_non_pawn = bool(
            (board.knights | board.bishops | board.rooks | board.queens)
            & board.occupied_co[turn]
        )
        if (
            allow_null
            and depth >= 3
            and not in_check
            and has_non_pawn
            and ply > 0
            and abs(beta) < MATE_SCORE - 500
            and self.evaluate_side_to_move(board) >= beta
        ):
            reduction = 2 + (1 if depth >= 6 else 0)
            board.push(chess.Move.null())
            null_score = -self._negamax(
                board, max(0, depth - 1 - reduction), -beta, -beta + 1, ply + 1, allow_null=False
            )
            board.pop()
            if null_score >= beta:
                return beta

        ordered_moves = self._order_moves(board, legal_moves, ply=ply, tt_move=tt_move)
        best_move: chess.Move | None = None
        best_score = float("-inf")

        for idx, move in enumerate(ordered_moves):
            is_capture = board.is_capture(move)
            board.push(move)

            # Late Move Reductions (LMR) on late quiet non-promotion moves outside check
            if (
                idx >= 4
                and depth >= 3
                and not is_capture
                and not move.promotion
                and not in_check
                and not board.is_check()
            ):
                reduction = 2 if idx >= 8 and depth >= 4 else 1
                score = -self._negamax(
                    board, depth - 1 - reduction, -alpha - 1, -alpha, ply + 1, allow_null=True
                )
                if score > alpha:
                    score = -self._negamax(board, depth - 1, -beta, -alpha, ply + 1, allow_null=True)
            elif idx == 0:
                score = -self._negamax(board, depth - 1, -beta, -alpha, ply + 1, allow_null=True)
            else:
                score = -self._negamax(board, depth - 1, -alpha - 1, -alpha, ply + 1, allow_null=True)
                if alpha < score < beta:
                    score = -self._negamax(board, depth - 1, -beta, -alpha, ply + 1, allow_null=True)

            board.pop()

            if score > best_score:
                best_score = score
                best_move = move
            if best_score > alpha:
                alpha = best_score
            if alpha >= beta:
                if not is_capture:
                    self.ctx.record_killer(ply, move)
                    h_key = (turn, move.from_square, move.to_square)
                    self.ctx.history[h_key] = self.ctx.history.get(h_key, 0) + depth * depth
                break

        if best_score <= alpha_orig:
            flag = UPPER
        elif best_score >= beta:
            flag = LOWER
        else:
            flag = EXACT

        self.ctx.tt_put(
            key,
            TTEntry(depth, self._to_tt_score(best_score, ply), flag, best_move),
        )
        return best_score

    def _quiescence(
        self,
        board: chess.Board,
        alpha: float,
        beta: float,
        ply: int = 0,
        qs_depth: int = 10,
    ) -> float:
        """Negamax quiescence search on captures, promotions, and first-ply checks."""
        self._check_time()

        if (
            board.is_insufficient_material()
            or board.is_fifty_moves()
            or board.is_repetition(2)
        ):
            return 0.0

        in_check = board.is_check()
        if in_check:
            evasions = list(board.legal_moves)
            if not evasions:
                return -(MATE_SCORE - ply)
            if qs_depth <= 0:
                return self.evaluate_side_to_move(board)
            for move in self._order_moves(board, evasions, ply=ply):
                board.push(move)
                score = -self._quiescence(board, -beta, -alpha, ply + 1, qs_depth - 1)
                board.pop()
                if score >= beta:
                    return beta
                if score > alpha:
                    alpha = score
            return alpha

        stand_pat = self.evaluate_side_to_move(board)
        if qs_depth <= 0:
            return stand_pat
        if stand_pat >= beta:
            return beta
        if stand_pat > alpha:
            alpha = stand_pat

        # Delta pruning: if even winning a queen cannot improve alpha, stop
        if stand_pat + 975.0 < alpha:
            return alpha

        # First ply of quiescence: include captures, promotions, and quiet checks (catches checking forks)
        if qs_depth == 10:
            tactical_moves = [
                m
                for m in board.legal_moves
                if board.is_capture(m) or m.promotion or board.gives_check(m)
            ]
        else:
            tactical_moves = list(board.generate_legal_captures())

        for move in self._order_moves(board, tactical_moves, ply=ply):
            # Only apply SEE pruning to non-promotion captures
            if board.is_capture(move) and not move.promotion:
                attacker_pt = board.piece_type_at(move.from_square) or chess.PAWN
                victim_pt = (
                    chess.PAWN
                    if board.is_en_passant(move)
                    else (board.piece_type_at(move.to_square) or chess.PAWN)
                )
                if EVAL_PIECE_VALUES[attacker_pt] > EVAL_PIECE_VALUES[victim_pt]:
                    if self._see_capture(board, move) < 0:
                        continue

            board.push(move)
            score = -self._quiescence(board, -beta, -alpha, ply + 1, qs_depth - 1)
            board.pop()
            if score >= beta:
                return beta
            if score > alpha:
                alpha = score

        return alpha
    
    def _order_moves(
        self,
        board: chess.Board,
        moves: list[chess.Move],
        ply: int = 0,
        tt_move: chess.Move | None = None,
    ) -> list[chess.Move]:
        """Order TT move, MVV-LVA captures, promotions, killers, and history."""
        killer_slots = self.ctx.killers.get(ply)
        killer0 = killer_slots[0] if killer_slots else None
        killer1 = killer_slots[1] if killer_slots and len(killer_slots) > 1 else None
        turn = board.turn
        history = self.ctx.history

        scored: list[tuple[int, chess.Move]] = []
        for move in moves:
            if tt_move is not None and move == tt_move:
                scored.append((1_000_000, move))
                continue

            score = 0
            if board.is_capture(move):
                attacker_pt = board.piece_type_at(move.from_square) or chess.PAWN
                victim_pt = (
                    chess.PAWN
                    if board.is_en_passant(move)
                    else (board.piece_type_at(move.to_square) or chess.PAWN)
                )
                score += 20000 + EVAL_PIECE_VALUES[victim_pt] * 10 - EVAL_PIECE_VALUES[attacker_pt]
            else:
                if move == killer0:
                    score += 5000
                elif move == killer1:
                    score += 4500
                else:
                    h_val = history.get((turn, move.from_square, move.to_square), 0)
                    score += h_val if h_val < 3500 else 3500

            if move.promotion:
                score += 15000 + EVAL_PIECE_VALUES[move.promotion]

            scored.append((score, move))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [move for _, move in scored]

    def _pst_score(self, board: chess.Board, piece_type: chess.PieceType, table: list[int]) -> float:
        score = 0.0
        for sq in board.pieces(piece_type, chess.WHITE):
            score += table[sq]
        for sq in board.pieces(piece_type, chess.BLACK):
            score -= table[chess.square_mirror(sq)]
        return score


    def _game_phase(self, board: chess.Board) -> float:
        """Return 1.0 in full middlegame, tapering toward 0.0 in the endgame."""
        total = 24.0
        phase = 0
        for pt, w in PHASE_WEIGHTS:
            phase += (len(board.pieces(pt, chess.WHITE)) + len(board.pieces(pt, chess.BLACK))) * w
        return min(phase, total) / total

    def _hanging_penalty_stm(self, board: chess.Board) -> float:
        """Turn-aware hanging/fork penalty from board.turn's perspective."""
        us = board.turn
        them = not us

        def hanging_values(side: chess.Color, enemy: chess.Color) -> list[int]:
            enemy_pawns = int(board.pieces(chess.PAWN, enemy))
            # Squares attacked by enemy pawns (cheap bitboard shift)
            if enemy == chess.WHITE:
                enemy_pawn_atks = ((enemy_pawns & ~chess.BB_FILE_A) << 7) | ((enemy_pawns & ~chess.BB_FILE_H) << 9)
            else:
                enemy_pawn_atks = ((enemy_pawns & ~chess.BB_FILE_H) >> 7) | ((enemy_pawns & ~chess.BB_FILE_A) >> 9)

            hanging: list[int] = []
            for pt in (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT):
                val = EVAL_PIECE_VALUES[pt]
                for sq in board.pieces(pt, side):
                    # Attacked by an enemy pawn (almost always a losing trade for a piece)
                    if enemy_pawn_atks & (1 << sq):
                        hanging.append(val - 100)
                    elif board.is_attacked_by(enemy, sq) and not board.is_attacked_by(side, sq):
                        hanging.append(val)
            return hanging

        our_hanging = hanging_values(us, them)
        their_hanging = hanging_values(them, us)

        penalty = 0.0
        # It's our turn: we can save 1 piece, so if 2+ are hanging (a fork!), penalize the 2nd biggest
        if len(our_hanging) >= 2:
            our_hanging.sort(reverse=True)
            penalty -= our_hanging[1] * 0.75

        # It's our turn: we can capture their biggest hanging piece right now
        if their_hanging:
            penalty += max(their_hanging) * 0.50

        return penalty

    def evaluate_side_to_move(self, board: chess.Board) -> float:
        """Evaluate from board.turn's perspective for Negamax."""
        white_eval = self._evaluate_white(board)
        return white_eval if board.turn == chess.WHITE else -white_eval

    def evaluate_board(self, board: chess.Board) -> float:
        """Evaluate from self.color's perspective (for compatibility)."""
        white_eval = self._evaluate_white(board)
        return white_eval if self.color == chess.WHITE else -white_eval

    def _evaluate_white(self, board: chess.Board) -> float:
        if board.is_insufficient_material():
            return 0.0
        if board.is_checkmate():
            return -MATE_SCORE if board.turn == chess.WHITE else MATE_SCORE
        if board.is_stalemate():
            return 0.0

        white_score = 0.0
        black_score = 0.0
        for pt, val in EVAL_PIECE_VALUES.items():
            if val == 0:
                continue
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

        # dmoothly tapered opening/middlegame principles (no hard move-number cliff)
        opening_diff = phase * (
            self._opening_bonus(board, chess.WHITE) - self._opening_bonus(board, chess.BLACK)
        )

        knowledge_diff = self._positional_knowledge(board, chess.WHITE, phase) - self._positional_knowledge(
            board, chess.BLACK, phase
        )

        return (white_score - black_score) + pst_diff + opening_diff + knowledge_diff

    def _opening_bonus(self, board: chess.Board, color: chess.Color) -> float:
        bonus = 0.0
        back_rank = 0 if color == chess.WHITE else 7
        home_e_pawn = chess.E2 if color == chess.WHITE else chess.E7
        home_d_pawn = chess.D2 if color == chess.WHITE else chess.D7

        # mild development bonus (kept small so it doesn't override tactical safety)
        undeveloped_minors = 0
        for sq in board.pieces(chess.KNIGHT, color):
            if chess.square_rank(sq) != back_rank:
                bonus += 10.0
            else:
                undeveloped_minors += 1
        for sq in board.pieces(chess.BISHOP, color):
            if chess.square_rank(sq) != back_rank:
                bonus += 12.0
            else:
                undeveloped_minors += 1

        # discourage blocking central pawns with pieces
        for home_sq in (home_e_pawn, home_d_pawn):
            piece = board.piece_at(home_sq)
            if piece is None:
                bonus += 10.0
            elif piece.color == color and piece.piece_type != chess.PAWN:
                bonus -= 18.0

        # discourage early queen sorties while minors are undeveloped
        for sq in board.pieces(chess.QUEEN, color):
            if chess.square_rank(sq) != back_rank:
                bonus -= 12.0 * undeveloped_minors

        # central occupation and control
        for sq in CENTER_SQUARES:
            piece = board.piece_at(sq)
            if piece is not None and piece.color == color:
                bonus += 16.0 if piece.piece_type == chess.PAWN else 8.0
            bonus += 3.0 * len(board.attackers(color, sq))

        # castling & king safety
        king_sq = board.king(color)
        if king_sq is not None:
            king_file = chess.square_file(king_sq)
            if chess.square_rank(king_sq) == back_rank and king_file in (6, 2):
                bonus += 45.0
            elif board.has_castling_rights(color):
                bonus += 15.0
            else:
                bonus -= 20.0

        return bonus

    def _positional_knowledge(self, board: chess.Board, color: chess.Color, phase: float) -> float:
        enemy = not color
        score = 0.0

        all_pawns = int(board.pawns)
        own_pawns = int(board.pieces(chess.PAWN, color))
        enemy_pawns = int(board.pieces(chess.PAWN, enemy))
        own_rooks = board.pieces(chess.ROOK, color)

        # Bishop pair (stronger in open positions with fewer pawns)
        if len(board.pieces(chess.BISHOP, color)) >= 2:
            pawn_count = all_pawns.bit_count()
            score += 22.0 + 18.0 * (1.0 - min(pawn_count / 16.0, 1.0))

        # Rook files, 7th-rank invasion, and doubled rooks
        seventh_rank = 6 if color == chess.WHITE else 1
        rook_files: list[int] = []
        for sq in own_rooks:
            f = chess.square_file(sq)
            rook_files.append(f)
            file_mask = int(chess.BB_FILES[f])
            if not (all_pawns & file_mask):
                score += 22.0
            elif not (own_pawns & file_mask):
                score += 11.0
            if chess.square_rank(sq) == seventh_rank:
                score += 24.0

        if len(rook_files) >= 2:
            for i in range(len(rook_files)):
                for j in range(i + 1, len(rook_files)):
                    if rook_files[i] == rook_files[j]:
                        score += 14.0

        # Pawn structure: isolated, doubled, and passed pawns (phase-scaled)
        for sq in chess.SquareSet(own_pawns):
            f = chess.square_file(sq)
            r = chess.square_rank(sq)

            if not (own_pawns & ADJACENT_FILE_MASKS[f]):
                score -= 15.0
            if (own_pawns & int(chess.BB_FILES[f])).bit_count() > 1:
                score -= 12.0

            passer_mask = WHITE_PASSER_MASKS[sq] if color == chess.WHITE else BLACK_PASSER_MASKS[sq]
            if not (enemy_pawns & passer_mask):
                adv_rank = r if color == chess.WHITE else 7 - r
                base_bonus = PASSED_PAWN_BONUS_BY_RANK[adv_rank]
                score += base_bonus * (0.45 + 0.85 * (1.0 - phase))
                if board.attackers(color, sq):
                    score += 12.0

        # knight outposts: ranks 4-6 (for White) or 3-5 (for Black), safe from enemy pawns
        for sq in board.pieces(chess.KNIGHT, color):
            r = chess.square_rank(sq)
            adv_rank = r if color == chess.WHITE else 7 - r
            if 3 <= adv_rank <= 5:
                outpost_mask = WHITE_OUTPOST_MASKS[sq] if color == chess.WHITE else BLACK_OUTPOST_MASKS[sq]
                if not (enemy_pawns & outpost_mask):
                    pawn_defenders = chess.BB_PAWN_ATTACKS[enemy][sq] & own_pawns
                    score += 22.0 if pawn_defenders else 10.0

        # king-zone attack pressure (encourages sharp, hard-to-defend attacks)
        enemy_king_sq = board.king(enemy)
        if enemy_king_sq is not None and phase > 0.25:
            king_zone = int(chess.BB_KING_ATTACKS[enemy_king_sq]) | (1 << enemy_king_sq)
            attack_units = 0
            for pt, weight in (
                (chess.KNIGHT, 2),
                (chess.BISHOP, 2),
                (chess.ROOK, 3),
                (chess.QUEEN, 5),
            ):
                for sq in board.pieces(pt, color):
                    if int(board.attacks_mask(sq)) & king_zone:
                        attack_units += weight
            # Non-linear scaling: 1 piece near the king is harmless; 3+ pieces is a real attack
            if attack_units >= 4:
                score += (attack_units * attack_units) * 1.2 * phase

        return score