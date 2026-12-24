import math
import random
import time
import chess
import chess.polyglot

from tt import EXACT, LOWER, UPPER, SearchContext, TTEntry

MATE_SCORE = 99999
INF = 10_000_000
NO_EVAL = -1_000_000
MAX_PLY = 64
QS_MAX_DEPTH = 10
MAX_HISTORY = 3500
MAX_EXT_OFFSET = 4
EVAL_CACHE_LIMIT = 65536
PAWN_CACHE_LIMIT = 65536

# Local aliases to avoid module attribute lookups in hot loops
_BB_SQUARES = chess.BB_SQUARES
_BB_ALL = chess.BB_ALL
_BB_FILE_A = chess.BB_FILE_A
_BB_FILE_H = chess.BB_FILE_H
_BB_RANK_1 = chess.BB_RANK_1
_BB_RANK_2 = chess.BB_RANK_2
_BB_RANK_7 = chess.BB_RANK_7
_BB_RANK_8 = chess.BB_RANK_8
_BB_LIGHT_SQUARES = chess.BB_LIGHT_SQUARES
_BB_DARK_SQUARES = chess.BB_DARK_SQUARES
_BB_DIAG_MASKS = chess.BB_DIAG_MASKS
_BB_DIAG_ATTACKS = chess.BB_DIAG_ATTACKS
_BB_RANK_MASKS = chess.BB_RANK_MASKS
_BB_RANK_ATTACKS = chess.BB_RANK_ATTACKS
_BB_FILE_MASKS = chess.BB_FILE_MASKS
_BB_FILE_ATTACKS = chess.BB_FILE_ATTACKS
_BB_PAWN_ATTACKS = chess.BB_PAWN_ATTACKS
_BB_KNIGHT_ATTACKS = chess.BB_KNIGHT_ATTACKS
_BB_KING_ATTACKS = chess.BB_KING_ATTACKS
_NULL_MOVE = chess.Move.null()
_POLYGLOT_HASH = chess.polyglot.zobrist_hash

# Piece indices: 1=P, 2=N, 3=B, 4=R, 5=Q, 6=K
PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 950,
    chess.KING: 20000,
}

EVAL_PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 335,
    chess.ROOK: 500,
    chess.QUEEN: 975,
    chess.KING: 0,
}

# Fast tuple lookups indexed by chess.PieceType (0..6)
_SEE_VAL = (0, 100, 320, 330, 500, 950, 20000)
_MG_PIECE_VAL = (0, 100, 320, 335, 495, 975, 0)
_EG_PIECE_VAL = (0, 100, 305, 330, 535, 960, 0)
_PHASE_WEIGHT = (0, 0, 1, 1, 2, 4, 0)

# Tapered Piece-Square Tables (White's perspective, index 0 = a1, 63 = h8)
PAWN_PST_MG = [
      0,   0,   0,   0,   0,   0,   0,   0,
      5,  10,   5, -18, -18,  10,  14,   5,
      2,  -2,  -6,   4,   4,   0,   0,   2,
      0,   2,   8,  22,  22,   6,   2,   0,
      6,   8,  14,  28,  28,  12,   6,   4,
     16,  18,  26,  34,  34,  24,  14,  10,
     50,  50,  50,  50,  50,  50,  50,  50,
      0,   0,   0,   0,   0,   0,   0,   0,
]

PAWN_PST_EG = [
      0,   0,   0,   0,   0,   0,   0,   0,
      0,   0,   0,   0,   0,   0,   0,   0,
      2,   2,   0,  -2,  -2,   0,   2,   2,
      8,   8,   6,   6,   6,   6,   8,   8,
     18,  18,  16,  14,  14,  16,  18,  18,
     35,  35,  32,  28,  28,  32,  35,  35,
     70,  70,  70,  70,  70,  70,  70,  70,
      0,   0,   0,   0,   0,   0,   0,   0,
]

KNIGHT_PST_MG = [
    -50, -40, -30, -25, -25, -30, -40, -50,
    -38, -20,   0,   6,   6,   0, -20, -38,
    -28,   4,  12,  16,  16,  12,   4, -28,
    -26,   8,  16,  24,  24,  16,   8, -26,
    -24,  10,  20,  26,  26,  20,  10, -24,
    -26,   8,  18,  22,  22,  18,   8, -26,
    -36, -18,   0,   6,   6,   0, -18, -36,
    -52, -40, -30, -25, -25, -30, -40, -52,
]

KNIGHT_PST_EG = [
    -40, -30, -20, -15, -15, -20, -30, -40,
    -28, -16,  -5,   2,   2,  -5, -16, -28,
    -18,  -2,   8,  14,  14,   8,  -2, -18,
    -14,   4,  14,  22,  22,  14,   4, -14,
    -14,   4,  14,  22,  22,  14,   4, -14,
    -18,  -2,   8,  14,  14,   8,  -2, -18,
    -28, -16,  -5,   2,   2,  -5, -16, -28,
    -40, -30, -20, -15, -15, -20, -30, -40,
]

BISHOP_PST_MG = [
    -20, -10, -12, -10, -10, -12, -10, -20,
    -10,  10,   2,   2,   2,   2,  10, -10,
     -8,   6,  12,  14,  14,  12,   6,  -8,
     -8,   4,  12,  16,  16,  12,   4,  -8,
     -8,   8,  10,  16,  16,  10,   8,  -8,
     -8,   4,   8,  12,  12,   8,   4,  -8,
    -12,  -2,   0,   2,   2,   0,  -2, -12,
    -22, -12, -10, -10, -10, -10, -12, -22,
]

BISHOP_PST_EG = [
    -18, -10,  -8,  -6,  -6,  -8, -10, -18,
    -10,  -2,   2,   4,   4,   2,  -2, -10,
     -8,   2,   8,  10,  10,   8,   2,  -8,
     -6,   4,  10,  14,  14,  10,   4,  -6,
     -6,   4,  10,  14,  14,  10,   4,  -6,
     -8,   2,   8,  10,  10,   8,   2,  -8,
    -10,  -2,   2,   4,   4,   2,  -2, -10,
    -18, -10,  -8,  -6,  -6,  -8, -10, -18,
]

ROOK_PST_MG = [
      0,   0,   4,  10,  10,   6,   0,  -2,
     -6,   0,   0,   2,   2,   0,   0,  -6,
     -6,   0,   0,   2,   2,   0,   0,  -6,
     -6,   0,   0,   2,   2,   0,   0,  -6,
     -6,   0,   0,   2,   2,   0,   0,  -6,
     -4,   2,   2,   4,   4,   2,   2,  -4,
      8,  12,  14,  16,  16,  14,  12,   8,
      0,   0,   2,   4,   4,   2,   0,   0,
]

ROOK_PST_EG = [
     -4,  -2,   0,   2,   2,   0,  -2,  -4,
     -4,   0,   2,   4,   4,   2,   0,  -4,
     -2,   0,   2,   4,   4,   2,   0,  -2,
      0,   2,   4,   6,   6,   4,   2,   0,
      2,   4,   6,   8,   8,   6,   4,   2,
      4,   6,   8,  10,  10,   8,   6,   4,
     12,  14,  16,  18,  18,  16,  14,  12,
      2,   4,   6,   8,   8,   6,   4,   2,
]

QUEEN_PST_MG = [
    -20, -10,  -8,  -2,  -2,  -8, -10, -20,
    -10,   0,   4,   2,   2,   2,   0, -10,
     -8,   2,   4,   4,   4,   4,   2,  -8,
     -4,   0,   4,   6,   6,   4,   0,  -4,
     -4,   0,   4,   6,   6,   4,   0,  -4,
     -8,   0,   4,   4,   4,   4,   0,  -8,
    -10,   0,   0,   0,   0,   0,   0, -10,
    -20, -10, -10,  -5,  -5, -10, -10, -20,
]

QUEEN_PST_EG = [
    -24, -14, -10,  -6,  -6, -10, -14, -24,
    -14,  -4,   0,   2,   2,   0,  -4, -14,
    -10,   0,   8,  10,  10,   8,   0, -10,
     -6,   2,  10,  16,  16,  10,   2,  -6,
     -6,   2,  10,  16,  16,  10,   2,  -6,
    -10,   0,   8,  10,  10,   8,   0, -10,
    -14,  -4,   0,   2,   2,   0,  -4, -14,
    -24, -14, -10,  -6,  -6, -10, -14, -24,
]

KING_PST_MG = [
     24,  34,  12,  -6,  -4,   8,  34,  24,
     20,  22,   0,  -4,  -4,   0,  22,  20,
    -12, -20, -22, -24, -24, -22, -20, -12,
    -22, -30, -32, -40, -40, -32, -30, -22,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -32, -40, -42, -52, -52, -42, -40, -32,
    -32, -40, -42, -52, -52, -42, -40, -32,
    -32, -40, -42, -52, -52, -42, -40, -32,
]

KING_PST_EG = [
    -44, -28, -22, -16, -16, -22, -28, -44,
    -28, -12,   0,   4,   4,   0, -12, -28,
    -20,  -4,  16,  24,  24,  16,  -4, -20,
    -16,  -2,  24,  36,  36,  24,  -2, -16,
    -16,  -2,  24,  36,  36,  24,  -2, -16,
    -20,  -4,  16,  24,  24,  16,  -4, -20,
    -28, -14,  -4,   2,   2,  -4, -14, -28,
    -44, -28, -22, -16, -16, -22, -28, -44,
]

# Precomputed MG/EG tables with material baked in: table[color_int][piece_type][sq]
# color_int: 0 = BLACK, 1 = WHITE
_RAW_MG_TABLES = (None, PAWN_PST_MG, KNIGHT_PST_MG, BISHOP_PST_MG, ROOK_PST_MG, QUEEN_PST_MG, KING_PST_MG)
_RAW_EG_TABLES = (None, PAWN_PST_EG, KNIGHT_PST_EG, BISHOP_PST_EG, ROOK_PST_EG, QUEEN_PST_EG, KING_PST_EG)

_MG_PST: list[list[list[int]]] = [[[] for _ in range(7)] for _ in range(2)]
_EG_PST: list[list[list[int]]] = [[[] for _ in range(7)] for _ in range(2)]
_MG_PST_DELTA: list[list[list[int]]] = [[[] for _ in range(7)] for _ in range(2)]

for _pt in range(1, 7):
    _rmg = _RAW_MG_TABLES[_pt]
    _reg = _RAW_EG_TABLES[_pt]
    assert _rmg is not None and _reg is not None
    _mg_base = _MG_PIECE_VAL[_pt]
    _eg_base = _EG_PIECE_VAL[_pt]
    _MG_PST[1][_pt] = [_mg_base + _rmg[sq] for sq in range(64)]
    _MG_PST[0][_pt] = [_mg_base + _rmg[sq ^ 56] for sq in range(64)]
    _EG_PST[1][_pt] = [_eg_base + _reg[sq] for sq in range(64)]
    _EG_PST[0][_pt] = [_eg_base + _reg[sq ^ 56] for sq in range(64)]
    _MG_PST_DELTA[1][_pt] = _rmg
    _MG_PST_DELTA[0][_pt] = [_rmg[sq ^ 56] for sq in range(64)]

# Keep compatibility aliases
PAWN_PST = PAWN_PST_MG
KNIGHT_PST = KNIGHT_PST_MG
BISHOP_PST = BISHOP_PST_MG
ROOK_PST = ROOK_PST_MG
QUEEN_PST = QUEEN_PST_MG

# Polyglot-identical Zobrist tables for O(1) incremental hashing
_POLY = chess.polyglot.POLYGLOT_RANDOM_ARRAY
_ZOBRIST_TURN: int = _POLY[780]
_ZOBRIST_PIECE: tuple[tuple[tuple[int, ...], ...], ...] = tuple(
    tuple(
        tuple(
            _POLY[64 * ((pt - 1) * 2 + c) + sq] if pt >= 1 else 0
            for sq in range(64)
        )
        for pt in range(7)
    )
    for c in (0, 1)
)

# Precomputed LMR logarithmic reduction table
_LMR_TABLE: tuple[tuple[int, ...], ...] = tuple(
    tuple(
        int(0.75 + math.log(d) * math.log(m) / 2.25) if d >= 1 and m >= 1 else 0
        for m in range(64)
    )
    for d in range(64)
)

# Positional & tactical tables
_PASSED_MG = (0, 5, 10, 18, 34, 62, 105, 0)
_PASSED_EG = (0, 12, 22, 38, 68, 120, 195, 0)

_MOB_KNIGHT = (-25, -12, -2, 6, 12, 17, 21, 24, 26)
_MOB_BISHOP = (-28, -14, -4, 4, 11, 17, 22, 26, 29, 32, 34, 36, 37, 38)
_MOB_ROOK = (-22, -12, -4, 2, 7, 11, 15, 18, 21, 23, 25, 27, 29, 30, 31)
_MOB_QUEEN = (
    -25, -16, -9, -4, 0, 4, 8, 11, 14, 17, 19, 21, 23, 25,
    27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 38, 39,
)

# Non-linear king-zone attack bonus (applied when >= 2 attacking pieces target the zone)
_KING_ATTACK_TABLE = (
    0, 0, 0, 8, 16, 28, 42, 58, 76, 96, 118, 140, 162, 185, 205, 220,
)

# Precomputed bitboard masks
FILE_MASKS = tuple(int(chess.BB_FILES[f]) for f in range(8))
RANK_MASKS = tuple(int(chess.BB_RANKS[r]) for r in range(8))

ADJACENT_FILE_MASKS = tuple(
    (FILE_MASKS[f - 1] if f > 0 else 0) | (FILE_MASKS[f + 1] if f < 7 else 0)
    for f in range(8)
)

FILE_AND_ADJACENT_MASKS = tuple(
    FILE_MASKS[f] | ADJACENT_FILE_MASKS[f] for f in range(8)
)

_CENTER_FILES_MASK = FILE_MASKS[2] | FILE_MASKS[3] | FILE_MASKS[4] | FILE_MASKS[5]

WHITE_PASSER_MASKS = [0] * 64
BLACK_PASSER_MASKS = [0] * 64
WHITE_OUTPOST_MASKS = [0] * 64
BLACK_OUTPOST_MASKS = [0] * 64
WHITE_BACKWARD_SUPPORT_MASKS = [0] * 64
BLACK_BACKWARD_SUPPORT_MASKS = [0] * 64
_KING_ZONE_MASKS = [0] * 64

# Empty-board full rays (include outer edge squares for fast check detection)
_EMPTY_DIAG_ATKS = tuple(_BB_DIAG_ATTACKS[sq][0] for sq in range(64))
_EMPTY_RANK_ATKS = tuple(_BB_RANK_ATTACKS[sq][0] for sq in range(64))
_EMPTY_FILE_ATKS = tuple(_BB_FILE_ATTACKS[sq][0] for sq in range(64))
_KING_RAY_MASKS = tuple(
    _EMPTY_DIAG_ATKS[sq] | _EMPTY_RANK_ATKS[sq] | _EMPTY_FILE_ATKS[sq]
    for sq in range(64)
)

_CENTER_MANHATTAN = tuple(
    max(3 - (sq & 7), (sq & 7) - 4) + max(3 - (sq >> 3), (sq >> 3) - 4)
    for sq in range(64)
)

for _sq in range(64):
    _f = _sq & 7
    _r = _sq >> 3
    _mask_files = FILE_AND_ADJACENT_MASKS[_f]
    _adj_files = ADJACENT_FILE_MASKS[_f]

    _w_mask = 0
    _w_outpost = 0
    for _rr in range(_r + 1, 8):
        _rb = RANK_MASKS[_rr]
        _w_mask |= _rb & _mask_files
        _w_outpost |= _rb & _adj_files
    WHITE_PASSER_MASKS[_sq] = _w_mask
    WHITE_OUTPOST_MASKS[_sq] = _w_outpost

    _b_mask = 0
    _b_outpost = 0
    for _rr in range(0, _r):
        _rb = RANK_MASKS[_rr]
        _b_mask |= _rb & _mask_files
        _b_outpost |= _rb & _adj_files
    BLACK_PASSER_MASKS[_sq] = _b_mask
    BLACK_OUTPOST_MASKS[_sq] = _b_outpost

    _w_supp = 0
    for _rr in range(0, _r + 1):
        _w_supp |= RANK_MASKS[_rr] & _adj_files
    WHITE_BACKWARD_SUPPORT_MASKS[_sq] = _w_supp

    _b_supp = 0
    for _rr in range(_r, 8):
        _b_supp |= RANK_MASKS[_rr] & _adj_files
    BLACK_BACKWARD_SUPPORT_MASKS[_sq] = _b_supp

    _KING_ZONE_MASKS[_sq] = _BB_KING_ATTACKS[_sq] | _BB_SQUARES[_sq]

# Precomputed king-shield file triplets
_SHIELD_FILES = tuple(
    tuple(range(max(0, f - 1), min(7, f + 1) + 1)) for f in range(8)
)

CENTER_SQUARES = (chess.D4, chess.E4, chess.D5, chess.E5)

# Compact fallback opening book: tuple of prior UCI moves -> candidate SAN responses
OPENING_BOOK: dict[tuple[str, ...], list[str]] = {
    (): ["e4", "d4", "c4", "Nf3"],
    ("e2e4",): ["e5", "c5", "e6", "c6"],
    ("e2e4", "e7e5"): ["Nf3", "Nc3"],
    ("e2e4", "e7e5", "g1f3"): ["Nc6", "Nf6"],
    ("e2e4", "e7e5", "g1f3", "b8c6"): ["Bb5", "Bc4", "d4"],
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5"): ["a6", "Nf6"],
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4"): ["Bc5", "Nf6"],
    ("e2e4", "c7c5"): ["Nf3", "Nc3", "d4"],
    ("e2e4", "c7c5", "g1f3"): ["d6", "Nc6", "e6"],
    ("e2e4", "c7c6"): ["d4"],
    ("e2e4", "e7e6"): ["d4"],
    ("d2d4",): ["d5", "Nf6", "e6"],
    ("d2d4", "d7d5"): ["c4", "Nf3"],
    ("d2d4", "d7d5", "c2c4"): ["e6", "c6", "dxc4"],
    ("d2d4", "g8f6"): ["c4", "Nf3"],
    ("d2d4", "g8f6", "c2c4"): ["e6", "g6"],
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


def _trunc_div(num: int, den: int) -> int:
    return num // den if num >= 0 else -((-num) // den)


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
        book_path: str | None = None,
    ):
        self.color = color
        self.max_depth = max_depth
        self.use_book = use_book
        self.time_limit_s = time_limit_s
        self.ctx = ctx if ctx is not None else SearchContext()
        self.book_path = book_path
        self._deadline: float | None = None
        self._nodes: int = 0
        self._countermoves: dict[tuple[bool, int, int], chess.Move] = {}
        self._cap_history: dict[tuple[bool, int, int, int], int] = {}
        self._eval_stack: list[int] = [NO_EVAL] * (MAX_PLY + 32)
        self._eval_cache: dict[int, int] = {}
        self._pawn_cache: dict[tuple[int, int], tuple[int, int, int, int]] = {}

    def _check_time(self) -> None:
        self._nodes += 1
        if (
            self._deadline is not None
            and (self._nodes & 1023) == 0
            and time.perf_counter() >= self._deadline
        ):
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
    def _piece_type_at_fast(board: chess.Board, sq_mask: int) -> int:
        if board.pawns & sq_mask:
            return 1
        if board.knights & sq_mask:
            return 2
        if board.bishops & sq_mask:
            return 3
        if board.rooks & sq_mask:
            return 4
        if board.queens & sq_mask:
            return 5
        if board.kings & sq_mask:
            return 6
        return 0

    def _push_with_hash(
        self,
        board: chess.Board,
        move: chess.Move,
        key: int,
        atk_pt: int,
        vic_pt: int,
    ) -> int:
        """Push move onto board and return the exact Polyglot Zobrist hash."""
        from_sq = move.from_square
        to_sq = move.to_square
        old_ep = board.ep_square
        old_cr = board.castling_rights
        turn_i = 1 if board.turn else 0
        diff = to_sq - from_sq
        is_special = (
            old_ep is not None
            or move.promotion is not None
            or (atk_pt == 1 and (diff == 16 or diff == -16))
            or (atk_pt == 6 and (diff == 2 or diff == -2))
        )

        board.push(move)
        if is_special or board.castling_rights != old_cr:
            return _POLYGLOT_HASH(board)

        zp_own = _ZOBRIST_PIECE[turn_i][atk_pt]
        new_key = key ^ _ZOBRIST_TURN ^ zp_own[from_sq] ^ zp_own[to_sq]
        if vic_pt:
            new_key ^= _ZOBRIST_PIECE[1 - turn_i][vic_pt][to_sq]
        return new_key

    def _update_history(
        self,
        turn: chess.Color,
        cutoff_move: chess.Move,
        quiets_tried: list[chess.Move],
        depth: int,
    ) -> None:
        """Apply history gravity bonus to cutoff move and malus to failed quiets."""
        history = self.ctx.history
        bonus = min(depth * depth, 400)

        c_key = (turn, cutoff_move.from_square, cutoff_move.to_square)
        c_val = history.get(c_key, 0)
        new_val = c_val + bonus - _trunc_div(c_val * bonus, MAX_HISTORY)
        history[c_key] = max(-MAX_HISTORY, min(MAX_HISTORY, new_val))

        for q_move in quiets_tried:
            q_key = (turn, q_move.from_square, q_move.to_square)
            q_val = history.get(q_key, 0)
            decayed = q_val - bonus - _trunc_div(q_val * bonus, MAX_HISTORY)
            history[q_key] = max(-MAX_HISTORY, min(MAX_HISTORY, decayed))

    def _update_cap_history(
        self,
        turn: chess.Color,
        cutoff_cap: tuple[int, int, int],
        caps_tried: list[tuple[int, int, int]],
        depth: int,
    ) -> None:
        """Apply capture-history gravity bonus/malus."""
        cap_hist = self._cap_history
        bonus = min(depth * depth, 400)

        c_key = (turn, cutoff_cap[0], cutoff_cap[1], cutoff_cap[2])
        c_val = cap_hist.get(c_key, 0)
        new_val = c_val + bonus - _trunc_div(c_val * bonus, MAX_HISTORY)
        cap_hist[c_key] = max(-MAX_HISTORY, min(MAX_HISTORY, new_val))

        for atk_pt, to_sq, vic_pt in caps_tried:
            q_key = (turn, atk_pt, to_sq, vic_pt)
            q_val = cap_hist.get(q_key, 0)
            decayed = q_val - bonus - _trunc_div(q_val * bonus, MAX_HISTORY)
            cap_hist[q_key] = max(-MAX_HISTORY, min(MAX_HISTORY, decayed))

    @staticmethod
    def _attackers_to_square(
        board: chess.Board,
        square: int,
        occupancy: int,
    ) -> int:
        """Return bitboard of all pieces (both colors) attacking `square` given `occupancy`."""
        queens = board.queens
        diag_sliders = board.bishops | queens
        orth_sliders = board.rooks | queens

        diag_attacks = _BB_DIAG_ATTACKS[square][occupancy & _BB_DIAG_MASKS[square]]
        orth_attacks = (
            _BB_RANK_ATTACKS[square][occupancy & _BB_RANK_MASKS[square]]
            | _BB_FILE_ATTACKS[square][occupancy & _BB_FILE_MASKS[square]]
        )

        pawns = board.pawns
        return (
            (_BB_PAWN_ATTACKS[0][square] & pawns & board.occupied_co[1])
            | (_BB_PAWN_ATTACKS[1][square] & pawns & board.occupied_co[0])
            | (_BB_KNIGHT_ATTACKS[square] & board.knights)
            | (_BB_KING_ATTACKS[square] & board.kings)
            | (diag_attacks & diag_sliders)
            | (orth_attacks & orth_sliders)
        ) & occupancy

    def _gives_check_fast(
        self,
        board: chess.Board,
        move: chess.Move,
        enemy_king_sq: int,
        occ: int,
        moving_pt: int,
        own_diag: int,
        own_orth: int,
    ) -> bool:
        """Fast bitboard check detector (direct + discovered checks, zero push/pop)."""
        if enemy_king_sq < 0:
            return False

        from_sq = move.from_square
        to_sq = move.to_square
        diff = to_sq - from_sq
        ep_sq = board.ep_square

        if (
            move.promotion is not None
            or (moving_pt == 6 and (diff == 2 or diff == -2))
            or (ep_sq is not None and moving_pt == 1 and to_sq == ep_sq)
        ):
            return board.gives_check(move)

        king_bb = _BB_SQUARES[enemy_king_sq]
        from_bb = _BB_SQUARES[from_sq]
        new_occ = (occ ^ from_bb) | _BB_SQUARES[to_sq]

        # Direct check from the moved piece on its new square
        if moving_pt == 1:
            if _BB_PAWN_ATTACKS[1 if board.turn else 0][to_sq] & king_bb:
                return True
        elif moving_pt == 2:
            if _BB_KNIGHT_ATTACKS[to_sq] & king_bb:
                return True
        elif moving_pt == 3:
            if (
                _EMPTY_DIAG_ATKS[to_sq] & king_bb
                and (_BB_DIAG_ATTACKS[to_sq][new_occ & _BB_DIAG_MASKS[to_sq]] & king_bb)
            ):
                return True
        elif moving_pt == 4:
            if (
                _EMPTY_RANK_ATKS[to_sq] & king_bb
                and (_BB_RANK_ATTACKS[to_sq][new_occ & _BB_RANK_MASKS[to_sq]] & king_bb)
            ) or (
                _EMPTY_FILE_ATKS[to_sq] & king_bb
                and (_BB_FILE_ATTACKS[to_sq][new_occ & _BB_FILE_MASKS[to_sq]] & king_bb)
            ):
                return True
        elif moving_pt == 5:
            if (
                _EMPTY_DIAG_ATKS[to_sq] & king_bb
                and (_BB_DIAG_ATTACKS[to_sq][new_occ & _BB_DIAG_MASKS[to_sq]] & king_bb)
            ) or (
                _EMPTY_RANK_ATKS[to_sq] & king_bb
                and (_BB_RANK_ATTACKS[to_sq][new_occ & _BB_RANK_MASKS[to_sq]] & king_bb)
            ) or (
                _EMPTY_FILE_ATKS[to_sq] & king_bb
                and (_BB_FILE_ATTACKS[to_sq][new_occ & _BB_FILE_MASKS[to_sq]] & king_bb)
            ):
                return True

        # Discovered check if the vacated square lies on a ray to the enemy king
        if _KING_RAY_MASKS[enemy_king_sq] & from_bb:
            not_from = ~from_bb
            if (
                _BB_DIAG_ATTACKS[enemy_king_sq][new_occ & _BB_DIAG_MASKS[enemy_king_sq]]
                & (own_diag & not_from)
            ):
                return True
            if (
                (
                    _BB_RANK_ATTACKS[enemy_king_sq][new_occ & _BB_RANK_MASKS[enemy_king_sq]]
                    | _BB_FILE_ATTACKS[enemy_king_sq][new_occ & _BB_FILE_MASKS[enemy_king_sq]]
                )
                & (own_orth & not_from)
            ):
                return True

        return False

    def _see(
        self,
        board: chess.Board,
        move: chess.Move,
        atk_pt: int = 0,
        vic_pt: int = 0,
        is_ep: bool = False,
    ) -> int:
        """X-ray-aware Static Exchange Evaluation (supports captures, promos, and quiet moves)."""
        from_sq = move.from_square
        to_sq = move.to_square
        side = board.turn

        if atk_pt == 0:
            atk_pt = self._piece_type_at_fast(board, _BB_SQUARES[from_sq])
            if atk_pt == 0:
                return 0

        if not is_ep and vic_pt == 0:
            to_bb = _BB_SQUARES[to_sq]
            if board.ep_square is not None and to_sq == board.ep_square and atk_pt == 1:
                is_ep = True
                vic_pt = 1
            elif board.occupied_co[not side] & to_bb:
                vic_pt = self._piece_type_at_fast(board, to_bb)

        victim_val = _SEE_VAL[vic_pt]
        promo_gain = (_SEE_VAL[move.promotion] - 100) if move.promotion else 0
        current_pt = move.promotion if move.promotion else atk_pt

        occ = board.occupied ^ _BB_SQUARES[from_sq]
        if is_ep:
            ep_pawn_sq = (to_sq & 7) | (from_sq & 56)
            occ &= ~_BB_SQUARES[ep_pawn_sq]

        pawns = board.pawns
        knights = board.knights
        bishops = board.bishops
        rooks = board.rooks
        queens = board.queens
        kings = board.kings
        occ_co = board.occupied_co

        # Fast path for quiet moves with no enemy attackers on destination square
        turn = not side
        all_attackers = self._attackers_to_square(board, to_sq, occ)
        side_attackers = all_attackers & occ_co[turn]
        if not side_attackers:
            return victim_val + promo_gain

        gain = [0] * 32
        depth = 0
        gain[0] = victim_val + promo_gain

        while side_attackers:
            subset = side_attackers & pawns
            if subset:
                lsb = subset & -subset
                next_pt = 1
            elif (subset := side_attackers & knights):
                lsb = subset & -subset
                next_pt = 2
            elif (subset := side_attackers & bishops):
                lsb = subset & -subset
                next_pt = 3
            elif (subset := side_attackers & rooks):
                lsb = subset & -subset
                next_pt = 4
            elif (subset := side_attackers & queens):
                lsb = subset & -subset
                next_pt = 5
            elif (subset := side_attackers & kings):
                lsb = subset & -subset
                next_pt = 6
            else:
                break

            next_occ = occ ^ lsb
            if next_pt == 6 and (
                self._attackers_to_square(board, to_sq, next_occ) & occ_co[not turn]
            ):
                break

            depth += 1
            gain[depth] = _SEE_VAL[current_pt] - gain[depth - 1]
            if max(-gain[depth - 1], gain[depth]) < 0:
                break

            occ = next_occ
            current_pt = next_pt
            turn = not turn
            all_attackers = self._attackers_to_square(board, to_sq, occ)
            side_attackers = all_attackers & occ_co[turn]

        while depth > 0:
            depth -= 1
            gain[depth] = -max(-gain[depth], gain[depth + 1])

        return gain[0]

    def _see_capture(self, board: chess.Board, move: chess.Move) -> int:
        """Backward-compatible SEE entry point for captures."""
        if not board.is_capture(move):
            return 0
        return self._see(board, move)

    def _book_move(self, board: chess.Board) -> chess.Move | None:
        if not self.use_book:
            return None

        if self.book_path is not None and board.fullmove_number <= 20:
            try:
                with chess.polyglot.open_reader(self.book_path) as reader:
                    entry = reader.weighted_choice(board)
                    if entry.move in board.legal_moves:
                        return entry.move
            except (OSError, IndexError, ValueError):
                pass

        if board.fullmove_number > 8:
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

    def _build_rep_stack(self, board: chess.Board) -> list[int]:
        """Collect Zobrist hashes strictly before the root back to halfmove_clock == 0."""
        rep_stack: list[int] = []
        tmp = board.copy(stack=True)
        while True:
            rep_stack.append(_POLYGLOT_HASH(tmp))
            if tmp.halfmove_clock == 0 or not tmp.move_stack:
                break
            tmp.pop()
        rep_stack.reverse()
        # Exclude the current root position; _search_root pushes it before recursing
        if rep_stack:
            rep_stack.pop()
        return rep_stack

    def get_move(self, board: chess.Board) -> chess.Move:
        """Return the best legal move using opening book + iterative deepening Negamax + TT."""
        legal_moves = list(board.legal_moves)
        if not legal_moves:
            raise ValueError("No legal moves available.")
        if len(legal_moves) == 1:
            return legal_moves[0]

        book_move = self._book_move(board)
        if book_move is not None:
            return book_move

        work_board = board.copy(stack=True)
        root_key = _POLYGLOT_HASH(work_board)
        rep_stack = self._build_rep_stack(work_board)
        last_move = work_board.peek() if work_board.move_stack else None

        ordered_init = self._order_moves(work_board, legal_moves, ply=0, prev_move=last_move)
        best_move = ordered_init[0]

        self._nodes = 0
        self._deadline = (
            time.perf_counter() + self.time_limit_s
            if self.time_limit_s is not None
            else None
        )

        prev_score: int | None = None
        try:
            for depth in range(1, self.max_depth + 1):
                if depth > 1:
                    self._check_time()

                # Aspiration windows from depth 3 onward
                if prev_score is not None and depth >= 3 and abs(prev_score) < MATE_SCORE - 1000:
                    window = 35
                    alpha = prev_score - window
                    beta = prev_score + window
                    while True:
                        move, score = self._search_root(
                            work_board,
                            depth,
                            tt_move=best_move,
                            alpha=alpha,
                            beta=beta,
                            root_key=root_key,
                            rep_stack=rep_stack,
                        )
                        if score <= alpha:
                            beta = (alpha + beta) // 2 if beta < INF else beta
                            window *= 2
                            alpha = -INF if window > 600 else prev_score - window
                        elif score >= beta:
                            best_move = move
                            window *= 2
                            beta = INF if window > 600 else prev_score + window
                        else:
                            best_move = move
                            prev_score = score
                            break
                else:
                    move, score = self._search_root(
                        work_board,
                        depth,
                        tt_move=best_move,
                        alpha=-INF,
                        beta=INF,
                        root_key=root_key,
                        rep_stack=rep_stack,
                    )
                    best_move = move
                    prev_score = score

        except _SearchTimeout:
            return best_move
        finally:
            self._deadline = None

        return best_move

    def _search_root(
        self,
        board: chess.Board,
        depth: int,
        tt_move: chess.Move | None,
        alpha: int,
        beta: int,
        root_key: int,
        rep_stack: list[int],
    ) -> tuple[chess.Move, int]:
        last_move = board.peek() if board.move_stack else None
        last_pt = (
            self._piece_type_at_fast(board, _BB_SQUARES[last_move.to_square])
            if last_move is not None
            else 0
        )
        scored = self._score_moves(
            board,
            list(board.legal_moves),
            ply=0,
            tt_move=tt_move,
            prev_pt=last_pt,
            prev_to=last_move.to_square if last_move is not None else -1,
        )
        best_move = scored[0][1]
        best_score = -INF
        alpha_orig = alpha
        flag = UPPER

        rep_stack.append(root_key)
        try:
            for idx, (_, move, _, atk_pt, vic_pt, _) in enumerate(scored):
                child_key = self._push_with_hash(board, move, root_key, atk_pt, vic_pt)
                if idx == 0:
                    score = -self._negamax(
                        board,
                        depth - 1,
                        -beta,
                        -alpha,
                        ply=1,
                        allow_null=True,
                        prev_pt=atk_pt,
                        prev_to=move.to_square,
                        key=child_key,
                        rep_stack=rep_stack,
                        rep_start=0,
                    )
                else:
                    score = -self._negamax(
                        board,
                        depth - 1,
                        -alpha - 1,
                        -alpha,
                        ply=1,
                        allow_null=True,
                        prev_pt=atk_pt,
                        prev_to=move.to_square,
                        key=child_key,
                        rep_stack=rep_stack,
                        rep_start=0,
                    )
                    if alpha < score < beta:
                        score = -self._negamax(
                            board,
                            depth - 1,
                            -beta,
                            -alpha,
                            ply=1,
                            allow_null=True,
                            prev_pt=atk_pt,
                            prev_to=move.to_square,
                            key=child_key,
                            rep_stack=rep_stack,
                            rep_start=0,
                        )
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
        finally:
            rep_stack.pop()

        if best_score <= alpha_orig:
            flag = UPPER

        self.ctx.tt_put(
            root_key,
            TTEntry(depth, self._to_tt_score(best_score, ply=0), flag, best_move),
        )
        return best_move, int(best_score)

    def _negamax(
        self,
        board: chess.Board,
        depth: int,
        alpha: int,
        beta: int,
        ply: int,
        allow_null: bool,
        prev_pt: int,
        prev_to: int,
        key: int,
        rep_stack: list[int],
        rep_start: int,
    ) -> int:
        """Negamax with Alpha-Beta, TT, IIR, RFP, razoring, NMP, LMP, futility, SEE pruning, PVS, LMR."""
        self._check_time()

        # Fast draw checks (before TT lookup)
        hmc = board.halfmove_clock
        if hmc >= 4:
            n_rep = len(rep_stack)
            limit = max(rep_start, n_rep - hmc)
            for i in range(n_rep - 2, limit - 1, -2):
                if rep_stack[i] == key:
                    return 0

        if hmc >= 100:
            if board.is_check() and not any(board.generate_legal_moves()):
                return -(MATE_SCORE - ply)
            return 0

        if (
            board.occupied.bit_count() <= 4
            and not (board.pawns | board.rooks | board.queens)
            and board.is_insufficient_material()
        ):
            return 0

        if ply >= MAX_PLY:
            return self._eval_stm_int(board, key)

        is_pv = (beta - alpha) > 1
        alpha_orig = alpha

        entry = self.ctx.tt_get(key)
        tt_move = entry.best_move if entry is not None else None

        if entry is not None and entry.depth >= depth and not is_pv:
            tt_score = int(self._from_tt_score(entry.score, ply))
            if entry.flag == EXACT:
                return tt_score
            if entry.flag == LOWER:
                if tt_score > alpha:
                    alpha = tt_score
            elif entry.flag == UPPER:
                if tt_score < beta:
                    beta = tt_score
            if alpha >= beta:
                return tt_score

        in_check = board.is_check()
        extended = False
        if in_check and ply < self.max_depth + MAX_EXT_OFFSET:
            depth += 1
            extended = True

        # Internal Iterative Reduction when no TT move exists at interior depth
        if depth >= 4 and tt_move is None and not in_check and (not is_pv or depth >= 5):
            depth -= 1

        if depth <= 0:
            return self._quiescence(
                board, alpha, beta, ply=ply, qs_depth=QS_MAX_DEPTH, tt_key=key
            )

        turn = board.turn
        enemy = not turn
        occ = board.occupied
        enemy_occ = board.occupied_co[enemy]
        own_occ = board.occupied_co[turn]

        # Static eval + improving heuristic for RFP, razoring, NMP, futility, and LMR
        static_eval = NO_EVAL
        improving = False
        if not in_check:
            static_eval = self._eval_stm_int(board, key)
            self._eval_stack[ply] = static_eval
            if ply >= 2:
                prev2 = self._eval_stack[ply - 2]
                if prev2 != NO_EVAL and static_eval > prev2:
                    improving = True
                elif ply >= 4 and self._eval_stack[ply - 4] != NO_EVAL and static_eval > self._eval_stack[ply - 4]:
                    improving = True
        else:
            self._eval_stack[ply] = NO_EVAL

        non_pawn_own = (board.knights | board.bishops | board.rooks | board.queens) & own_occ
        has_non_pawn = bool(non_pawn_own)

        if not is_pv and not in_check and ply > 0 and abs(beta) < MATE_SCORE - 500:
            # Reverse Futility Pruning (depths 1..6)
            if depth <= 6:
                rfp_margin = (85 if improving else 115) * depth
                if static_eval - rfp_margin >= beta:
                    return static_eval

            # Razoring (depths 1..2)
            if depth <= 2 and abs(alpha) < MATE_SCORE - 500 and static_eval + 280 * depth <= alpha:
                q_score = self._quiescence(
                    board, alpha, beta, ply=ply, qs_depth=QS_MAX_DEPTH, tt_key=key
                )
                if q_score <= alpha:
                    return q_score

            # Adaptive Null-Move Pruning with low-material verification
            if allow_null and depth >= 3 and has_non_pawn and static_eval >= beta:
                reduction = 3 + depth // 6 + min((static_eval - beta) // 200, 2)
                null_key = (
                    key ^ _ZOBRIST_TURN
                    if board.ep_square is None
                    else None
                )
                rep_stack.append(key)
                board.push(_NULL_MOVE)
                if null_key is None:
                    null_key = _POLYGLOT_HASH(board)
                null_score = -self._negamax(
                    board,
                    max(0, depth - 1 - reduction),
                    -beta,
                    -beta + 1,
                    ply + 1,
                    allow_null=False,
                    prev_pt=0,
                    prev_to=-1,
                    key=null_key,
                    rep_stack=rep_stack,
                    rep_start=len(rep_stack),
                )
                board.pop()
                rep_stack.pop()

                if null_score >= beta:
                    if non_pawn_own.bit_count() <= 2 and depth >= 6:
                        # Zugzwang verification search in late endgames
                        verify = self._negamax(
                            board,
                            depth - 1 - reduction,
                            beta - 1,
                            beta,
                            ply,
                            allow_null=False,
                            prev_pt=prev_pt,
                            prev_to=prev_to,
                            key=key,
                            rep_stack=rep_stack,
                            rep_start=rep_start,
                        )
                        if verify >= beta:
                            return beta
                    else:
                        return beta

        killer_slots = self.ctx.killers.get(ply)
        killer0 = killer_slots[0] if killer_slots else None
        killer1 = killer_slots[1] if killer_slots and len(killer_slots) > 1 else None
        countermove = (
            self._countermoves.get((turn, prev_pt, prev_to))
            if prev_pt > 0
            else None
        )
        history = self.ctx.history

        seventh_rank = 6 if turn else 1
        ep_sq = board.ep_square
        own_diag = (board.bishops | board.queens) & own_occ
        own_orth = (board.rooks | board.queens) & own_occ
        enemy_king_bb = board.kings & enemy_occ
        enemy_king_sq = (enemy_king_bb & -enemy_king_bb).bit_length() - 1 if enemy_king_bb else -1

        best_move: chess.Move | None = None
        best_score = -INF
        quiets_tried: list[chess.Move] = []
        caps_tried: list[tuple[int, int, int]] = []
        quiets_searched = 0
        idx_offset = 0
        tt_move_tried = False

        # Try validated TT move first to skip full movegen + sorting on TT cutoffs
        if (
            tt_move is not None
            and not in_check
            and depth >= 2
            and tt_move != _NULL_MOVE
            and board.is_legal(tt_move)
        ):
            tt_move_tried = True
            from_sq = tt_move.from_square
            to_sq = tt_move.to_square
            to_bb = _BB_SQUARES[to_sq]
            atk_pt = self._piece_type_at_fast(board, _BB_SQUARES[from_sq])
            is_ep = ep_sq is not None and to_sq == ep_sq and atk_pt == 1
            if is_ep:
                is_cap = True
                vic_pt = 1
            elif enemy_occ & to_bb:
                is_cap = True
                vic_pt = self._piece_type_at_fast(board, to_bb)
            else:
                is_cap = False
                vic_pt = 0

            is_quiet = not is_cap and not tt_move.promotion
            is_pawn_to_7th = (
                not tt_move.promotion
                and atk_pt == 1
                and (to_sq >> 3) == seventh_rank
            )
            ext = 1 if (is_pawn_to_7th and ply < self.max_depth + MAX_EXT_OFFSET) else 0

            rep_stack.append(key)
            child_key = self._push_with_hash(board, tt_move, key, atk_pt, vic_pt)
            score = -self._negamax(
                board,
                depth - 1 + ext,
                -beta,
                -alpha,
                ply + 1,
                allow_null=True,
                prev_pt=atk_pt,
                prev_to=to_sq,
                key=child_key,
                rep_stack=rep_stack,
                rep_start=rep_start,
            )
            board.pop()
            rep_stack.pop()

            best_score = score
            best_move = tt_move
            if score > alpha:
                alpha = score
            if alpha >= beta:
                if is_quiet:
                    self.ctx.record_killer(ply, tt_move)
                    if prev_pt > 0:
                        self._countermoves[(turn, prev_pt, prev_to)] = tt_move
                    self._update_history(turn, tt_move, quiets_tried, depth)
                elif is_cap:
                    self._update_cap_history(turn, (atk_pt, to_sq, vic_pt), caps_tried, depth)
                if entry is None or depth >= entry.depth:
                    self.ctx.tt_put(
                        key,
                        TTEntry(depth, self._to_tt_score(best_score, ply), LOWER, tt_move),
                    )
                return best_score

            idx_offset = 1
            if is_quiet:
                quiets_tried.append(tt_move)
                quiets_searched = 1
            elif is_cap:
                caps_tried.append((atk_pt, to_sq, vic_pt))

        legal_moves = list(board.legal_moves)
        if not legal_moves:
            return -(MATE_SCORE - ply) if in_check else 0

        if not extended and not tt_move_tried and len(legal_moves) == 1 and ply < self.max_depth + MAX_EXT_OFFSET:
            depth += 1

        scored_moves = self._score_moves(
            board,
            legal_moves,
            ply=ply,
            tt_move=None if tt_move_tried else tt_move,
            prev_pt=prev_pt,
            prev_to=prev_to,
            skip_move=tt_move if tt_move_tried else None,
            enemy_king_sq=enemy_king_sq,
            occ=occ,
            own_diag=own_diag,
            own_orth=own_orth,
        )

        can_prune_moves = (
            not is_pv
            and not in_check
            and ply > 0
            and abs(alpha) < MATE_SCORE - 500
            and static_eval != NO_EVAL
        )
        lmp_limit = (3 + depth * depth) if improving else ((3 + depth * depth) // 2 + 1)
        fut_margin = (110 if improving else 90) * depth + 60

        rep_stack.append(key)
        try:
            for loop_idx, (_, move, is_cap, atk_pt, vic_pt, see_val) in enumerate(scored_moves):
                idx = loop_idx + idx_offset
                is_quiet = not is_cap and not move.promotion
                is_killer_or_cm = (
                    move == killer0
                    or move == killer1
                    or (countermove is not None and move == countermove)
                )
                is_pawn_to_7th = (
                    not move.promotion
                    and atk_pt == 1
                    and (move.to_square >> 3) == seventh_rank
                )

                gives_check = False
                checked_flag = False

                if can_prune_moves and best_move is not None and idx > 0:
                    if is_quiet and not is_killer_or_cm and not is_pawn_to_7th:
                        # Late Move Pruning
                        if depth <= 3 and quiets_searched >= lmp_limit:
                            continue
                        # Forward Futility Pruning
                        if depth <= 2 and static_eval + fut_margin <= alpha:
                            gives_check = self._gives_check_fast(
                                board, move, enemy_king_sq, occ, atk_pt, own_diag, own_orth
                            )
                            checked_flag = True
                            if not gives_check:
                                continue
                        # Quiet SEE pruning (skip moves that blunder material immediately)
                        if depth <= 2 and self._see(board, move, atk_pt, 0, False) < -60 * depth:
                            if not checked_flag:
                                gives_check = self._gives_check_fast(
                                    board, move, enemy_king_sq, occ, atk_pt, own_diag, own_orth
                                )
                                checked_flag = True
                            if not gives_check:
                                continue
                    elif is_cap and not move.promotion and depth <= 3:
                        if see_val is None:
                            is_ep = ep_sq is not None and move.to_square == ep_sq and atk_pt == 1
                            see_val = self._see(board, move, atk_pt, vic_pt, is_ep)
                        if see_val < -90 * depth:
                            gives_check = self._gives_check_fast(
                                board, move, enemy_king_sq, occ, atk_pt, own_diag, own_orth
                            )
                            checked_flag = True
                            if not gives_check:
                                continue

                if not checked_flag:
                    gives_check = self._gives_check_fast(
                        board, move, enemy_king_sq, occ, atk_pt, own_diag, own_orth
                    )

                ext = 1 if (is_pawn_to_7th and ply < self.max_depth + MAX_EXT_OFFSET) else 0
                next_depth = depth - 1 + ext

                child_key = self._push_with_hash(board, move, key, atk_pt, vic_pt)

                # Late Move Reductions (logarithmic table + 2-stage PVS re-search)
                if idx == 0:
                    score = -self._negamax(
                        board,
                        next_depth,
                        -beta,
                        -alpha,
                        ply + 1,
                        allow_null=True,
                        prev_pt=atk_pt,
                        prev_to=move.to_square,
                        key=child_key,
                        rep_stack=rep_stack,
                        rep_start=rep_start,
                    )
                else:
                    reduction = 0
                    if (
                        idx >= 3
                        and depth >= 3
                        and not in_check
                        and not gives_check
                        and not is_pawn_to_7th
                        and not move.promotion
                    ):
                        if is_quiet:
                            reduction = _LMR_TABLE[min(depth, 63)][min(idx, 63)]
                            if is_pv:
                                reduction -= 1
                            if not improving:
                                reduction += 1
                            if is_killer_or_cm:
                                reduction -= 1
                            h_val = history.get((turn, move.from_square, move.to_square), 0)
                            if h_val > 1000:
                                reduction -= 1
                            elif h_val < -1000:
                                reduction += 1
                            reduction = max(0, min(reduction, next_depth - 1))
                        elif is_cap and see_val is not None and see_val < 0 and idx >= 4:
                            reduction = 1

                    if reduction > 0:
                        score = -self._negamax(
                            board,
                            next_depth - reduction,
                            -alpha - 1,
                            -alpha,
                            ply + 1,
                            allow_null=True,
                            prev_pt=atk_pt,
                            prev_to=move.to_square,
                            key=child_key,
                            rep_stack=rep_stack,
                            rep_start=rep_start,
                        )
                        if score > alpha:
                            score = -self._negamax(
                                board,
                                next_depth,
                                -alpha - 1,
                                -alpha,
                                ply + 1,
                                allow_null=True,
                                prev_pt=atk_pt,
                                prev_to=move.to_square,
                                key=child_key,
                                rep_stack=rep_stack,
                                rep_start=rep_start,
                            )
                    else:
                        score = -self._negamax(
                            board,
                            next_depth,
                            -alpha - 1,
                            -alpha,
                            ply + 1,
                            allow_null=True,
                            prev_pt=atk_pt,
                            prev_to=move.to_square,
                            key=child_key,
                            rep_stack=rep_stack,
                            rep_start=rep_start,
                        )

                    if alpha < score < beta:
                        score = -self._negamax(
                            board,
                            next_depth,
                            -beta,
                            -alpha,
                            ply + 1,
                            allow_null=True,
                            prev_pt=atk_pt,
                            prev_to=move.to_square,
                            key=child_key,
                            rep_stack=rep_stack,
                            rep_start=rep_start,
                        )

                board.pop()

                if score > best_score:
                    best_score = score
                    best_move = move
                if best_score > alpha:
                    alpha = best_score
                if alpha >= beta:
                    if is_quiet:
                        self.ctx.record_killer(ply, move)
                        if prev_pt > 0:
                            self._countermoves[(turn, prev_pt, prev_to)] = move
                        self._update_history(turn, move, quiets_tried, depth)
                    elif is_cap:
                        self._update_cap_history(turn, (atk_pt, move.to_square, vic_pt), caps_tried, depth)
                    break

                if is_quiet:
                    quiets_tried.append(move)
                    quiets_searched += 1
                elif is_cap:
                    caps_tried.append((atk_pt, move.to_square, vic_pt))
        finally:
            rep_stack.pop()

        if best_score <= alpha_orig:
            flag = UPPER
        elif best_score >= beta:
            flag = LOWER
        else:
            flag = EXACT

        if entry is None or depth >= entry.depth or flag == EXACT:
            self.ctx.tt_put(
                key,
                TTEntry(depth, self._to_tt_score(best_score, ply), flag, best_move),
            )
        return best_score

    def _quiescence(
        self,
        board: chess.Board,
        alpha: int,
        beta: int,
        ply: int = 0,
        qs_depth: int = QS_MAX_DEPTH,
        tt_key: int | None = None,
    ) -> int:
        """Fail-soft quiescence search on captures, key promotions, and safe first-ply checks."""
        self._check_time()

        if board.halfmove_clock >= 100:
            if board.is_check() and not any(board.generate_legal_moves()):
                return -(MATE_SCORE - ply)
            return 0

        if (
            board.occupied.bit_count() <= 4
            and not (board.pawns | board.rooks | board.queens)
            and board.is_insufficient_material()
        ):
            return 0

        alpha_orig = alpha
        key = tt_key if tt_key is not None else _POLYGLOT_HASH(board)
        entry = self.ctx.tt_get(key)
        tt_move = entry.best_move if entry is not None else None

        if entry is not None and (
            entry.depth >= 1 or (entry.depth == 0 and qs_depth < QS_MAX_DEPTH)
        ):
            tt_score = int(self._from_tt_score(entry.score, ply))
            if entry.flag == EXACT:
                return tt_score
            if entry.flag == LOWER:
                if tt_score > alpha:
                    alpha = tt_score
            elif entry.flag == UPPER:
                if tt_score < beta:
                    beta = tt_score
            if alpha >= beta:
                return tt_score

        in_check = board.is_check()
        if in_check:
            evasions = list(board.legal_moves)
            if not evasions:
                return -(MATE_SCORE - ply)
            if qs_depth <= 0 or ply >= MAX_PLY:
                return self._eval_stm_int(board, key)
            best_score = -INF
            best_move: chess.Move | None = None
            for _, move, _, atk_pt, vic_pt, _ in self._score_moves(
                board, evasions, ply=ply, tt_move=tt_move
            ):
                child_key = self._push_with_hash(board, move, key, atk_pt, vic_pt)
                score = -self._quiescence(board, -beta, -alpha, ply + 1, qs_depth - 1, child_key)
                board.pop()
                if score > best_score:
                    best_score = score
                    best_move = move
                if score >= beta:
                    if qs_depth < QS_MAX_DEPTH and (entry is None or entry.depth <= 0):
                        self.ctx.tt_put(
                            key,
                            TTEntry(0, self._to_tt_score(best_score, ply), LOWER, best_move),
                        )
                    return best_score
                if score > alpha:
                    alpha = score
            if qs_depth < QS_MAX_DEPTH and (entry is None or entry.depth <= 0):
                flag = UPPER if best_score <= alpha_orig else EXACT
                self.ctx.tt_put(
                    key,
                    TTEntry(0, self._to_tt_score(best_score, ply), flag, best_move),
                )
            return best_score

        occ = board.occupied
        if occ.bit_count() <= 8 and not any(board.generate_legal_moves()):
            return 0

        stand_pat = self._eval_stm_int(board, key)
        if qs_depth <= 0 or ply >= MAX_PLY:
            return stand_pat
        if stand_pat >= beta:
            return stand_pat

        best_score = stand_pat
        best_move = None
        if stand_pat > alpha:
            alpha = stand_pat

        turn = board.turn
        enemy = not turn
        own_occ = board.occupied_co[turn]
        enemy_occ = board.occupied_co[enemy]
        ep_sq = board.ep_square

        promo_rank = _BB_RANK_7 if turn else _BB_RANK_2
        has_promo_pawn = bool(board.pawns & own_occ & promo_rank)

        # Global delta pruning
        if not has_promo_pawn and stand_pat + 1050 < alpha:
            return stand_pat

        allow_move_delta = not has_promo_pawn and self._game_phase_int(board) >= 5
        own_diag = (board.bishops | board.queens) & own_occ
        own_orth = (board.rooks | board.queens) & own_occ
        enemy_king_bb = board.kings & enemy_occ
        enemy_king_sq = (enemy_king_bb & -enemy_king_bb).bit_length() - 1 if enemy_king_bb else -1

        # Build tactical move list using bitboards (zero push/pop check detection)
        candidates: list[tuple[int, chess.Move, bool, int, int, int]] = []
        if qs_depth == QS_MAX_DEPTH:
            move_iter = board.legal_moves
            for move in move_iter:
                to_sq = move.to_square
                to_bb = _BB_SQUARES[to_sq]
                atk_pt = self._piece_type_at_fast(board, _BB_SQUARES[move.from_square])
                is_ep = ep_sq is not None and to_sq == ep_sq and atk_pt == 1
                is_cap = is_ep or bool(enemy_occ & to_bb)
                promo = move.promotion
                if is_cap:
                    vic_pt = 1 if is_ep else self._piece_type_at_fast(board, to_bb)
                    see_val = self._see(board, move, atk_pt, vic_pt, is_ep)
                    # Skip losing non-checking captures
                    if see_val < 0 and not promo:
                        if not self._gives_check_fast(
                            board, move, enemy_king_sq, occ, atk_pt, own_diag, own_orth
                        ):
                            continue
                    if (
                        allow_move_delta
                        and not promo
                        and stand_pat + _SEE_VAL[vic_pt] + 220 < alpha
                        and not self._gives_check_fast(
                            board, move, enemy_king_sq, occ, atk_pt, own_diag, own_orth
                        )
                    ):
                        continue
                    s = 1_000_000 if move == tt_move else (500_000 + see_val * 10 + _SEE_VAL[vic_pt] * 10 - _SEE_VAL[atk_pt])
                    if promo:
                        s += 200_000 + _SEE_VAL[promo]
                    candidates.append((s, move, True, atk_pt, vic_pt, see_val))
                elif promo:
                    if promo in (5, 2):  # Queen and knight promotions
                        s = 1_000_000 if move == tt_move else (400_000 + _SEE_VAL[promo])
                        candidates.append((s, move, False, atk_pt, 0, 0))
                elif self._gives_check_fast(
                    board, move, enemy_king_sq, occ, atk_pt, own_diag, own_orth
                ):
                    # Include safe quiet checks on ply 0 to spot forks and mating nets
                    see_val = self._see(board, move, atk_pt, 0, False)
                    if see_val >= 0:
                        s = 1_000_000 if move == tt_move else (100_000 + see_val)
                        candidates.append((s, move, False, atk_pt, 0, see_val))
        else:
            if has_promo_pawn:
                raw_moves = [
                    m for m in board.legal_moves
                    if (enemy_occ & _BB_SQUARES[m.to_square])
                    or (ep_sq is not None and m.to_square == ep_sq and self._piece_type_at_fast(board, _BB_SQUARES[m.from_square]) == 1)
                    or m.promotion in (5, 2)
                ]
            else:
                raw_moves = list(board.generate_legal_captures())

            for move in raw_moves:
                to_sq = move.to_square
                to_bb = _BB_SQUARES[to_sq]
                atk_pt = self._piece_type_at_fast(board, _BB_SQUARES[move.from_square])
                is_ep = ep_sq is not None and to_sq == ep_sq and atk_pt == 1
                is_cap = is_ep or bool(enemy_occ & to_bb)
                promo = move.promotion
                if is_cap:
                    vic_pt = 1 if is_ep else self._piece_type_at_fast(board, to_bb)
                    if allow_move_delta and not promo and stand_pat + _SEE_VAL[vic_pt] + 220 < alpha:
                        continue
                    if not promo and _SEE_VAL[atk_pt] > _SEE_VAL[vic_pt]:
                        see_val = self._see(board, move, atk_pt, vic_pt, is_ep)
                        if see_val < 0:
                            continue
                    else:
                        see_val = _SEE_VAL[vic_pt] - _SEE_VAL[atk_pt]
                    s = 1_000_000 if move == tt_move else (500_000 + see_val * 10 + _SEE_VAL[vic_pt] * 10 - _SEE_VAL[atk_pt])
                    if promo:
                        s += 200_000 + _SEE_VAL[promo]
                    candidates.append((s, move, True, atk_pt, vic_pt, see_val))
                elif promo:
                    s = 1_000_000 if move == tt_move else (400_000 + _SEE_VAL[promo])
                    candidates.append((s, move, False, atk_pt, 0, 0))

        candidates.sort(key=lambda item: item[0], reverse=True)

        for _, move, _, atk_pt, vic_pt, _ in candidates:
            child_key = self._push_with_hash(board, move, key, atk_pt, vic_pt)
            score = -self._quiescence(board, -beta, -alpha, ply + 1, qs_depth - 1, child_key)
            board.pop()
            if score > best_score:
                best_score = score
                best_move = move
            if score >= beta:
                if qs_depth < QS_MAX_DEPTH and (entry is None or entry.depth <= 0):
                    self.ctx.tt_put(
                        key,
                        TTEntry(0, self._to_tt_score(best_score, ply), LOWER, best_move),
                    )
                return best_score
            if score > alpha:
                alpha = score

        if qs_depth < QS_MAX_DEPTH and (entry is None or entry.depth <= 0):
            flag = UPPER if best_score <= alpha_orig else EXACT
            self.ctx.tt_put(
                key,
                TTEntry(0, self._to_tt_score(best_score, ply), flag, best_move),
            )
        return best_score

    def _score_moves(
        self,
        board: chess.Board,
        moves: list[chess.Move],
        ply: int = 0,
        tt_move: chess.Move | None = None,
        prev_pt: int = 0,
        prev_to: int = -1,
        skip_move: chess.Move | None = None,
        enemy_king_sq: int = -1,
        occ: int = 0,
        own_diag: int = 0,
        own_orth: int = 0,
    ) -> list[tuple[int, chess.Move, bool, int, int, int | None]]:
        """Score and sort moves with bitboard lookups, SEE tiers, killers, countermove, and history."""
        killer_slots = self.ctx.killers.get(ply)
        killer0 = killer_slots[0] if killer_slots else None
        killer1 = killer_slots[1] if killer_slots and len(killer_slots) > 1 else None
        turn = board.turn
        turn_i = 1 if turn else 0
        enemy_occ = board.occupied_co[not turn]
        ep_sq = board.ep_square
        if occ == 0:
            occ = board.occupied
        countermove = self._countermoves.get((turn, prev_pt, prev_to)) if prev_pt > 0 else None
        history = self.ctx.history
        cap_hist = self._cap_history
        mg_delta = _MG_PST_DELTA[turn_i]

        check_bonus_enabled = enemy_king_sq >= 0
        pawns = board.pawns
        knights = board.knights
        bishops = board.bishops
        rooks = board.rooks
        queens = board.queens

        scored: list[tuple[int, chess.Move, bool, int, int, int | None]] = []
        for move in moves:
            if skip_move is not None and move == skip_move:
                continue

            from_sq = move.from_square
            to_sq = move.to_square
            from_bb = _BB_SQUARES[from_sq]
            to_bb = _BB_SQUARES[to_sq]

            if pawns & from_bb:
                atk_pt = 1
            elif knights & from_bb:
                atk_pt = 2
            elif bishops & from_bb:
                atk_pt = 3
            elif rooks & from_bb:
                atk_pt = 4
            elif queens & from_bb:
                atk_pt = 5
            else:
                atk_pt = 6

            is_ep = ep_sq is not None and to_sq == ep_sq and atk_pt == 1
            if is_ep:
                is_cap = True
                vic_pt = 1
            elif enemy_occ & to_bb:
                is_cap = True
                if pawns & to_bb:
                    vic_pt = 1
                elif knights & to_bb:
                    vic_pt = 2
                elif bishops & to_bb:
                    vic_pt = 3
                elif rooks & to_bb:
                    vic_pt = 4
                elif queens & to_bb:
                    vic_pt = 5
                else:
                    vic_pt = 6
            else:
                is_cap = False
                vic_pt = 0

            if tt_move is not None and move == tt_move:
                scored.append((2_000_000, move, is_cap, atk_pt, vic_pt, None))
                continue

            see_val: int | None = None
            promo = move.promotion
            if is_cap:
                mvv_lva = _SEE_VAL[vic_pt] * 10 - _SEE_VAL[atk_pt]
                ch = cap_hist.get((turn, atk_pt, to_sq, vic_pt), 0) // 8
                if not promo and _SEE_VAL[atk_pt] > _SEE_VAL[vic_pt]:
                    see_val = self._see(board, move, atk_pt, vic_pt, is_ep)
                    if see_val >= 0:
                        score = 1_000_000 + see_val * 10 + mvv_lva + ch
                    else:
                        score = -100_000 + see_val * 10 + mvv_lva + ch
                else:
                    score = 1_000_000 + mvv_lva + ch
                if promo:
                    score += 800_000 + _SEE_VAL[promo] if promo in (5, 2) else -200_000
            elif promo:
                score = (900_000 + _SEE_VAL[promo]) if promo in (5, 2) else -200_000
            else:
                if move == killer0:
                    score = 500_000
                elif move == killer1:
                    score = 450_000
                elif countermove is not None and move == countermove:
                    score = 400_000
                else:
                    score = history.get((turn, from_sq, to_sq), 0)
                    pst_tb = mg_delta[atk_pt]
                    score += (pst_tb[to_sq] - pst_tb[from_sq]) // 2
                    if check_bonus_enabled and self._gives_check_fast(
                        board, move, enemy_king_sq, occ, atk_pt, own_diag, own_orth
                    ):
                        score += 2500

            scored.append((score, move, is_cap, atk_pt, vic_pt, see_val))

        scored.sort(key=lambda item: item[0], reverse=True)
        return scored

    def _order_moves(
        self,
        board: chess.Board,
        moves: list[chess.Move],
        ply: int = 0,
        tt_move: chess.Move | None = None,
        prev_move: chess.Move | None = None,
    ) -> list[chess.Move]:
        """Backward-compatible wrapper returning ordered moves."""
        prev_pt = 0
        prev_to = -1
        if prev_move is not None:
            prev_to = prev_move.to_square
            prev_pt = self._piece_type_at_fast(board, _BB_SQUARES[prev_to])
        scored = self._score_moves(
            board, moves, ply=ply, tt_move=tt_move, prev_pt=prev_pt, prev_to=prev_to
        )
        return [item[1] for item in scored]

    @staticmethod
    def _game_phase_int(board: chess.Board) -> int:
        phase = (
            (board.knights | board.bishops).bit_count()
            + 2 * board.rooks.bit_count()
            + 4 * board.queens.bit_count()
        )
        return 24 if phase > 24 else phase

    def _eval_stm_int(self, board: chess.Board, key: int) -> int:
        """Fast turn-symmetric integer eval with side-to-move tempo and caching."""
        turn = board.turn
        cache_key = (key ^ _ZOBRIST_TURN) if turn else key
        white_eval = self._eval_cache.get(cache_key)
        if white_eval is None:
            white_eval = self._evaluate_white_int(board)
            if len(self._eval_cache) >= EVAL_CACHE_LIMIT:
                self._eval_cache.clear()
            self._eval_cache[cache_key] = white_eval
        return (white_eval + 10) if turn else (-white_eval + 10)

    def evaluate_side_to_move(self, board: chess.Board, tt_key: int | None = None) -> float:
        """Evaluate cleanly and symmetrically from board.turn's perspective."""
        key = tt_key if tt_key is not None else _POLYGLOT_HASH(board)
        return float(self._eval_stm_int(board, key))

    def evaluate_board(self, board: chess.Board) -> float:
        """Evaluate from self.color's perspective (for compatibility)."""
        if board.is_insufficient_material():
            return 0.0
        if board.is_checkmate():
            return float(-MATE_SCORE if board.turn == self.color else MATE_SCORE)
        if board.is_stalemate():
            return 0.0
        white_eval = self._evaluate_white_int(board)
        return float(white_eval if self.color == chess.WHITE else -white_eval)

    def _eval_pawn_structure(
        self,
        wp: int,
        bp: int,
        wp_atks: int,
        bp_atks: int,
    ) -> tuple[int, int, int, int]:
        """Cached pawn-structure eval returning (mg_diff, eg_diff, w_passers, b_passers)."""
        p_key = (wp, bp)
        cached = self._pawn_cache.get(p_key)
        if cached is not None:
            return cached

        mg = 0
        eg = 0
        w_passers = 0
        b_passers = 0

        bb = wp
        while bb:
            lsb = bb & -bb
            sq = lsb.bit_length() - 1
            bb ^= lsb
            f = sq & 7
            r = sq >> 3
            adj_f = ADJACENT_FILE_MASKS[f]
            file_m = FILE_MASKS[f]

            # Isolated pawn (extra penalty on semi-open file)
            if not (wp & adj_f):
                mg -= 12
                eg -= 16
                if not (bp & file_m):
                    mg -= 8
            # Doubled pawn
            elif (wp & file_m).bit_count() > 1:
                mg -= 5
                eg -= 7
            # Backward pawn (no support on adjacent files behind/beside, stop square attacked)
            if not (wp & WHITE_BACKWARD_SUPPORT_MASKS[sq]) and (bp_atks & _BB_SQUARES[sq + 8]):
                mg -= 10
                eg -= 12

            # Defended / phalanx connected pawn
            if wp_atks & lsb:
                mg += 6
                eg += 5
                if 3 <= r <= 5:
                    mg += 6
            elif wp & adj_f & RANK_MASKS[r]:
                mg += 5
                eg += 4

            # Passed pawn
            if not (bp & WHITE_PASSER_MASKS[sq]):
                w_passers |= lsb
                mg += _PASSED_MG[r]
                eg += _PASSED_EG[r]
                if wp_atks & lsb:
                    mg += 12
                    eg += 22
                elif wp & adj_f & (RANK_MASKS[r] | RANK_MASKS[r - 1] | (RANK_MASKS[r + 1] if r < 7 else 0)):
                    mg += 10
                    eg += 18

        bb = bp
        while bb:
            lsb = bb & -bb
            sq = lsb.bit_length() - 1
            bb ^= lsb
            f = sq & 7
            r = sq >> 3
            adv_r = 7 - r
            adj_f = ADJACENT_FILE_MASKS[f]
            file_m = FILE_MASKS[f]

            if not (bp & adj_f):
                mg += 12
                eg += 16
                if not (wp & file_m):
                    mg += 8
            elif (bp & file_m).bit_count() > 1:
                mg += 5
                eg += 7
            if not (bp & BLACK_BACKWARD_SUPPORT_MASKS[sq]) and (wp_atks & _BB_SQUARES[sq - 8]):
                mg += 10
                eg += 12

            if bp_atks & lsb:
                mg -= 6
                eg -= 5
                if 3 <= adv_r <= 5:
                    mg -= 6
            elif bp & adj_f & RANK_MASKS[r]:
                mg -= 5
                eg -= 4

            if not (wp & BLACK_PASSER_MASKS[sq]):
                b_passers |= lsb
                mg -= _PASSED_MG[adv_r]
                eg -= _PASSED_EG[adv_r]
                if bp_atks & lsb:
                    mg -= 12
                    eg -= 22
                elif bp & adj_f & (RANK_MASKS[r] | RANK_MASKS[r + 1] | (RANK_MASKS[r - 1] if r > 0 else 0)):
                    mg -= 10
                    eg -= 18

        result = (mg, eg, w_passers, b_passers)
        if len(self._pawn_cache) >= PAWN_CACHE_LIMIT:
            self._pawn_cache.clear()
        self._pawn_cache[p_key] = result
        return result

    def _evaluate_white_int(self, board: chess.Board) -> int:
        """Single-pass tapered integer evaluation from White's perspective."""
        occ = board.occupied
        w_occ = board.occupied_co[1]
        b_occ = board.occupied_co[0]

        pawns = board.pawns
        knights = board.knights
        bishops = board.bishops
        rooks = board.rooks
        queens = board.queens
        kings = board.kings

        wp = pawns & w_occ
        bp = pawns & b_occ
        wn = knights & w_occ
        bn = knights & b_occ
        wb = bishops & w_occ
        bb_b = bishops & b_occ
        wr = rooks & w_occ
        br = rooks & b_occ
        wq = queens & w_occ
        bq = queens & b_occ
        wk_bb = kings & w_occ
        bk_bb = kings & b_occ

        w_king_sq = (wk_bb & -wk_bb).bit_length() - 1 if wk_bb else -1
        b_king_sq = (bk_bb & -bk_bb).bit_length() - 1 if bk_bb else -1
        w_king_zone = _KING_ZONE_MASKS[w_king_sq] if w_king_sq >= 0 else 0
        b_king_zone = _KING_ZONE_MASKS[b_king_sq] if b_king_sq >= 0 else 0

        mg = 0
        eg = 0
        phase = 0

        # Pawn attacks (used for pawn structure, safe mobility, and tactical piece threats)
        wp_atks = (((wp & ~_BB_FILE_A) << 7) | ((wp & ~_BB_FILE_H) << 9)) & _BB_ALL
        bp_atks = (((bp & ~_BB_FILE_H) >> 7) | ((bp & ~_BB_FILE_A) >> 9)) & _BB_ALL
        all_pawns = pawns

        # Cached pawn structure
        p_mg, p_eg, w_passers, b_passers = self._eval_pawn_structure(wp, bp, wp_atks, bp_atks)
        mg += p_mg
        eg += p_eg
        all_passers = w_passers | b_passers

        # White pawn PST
        w_mg_p = _MG_PST[1][1]
        w_eg_p = _EG_PST[1][1]
        bb = wp
        while bb:
            lsb = bb & -bb
            sq = lsb.bit_length() - 1
            bb ^= lsb
            mg += w_mg_p[sq]
            eg += w_eg_p[sq]

        # Black pawn PST
        b_mg_p = _MG_PST[0][1]
        b_eg_p = _EG_PST[0][1]
        bb = bp
        while bb:
            lsb = bb & -bb
            sq = lsb.bit_length() - 1
            bb ^= lsb
            mg -= b_mg_p[sq]
            eg -= b_eg_p[sq]

        # Pawn threats against enemy pieces
        w_threats_n = wn & bp_atks
        w_threats_b = wb & bp_atks
        w_threats_r = wr & bp_atks
        w_threats_q = wq & bp_atks
        if w_threats_n or w_threats_b or w_threats_r or w_threats_q:
            minor_t = w_threats_n.bit_count() + w_threats_b.bit_count()
            rook_t = w_threats_r.bit_count()
            queen_t = w_threats_q.bit_count()
            mg -= minor_t * 18 + rook_t * 32 + queen_t * 48
            eg -= minor_t * 10 + rook_t * 18 + queen_t * 28

        b_threats_n = bn & wp_atks
        b_threats_b = bb_b & wp_atks
        b_threats_r = br & wp_atks
        b_threats_q = bq & wp_atks
        if b_threats_n or b_threats_b or b_threats_r or b_threats_q:
            minor_t = b_threats_n.bit_count() + b_threats_b.bit_count()
            rook_t = b_threats_r.bit_count()
            queen_t = b_threats_q.bit_count()
            mg += minor_t * 18 + rook_t * 32 + queen_t * 48
            eg += minor_t * 10 + rook_t * 18 + queen_t * 28

        w_safe = ~w_occ & ~bp_atks
        b_safe = ~b_occ & ~wp_atks

        w_atk_units = 0
        w_atk_count = 0
        b_atk_units = 0
        b_atk_count = 0
        w_undev = 0
        b_undev = 0

        # White knights
        w_mg_n, w_eg_n = _MG_PST[1][2], _EG_PST[1][2]
        bb = wn
        while bb:
            lsb = bb & -bb
            sq = lsb.bit_length() - 1
            bb ^= lsb
            phase += 1
            mg += w_mg_n[sq]
            eg += w_eg_n[sq]
            r = sq >> 3
            if r == 0:
                w_undev += 1
            elif 3 <= r <= 5 and not (bp & WHITE_OUTPOST_MASKS[sq]):
                bonus_mg = 24 if (_BB_PAWN_ATTACKS[0][sq] & wp) else 10
                bonus_eg = 14 if (_BB_PAWN_ATTACKS[0][sq] & wp) else 6
                if _CENTER_FILES_MASK & lsb:
                    bonus_mg += 8
                    bonus_eg += 4
                mg += bonus_mg
                eg += bonus_eg
            atks = _BB_KNIGHT_ATTACKS[sq]
            mob = (atks & w_safe).bit_count()
            mob_v = _MOB_KNIGHT[mob]
            mg += mob_v
            eg += mob_v
            if atks & b_king_zone:
                w_atk_units += 2
                w_atk_count += 1

        # Black knights
        b_mg_n, b_eg_n = _MG_PST[0][2], _EG_PST[0][2]
        bb = bn
        while bb:
            lsb = bb & -bb
            sq = lsb.bit_length() - 1
            bb ^= lsb
            phase += 1
            mg -= b_mg_n[sq]
            eg -= b_eg_n[sq]
            r = sq >> 3
            if r == 7:
                b_undev += 1
            elif 2 <= r <= 4 and not (wp & BLACK_OUTPOST_MASKS[sq]):
                bonus_mg = 24 if (_BB_PAWN_ATTACKS[1][sq] & bp) else 10
                bonus_eg = 14 if (_BB_PAWN_ATTACKS[1][sq] & bp) else 6
                if _CENTER_FILES_MASK & lsb:
                    bonus_mg += 8
                    bonus_eg += 4
                mg -= bonus_mg
                eg -= bonus_eg
            atks = _BB_KNIGHT_ATTACKS[sq]
            mob = (atks & b_safe).bit_count()
            mob_v = _MOB_KNIGHT[mob]
            mg -= mob_v
            eg -= mob_v
            if atks & w_king_zone:
                b_atk_units += 2
                b_atk_count += 1

        # White bishops
        w_mg_b, w_eg_b = _MG_PST[1][3], _EG_PST[1][3]
        wb_cnt = wb.bit_count()
        bb = wb
        while bb:
            lsb = bb & -bb
            sq = lsb.bit_length() - 1
            bb ^= lsb
            phase += 1
            mg += w_mg_b[sq]
            eg += w_eg_b[sq]
            if (sq >> 3) == 0:
                w_undev += 1
            color_sq_mask = _BB_LIGHT_SQUARES if (lsb & _BB_LIGHT_SQUARES) else _BB_DARK_SQUARES
            same_pawns = (wp & color_sq_mask).bit_count()
            if same_pawns > 3:
                pen = (same_pawns - 3) * 3
                mg -= pen
                eg -= pen
            atks = _BB_DIAG_ATTACKS[sq][occ & _BB_DIAG_MASKS[sq]]
            mob = (atks & w_safe).bit_count()
            mob_v = _MOB_BISHOP[mob]
            mg += mob_v
            eg += mob_v
            if atks & b_king_zone:
                w_atk_units += 2
                w_atk_count += 1

        # Black bishops
        b_mg_b, b_eg_b = _MG_PST[0][3], _EG_PST[0][3]
        bb_cnt = bb_b.bit_count()
        bb = bb_b
        while bb:
            lsb = bb & -bb
            sq = lsb.bit_length() - 1
            bb ^= lsb
            phase += 1
            mg -= b_mg_b[sq]
            eg -= b_eg_b[sq]
            if (sq >> 3) == 7:
                b_undev += 1
            color_sq_mask = _BB_LIGHT_SQUARES if (lsb & _BB_LIGHT_SQUARES) else _BB_DARK_SQUARES
            same_pawns = (bp & color_sq_mask).bit_count()
            if same_pawns > 3:
                pen = (same_pawns - 3) * 3
                mg += pen
                eg += pen
            atks = _BB_DIAG_ATTACKS[sq][occ & _BB_DIAG_MASKS[sq]]
            mob = (atks & b_safe).bit_count()
            mob_v = _MOB_BISHOP[mob]
            mg -= mob_v
            eg -= mob_v
            if atks & w_king_zone:
                b_atk_units += 2
                b_atk_count += 1

        # Bishop pair (stronger with fewer pawns)
        open_bonus = 16 - all_pawns.bit_count()
        if wb_cnt >= 2:
            mg += 28
            eg += 48 + (open_bonus if open_bonus > 0 else 0)
        if bb_cnt >= 2:
            mg -= 28
            eg -= 48 + (open_bonus if open_bonus > 0 else 0)

        # White rooks
        w_mg_r, w_eg_r = _MG_PST[1][4], _EG_PST[1][4]
        b_kr = b_king_sq >> 3 if b_king_sq >= 0 else -1
        b_kf = b_king_sq & 7 if b_king_sq >= 0 else -1
        wr_sqs: list[int] = []
        bb = wr
        while bb:
            lsb = bb & -bb
            sq = lsb.bit_length() - 1
            bb ^= lsb
            phase += 2
            mg += w_mg_r[sq]
            eg += w_eg_r[sq]
            wr_sqs.append(sq)
            f = sq & 7
            r = sq >> 3
            fm = FILE_MASKS[f]
            if not (all_pawns & fm):
                mg += 22
                eg += 12
                if b_kf >= 0 and abs(f - b_kf) <= 1:
                    mg += 10
            elif not (wp & fm):
                mg += 11
                eg += 6
            if r == 6:
                mg += 20
                eg += 30
                if b_kr == 7 or (bp & _BB_RANK_7):
                    eg += 10
            if all_passers & fm:
                p_on_file = all_passers & fm
                if r < (p_on_file & -p_on_file).bit_length() - 1 >> 3:
                    mg += 10
                    eg += 20
            atks = (
                _BB_RANK_ATTACKS[sq][occ & _BB_RANK_MASKS[sq]]
                | _BB_FILE_ATTACKS[sq][occ & _BB_FILE_MASKS[sq]]
            )
            mob = (atks & w_safe).bit_count()
            mob_v = _MOB_ROOK[mob]
            mg += mob_v
            eg += (mob_v * 6) // 5
            if atks & b_king_zone:
                w_atk_units += 3
                w_atk_count += 1

        if len(wr_sqs) == 2:
            s0, s1 = wr_sqs[0], wr_sqs[1]
            if (s0 >> 3) == (s1 >> 3) and (_BB_RANK_ATTACKS[s0][occ & _BB_RANK_MASKS[s0]] & _BB_SQUARES[s1]):
                mg += 10
                eg += 10
            elif (s0 & 7) == (s1 & 7) and (_BB_FILE_ATTACKS[s0][occ & _BB_FILE_MASKS[s0]] & _BB_SQUARES[s1]):
                mg += 16
                eg += 12

        # Black rooks
        b_mg_r, b_eg_r = _MG_PST[0][4], _EG_PST[0][4]
        w_kr = w_king_sq >> 3 if w_king_sq >= 0 else -1
        w_kf = w_king_sq & 7 if w_king_sq >= 0 else -1
        br_sqs: list[int] = []
        bb = br
        while bb:
            lsb = bb & -bb
            sq = lsb.bit_length() - 1
            bb ^= lsb
            phase += 2
            mg -= b_mg_r[sq]
            eg -= b_eg_r[sq]
            br_sqs.append(sq)
            f = sq & 7
            r = sq >> 3
            fm = FILE_MASKS[f]
            if not (all_pawns & fm):
                mg -= 22
                eg -= 12
                if w_kf >= 0 and abs(f - w_kf) <= 1:
                    mg -= 10
            elif not (bp & fm):
                mg -= 11
                eg -= 6
            if r == 1:
                mg -= 20
                eg -= 30
                if w_kr == 0 or (wp & _BB_RANK_2):
                    eg -= 10
            if all_passers & fm:
                p_on_file = all_passers & fm
                if r > ((p_on_file.bit_length() - 1) >> 3):
                    mg -= 10
                    eg -= 20
            atks = (
                _BB_RANK_ATTACKS[sq][occ & _BB_RANK_MASKS[sq]]
                | _BB_FILE_ATTACKS[sq][occ & _BB_FILE_MASKS[sq]]
            )
            mob = (atks & b_safe).bit_count()
            mob_v = _MOB_ROOK[mob]
            mg -= mob_v
            eg -= (mob_v * 6) // 5
            if atks & w_king_zone:
                b_atk_units += 3
                b_atk_count += 1

        if len(br_sqs) == 2:
            s0, s1 = br_sqs[0], br_sqs[1]
            if (s0 >> 3) == (s1 >> 3) and (_BB_RANK_ATTACKS[s0][occ & _BB_RANK_MASKS[s0]] & _BB_SQUARES[s1]):
                mg -= 10
                eg -= 10
            elif (s0 & 7) == (s1 & 7) and (_BB_FILE_ATTACKS[s0][occ & _BB_FILE_MASKS[s0]] & _BB_SQUARES[s1]):
                mg -= 16
                eg -= 12

        # White queens
        w_mg_q, w_eg_q = _MG_PST[1][5], _EG_PST[1][5]
        bb = wq
        while bb:
            lsb = bb & -bb
            sq = lsb.bit_length() - 1
            bb ^= lsb
            phase += 4
            mg += w_mg_q[sq]
            eg += w_eg_q[sq]
            if (sq >> 3) != 0 and w_undev > 0:
                mg -= 10 * w_undev
            atks = (
                _BB_DIAG_ATTACKS[sq][occ & _BB_DIAG_MASKS[sq]]
                | _BB_RANK_ATTACKS[sq][occ & _BB_RANK_MASKS[sq]]
                | _BB_FILE_ATTACKS[sq][occ & _BB_FILE_MASKS[sq]]
            )
            mob = (atks & w_safe).bit_count()
            mob_v = _MOB_QUEEN[mob]
            mg += mob_v
            eg += mob_v
            if atks & b_king_zone:
                w_atk_units += 5
                w_atk_count += 1

        # Black queens
        b_mg_q, b_eg_q = _MG_PST[0][5], _EG_PST[0][5]
        bb = bq
        while bb:
            lsb = bb & -bb
            sq = lsb.bit_length() - 1
            bb ^= lsb
            phase += 4
            mg -= b_mg_q[sq]
            eg -= b_eg_q[sq]
            if (sq >> 3) != 7 and b_undev > 0:
                mg += 10 * b_undev
            atks = (
                _BB_DIAG_ATTACKS[sq][occ & _BB_DIAG_MASKS[sq]]
                | _BB_RANK_ATTACKS[sq][occ & _BB_RANK_MASKS[sq]]
                | _BB_FILE_ATTACKS[sq][occ & _BB_FILE_MASKS[sq]]
            )
            mob = (atks & b_safe).bit_count()
            mob_v = _MOB_QUEEN[mob]
            mg -= mob_v
            eg -= mob_v
            if atks & w_king_zone:
                b_atk_units += 5
                b_atk_count += 1

        # King PSTs
        if w_king_sq >= 0:
            mg += _MG_PST[1][6][w_king_sq]
            eg += _EG_PST[1][6][w_king_sq]
        if b_king_sq >= 0:
            mg -= _MG_PST[0][6][b_king_sq]
            eg -= _EG_PST[0][6][b_king_sq]

        if phase > 24:
            phase = 24

        # Middlegame development / castling & king-safety evaluations
        if phase >= 6:
            # Penalize blocking home e2/d2 (e7/d7) pawns with own non-pawns
            if (w_occ & ~wp) & _BB_SQUARES[chess.E2]:
                mg -= 20
            if (w_occ & ~wp) & _BB_SQUARES[chess.D2]:
                mg -= 20
            if (b_occ & ~bp) & _BB_SQUARES[chess.E7]:
                mg += 20
            if (b_occ & ~bp) & _BB_SQUARES[chess.D7]:
                mg += 20

            # White king safety, castling status, pawn shield & enemy storm
            if w_king_sq >= 0:
                if w_kr == 0 and w_kf in (6, 2, 1):
                    mg += 18
                elif board.has_castling_rights(chess.WHITE):
                    mg += 8
                else:
                    mg -= 26
                    if w_kf in (3, 4) and bq:
                        mg -= 18

                is_w_wing = w_kr <= 1 and w_kf in (0, 1, 2, 5, 6, 7)
                shield = 0
                for f in _SHIELD_FILES[w_kf]:
                    fm = FILE_MASKS[f]
                    if not (all_pawns & fm):
                        shield -= 22
                    elif not (wp & fm):
                        shield -= 12
                    if is_w_wing:
                        if wp & _BB_SQUARES[f + 8]:
                            shield += 12
                        elif wp & _BB_SQUARES[f + 16]:
                            shield += 6
                        if bq:
                            if bp & _BB_SQUARES[f + 16]:
                                shield -= 18
                            elif bp & _BB_SQUARES[f + 24]:
                                shield -= 8
                mg += shield

            # Black king safety, castling status, pawn shield & enemy storm
            if b_king_sq >= 0:
                if b_kr == 7 and b_kf in (6, 2, 1):
                    mg -= 18
                elif board.has_castling_rights(chess.BLACK):
                    mg -= 8
                else:
                    mg += 26
                    if b_kf in (3, 4) and wq:
                        mg += 18

                is_b_wing = b_kr >= 6 and b_kf in (0, 1, 2, 5, 6, 7)
                shield = 0
                for f in _SHIELD_FILES[b_kf]:
                    fm = FILE_MASKS[f]
                    if not (all_pawns & fm):
                        shield -= 22
                    elif not (bp & fm):
                        shield -= 12
                    if is_b_wing:
                        if bp & _BB_SQUARES[f + 48]:
                            shield += 12
                        elif bp & _BB_SQUARES[f + 40]:
                            shield += 6
                        if wq:
                            if wp & _BB_SQUARES[f + 40]:
                                shield -= 18
                            elif wp & _BB_SQUARES[f + 32]:
                                shield -= 8
                mg -= shield

            # Multi-piece king-zone attack danger (capped to avoid blind sacrifices)
            if w_atk_count >= 2:
                mg += _KING_ATTACK_TABLE[w_atk_units if w_atk_units < 16 else 15]
            elif w_atk_count == 1 and w_atk_units >= 5:
                mg += 6
            if b_atk_count >= 2:
                mg -= _KING_ATTACK_TABLE[b_atk_units if b_atk_units < 16 else 15]
            elif b_atk_count == 1 and b_atk_units >= 5:
                mg -= 6

        # Endgame king distance to passed pawns
        if w_king_sq >= 0 and b_king_sq >= 0:
            bb = w_passers
            while bb:
                lsb = bb & -bb
                sq = lsb.bit_length() - 1
                bb ^= lsb
                r = sq >> 3
                if r >= 3:
                    pf = sq & 7
                    own_d = abs(pf - w_kf) + abs(r - w_kr)
                    opp_d = abs(pf - b_kf) + abs(r - b_kr)
                    eg += (opp_d - own_d) * (r - 2) * 3

            bb = b_passers
            while bb:
                lsb = bb & -bb
                sq = lsb.bit_length() - 1
                bb ^= lsb
                r = sq >> 3
                adv_r = 7 - r
                if adv_r >= 3:
                    pf = sq & 7
                    own_d = abs(pf - b_kf) + abs(r - b_kr)
                    opp_d = abs(pf - w_kf) + abs(r - w_kr)
                    eg -= (opp_d - own_d) * (adv_r - 2) * 3

        score = _trunc_div(mg * phase + eg * (24 - phase), 24)

        # Opposite-colored bishop drawish damping (pure bishop + pawn endgames)
        if (
            phase == 2
            and wb_cnt == 1
            and bb_cnt == 1
            and ((bool(wb & _BB_LIGHT_SQUARES)) != (bool(bb_b & _BB_LIGHT_SQUARES)))
        ):
            score = _trunc_div(score * 3, 5)

        # Endgame mop-up: drive losing king to corner/edge and bring winning king closer
        if phase <= 6 and w_king_sq >= 0 and b_king_sq >= 0:
            if score >= 350:
                dist = abs(w_kf - b_kf) + abs(w_kr - b_kr)
                score += _CENTER_MANHATTAN[b_king_sq] * 10 + (14 - dist) * 4
            elif score <= -350:
                dist = abs(w_kf - b_kf) + abs(w_kr - b_kr)
                score -= _CENTER_MANHATTAN[w_king_sq] * 10 + (14 - dist) * 4

        return score