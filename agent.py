import chess
import random

class ChessAgent:
    def __init__(self, color: chess.Color, max_depth: int = 3):
        self.color = color
        self.max_depth = max_depth

    def get_move(self, board: chess.Board) -> chess.Move:
        """
        Tournament Entry Point: Given the current board, return the best legal move.
        TO DO: Replace random choice with Alpha-Beta Search!
        """
        legal_moves = list(board.legal_moves)
        return random.choice(legal_moves)

    def evaluate_board(self, board: chess.Board) -> float:
        """
        TO DO: Write your utility function!
        Positive score = good for White, Negative score = good for Black.
        """
        if board.is_checkmate():
            return -99999 if board.turn == chess.WHITE else 99999
        if board.is_stalemate() or board.is_insufficient_material():
            return 0
        
        # Basic material count starter (P=1, N=3, B=3, R=5, Q=9)
        piece_values = {
            chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3,
            chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0
        }
        score = 0
        for piece_type, value in piece_values.items():
            score += len(board.pieces(piece_type, chess.WHITE)) * value
            score -= len(board.pieces(piece_type, chess.BLACK)) * value
        return score

    # TO DO: Implement minimax(self, board, depth, alpha, beta, maximizing_player)