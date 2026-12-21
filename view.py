import pygame
import chess

# Display Constants
WIDTH, HEIGHT = 640, 640
DIMENSION = 8
SQ_SIZE = WIDTH // DIMENSION

# Colors
LIGHT_SQ = (240, 217, 181)
DARK_SQ = (181, 136, 99)
HIGHLIGHT_SQ = (186, 202, 68)
MOVE_HINT_COLOR = (100, 111, 64)
TEXT_BG = (30, 30, 30)

# Unicode mapping for pieces (No external PNGs needed!)
UNICODE_PIECES = {
    'P': '♙', 'N': '♘', 'B': '♗', 'R': '♖', 'Q': '♕', 'K': '♔',
    'p': '♟', 'n': '♞', 'b': '♝', 'r': '♜', 'q': '♛', 'k': '♚'
}

class ChessView:
    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        # Use a font that supports Unicode chess symbols across Windows/Mac/Linux
        font_names = ["segoeuisymbol", "applesymbols", "dejavusans", "arialunicodems", None]
        self.piece_font = pygame.font.SysFont(font_names, int(SQ_SIZE * 0.75))
        self.banner_font = pygame.font.SysFont("arial", 36, bold=True)

    def draw_game_state(self, board: chess.Board, selected_sq: int | None, valid_moves: list[chess.Move]):
        self._draw_board(selected_sq)
        self._draw_move_hints(valid_moves)
        self._draw_pieces(board)
        
        if board.is_game_over():
            self._draw_game_over(board)

    def _draw_board(self, selected_sq: int | None):
        for row in range(DIMENSION):
            for col in range(DIMENSION):
                color = LIGHT_SQ if (row + col) % 2 == 0 else DARK_SQ
                
                # Highlight selected square
                sq = chess.square(col, 7 - row)
                if sq == selected_sq:
                    color = HIGHLIGHT_SQ

                pygame.draw.rect(
                    self.screen, color,
                    pygame.Rect(col * SQ_SIZE, row * SQ_SIZE, SQ_SIZE, SQ_SIZE)
                )

    def _draw_move_hints(self, valid_moves: list[chess.Move]):
        for move in valid_moves:
            col = chess.square_file(move.to_square)
            row = 7 - chess.square_rank(move.to_square)
            center = (col * SQ_SIZE + SQ_SIZE // 2, row * SQ_SIZE + SQ_SIZE // 2)
            pygame.draw.circle(self.screen, MOVE_HINT_COLOR, center, SQ_SIZE // 6)

    def _draw_pieces(self, board: chess.Board):
        for sq in chess.SQUARES:
            piece = board.piece_at(sq)
            if piece:
                col = chess.square_file(sq)
                row = 7 - chess.square_rank(sq)
                symbol = UNICODE_PIECES[piece.symbol()]
                
                # Render piece in crisp black or white with a subtle outline effect
                text_color = (255, 255, 255) if piece.color == chess.WHITE else (15, 15, 15)
                outline_color = (15, 15, 15) if piece.color == chess.WHITE else (220, 220, 220)
                
                center_pos = (col * SQ_SIZE + SQ_SIZE // 2, row * SQ_SIZE + SQ_SIZE // 2)
                
                # Draw subtle shadow/outline for contrast on any square
                outline_surf = self.piece_font.render(symbol, True, outline_color)
                outline_rect = outline_surf.get_rect(center=(center_pos[0] + 1, center_pos[1] + 1))
                self.screen.blit(outline_surf, outline_rect)

                text_surf = self.piece_font.render(symbol, True, text_color)
                text_rect = text_surf.get_rect(center=center_pos)
                self.screen.blit(text_surf, text_rect)

    def _draw_game_over(self, board: chess.Board):
        outcome = board.outcome()
        if outcome.winner == chess.WHITE:
            msg = "Checkmate! White Wins!"
        elif outcome.winner == chess.BLACK:
            msg = "Checkmate! Black Wins!"
        else:
            msg = f"Draw ({outcome.termination.name})!"

        overlay = pygame.Surface((WIDTH, 80))
        overlay.set_alpha(210)
        overlay.fill(TEXT_BG)
        self.screen.blit(overlay, (0, HEIGHT // 2 - 40))

        text_surf = self.banner_font.render(msg, True, (255, 255, 255))
        text_rect = text_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2))
        self.screen.blit(text_surf, text_rect)