import pygame, chess

# Display constants
WIDTH, HEIGHT = 640, 640
DIMENSION = 8
SQ_SIZE = WIDTH // DIMENSION

# Colors
HIGHLIGHT_LIGHT_SQ = (152, 219, 235)
HIGHLIGHT_DARK_SQ = (110, 188, 211)
TEXT_BG = (0, 0, 0)

# Mapping for pieces
PIECES = {
    'P': "wp.png", 'N': "wn.png", 'B': "wb.png", 'R': "wr.png", 'Q': "wq.png", 'K': "wk.png",
    'p': "bp.png", 'n': "bn.png", 'b': "bb.png", 'r': "br.png", 'q': "bq.png", 'k': "bk.png"
}

class ChessView:
    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        font_names = ["segoeuisymbol", "applesymbols", "dejavusans", "arialunicodems", None]
        self.piece_font = pygame.font.SysFont(font_names, int(SQ_SIZE * 0.75))
        self.banner_font = pygame.font.SysFont("arial", 36, bold=True)
        self.board_image = pygame.transform.scale(
            pygame.image.load("assets/board.png"),
            (WIDTH, HEIGHT)
        )
        self.piece_images = {}
        for symbol, file_name in PIECES.items():
            image = pygame.image.load("assets/pieces/" + file_name).convert_alpha()
            self.piece_images[symbol] = pygame.transform.smoothscale(image, (SQ_SIZE, SQ_SIZE))

    def draw_game_state(self, board: chess.Board, selected_sq: int | None, valid_moves: list[chess.Move]):
        self._draw_board(selected_sq)
        self._draw_pieces(board)
        self._draw_move_hints(board, valid_moves)
        if board.is_game_over():
            self._draw_game_over(board)

    def _draw_board(self, selected_sq: int | None):
        # Draw board
        self.screen.blit(self.board_image, (0, 0))
        # Highlight selected square
        for row in range(DIMENSION):
            for col in range(DIMENSION):
                sq = chess.square(col, 7 - row)
                if sq == selected_sq:
                    color = HIGHLIGHT_LIGHT_SQ if (row + col) % 2 == 0 else HIGHLIGHT_DARK_SQ
                    pygame.draw.rect(self.screen, color, (col * SQ_SIZE, row * SQ_SIZE, SQ_SIZE, SQ_SIZE))

    def _draw_transparent_circle(self, color, center, radius, width=0):
        target_rect = pygame.Rect(center, (0, 0)).inflate((radius * 2, radius * 2))
        shape_surface = pygame.Surface(target_rect.size, pygame.SRCALPHA)
        pygame.draw.circle(shape_surface, color, (radius, radius), radius, width)
        self.screen.blit(shape_surface, target_rect)

    def _draw_move_hints(self, board, valid_moves: list[chess.Move]):
        for move in valid_moves:
            col = chess.square_file(move.to_square)
            row = 7 - chess.square_rank(move.to_square)
            center = (col * SQ_SIZE + SQ_SIZE // 2, row * SQ_SIZE + SQ_SIZE // 2)
            if board.piece_at(move.to_square):
                self._draw_transparent_circle((0, 0, 0, 30), center, SQ_SIZE // 2, 7)
            else:
                self._draw_transparent_circle((0, 0, 0, 30), center, SQ_SIZE // 6)

    def _draw_pieces(self, board: chess.Board):
        for sq in chess.SQUARES:
            piece = board.piece_at(sq)
            if piece:
                col = chess.square_file(sq)
                row = 7 - chess.square_rank(sq)
                symbol = piece.symbol()
                self.screen.blit(
                    self.piece_images[symbol],
                    (col * SQ_SIZE, row * SQ_SIZE)
                )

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