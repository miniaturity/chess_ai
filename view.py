import pygame, chess

# Display constants
WIDTH, HEIGHT = 640, 640
DIMENSION = 8
SQ_SIZE = WIDTH // DIMENSION

# Colors
HIGHLIGHT_LIGHT_SQ = (152, 219, 235)
HIGHLIGHT_DARK_SQ = (110, 188, 211)
PREMOVE_LIGHT_SQ = (244, 134, 122)
PREMOVE_DARK_SQ = (214, 98, 90)
TEXT_BG = (0, 0, 0)

# Mapping for pieces
PIECES = {
    'P': "wp.png", 'N': "wn.png", 'B': "wb.png", 'R': "wr.png", 'Q': "wq.png", 'K': "wk.png",
    'p': "bp.png", 'n': "bn.png", 'b': "bb.png", 'r': "br.png", 'q': "bq.png", 'k': "bk.png"
}

def square_rect(sq: int) -> pygame.Rect:
    col = chess.square_file(sq)
    row = 7 - chess.square_rank(sq)
    return pygame.Rect(col * SQ_SIZE, row * SQ_SIZE, SQ_SIZE, SQ_SIZE)

class ChessView:
    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.banner_font = pygame.font.SysFont("arial", 36, bold=True)
        self.board_image = pygame.transform.scale(
            pygame.image.load("assets/board.png"),
            (WIDTH, HEIGHT)
        )
        self.piece_images = {}
        for symbol, file_name in PIECES.items():
            image = pygame.image.load("assets/pieces/" + file_name).convert_alpha()
            self.piece_images[symbol] = pygame.transform.smoothscale(image, (SQ_SIZE, SQ_SIZE))

    def draw_game_state(self, board: chess.Board, shown: chess.Board, selected_sq: int | None,
                        targets: list[int], premoves: list[chess.Move],
                        drag_pos: tuple[int, int] | None):
        """
        board is the real game 
        shown is the board with premoves applied
        drag_pos is the mouse while dragging
        rayhan alwi is the goat
        baojun is the baojun
        """
        dragged_sq = selected_sq if drag_pos else None
        self.screen.blit(self.board_image, (0, 0))
        for move in premoves:
            self._highlight(move.from_square, PREMOVE_LIGHT_SQ, PREMOVE_DARK_SQ)
            self._highlight(move.to_square, PREMOVE_LIGHT_SQ, PREMOVE_DARK_SQ)
        if selected_sq is not None:
            self._highlight(selected_sq, HIGHLIGHT_LIGHT_SQ, HIGHLIGHT_DARK_SQ)
        self._draw_pieces(shown, dragged_sq)
        self._draw_move_hints(shown, targets)
        if dragged_sq is not None:
            self._draw_dragged(shown.piece_at(dragged_sq), drag_pos)
        if board.is_game_over():
            self._draw_game_over(board)

    def _highlight(self, sq, light, dark):
        rect = square_rect(sq)
        is_light = (rect.x // SQ_SIZE + rect.y // SQ_SIZE) % 2 == 0
        pygame.draw.rect(self.screen, light if is_light else dark, rect)

    def _draw_transparent_circle(self, color, center, radius, width=0):
        target_rect = pygame.Rect(center, (0, 0)).inflate((radius * 2, radius * 2))
        shape_surface = pygame.Surface(target_rect.size, pygame.SRCALPHA)
        pygame.draw.circle(shape_surface, color, (radius, radius), radius, width)
        self.screen.blit(shape_surface, target_rect)

    def _draw_move_hints(self, board: chess.Board, targets: list[int]):
        for sq in set(targets):
            center = square_rect(sq).center
            if board.piece_at(sq):
                self._draw_transparent_circle((0, 0, 0, 30), center, SQ_SIZE // 2, 7)
            else:
                self._draw_transparent_circle((0, 0, 0, 30), center, SQ_SIZE // 6)

    def _draw_pieces(self, board: chess.Board, dragged_sq: int | None):
        for sq, piece in board.piece_map().items():
            image = self.piece_images[piece.symbol()]
            if sq == dragged_sq:
                image = image.copy()
                image.set_alpha(90)  # faded ghost on the origin square if dragged
            self.screen.blit(image, square_rect(sq))

    def _draw_dragged(self, piece: chess.Piece, pos: tuple[int, int]):
        # outline the square under the cursor, then draw the piece on the cursor 
        hover = pygame.Rect(pos[0] // SQ_SIZE * SQ_SIZE, pos[1] // SQ_SIZE * SQ_SIZE, SQ_SIZE, SQ_SIZE)
        pygame.draw.rect(self.screen, (255, 255, 255), hover, 4)
        image = self.piece_images[piece.symbol()]
        self.screen.blit(image, image.get_rect(center=pos))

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