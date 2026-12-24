import math
import pygame
import chess

WIDTH, HEIGHT = 640, 640
DIMENSION = 8
SQ_SIZE = WIDTH // DIMENSION

HIGHLIGHT_LIGHT_SQ = (152, 219, 235)
HIGHLIGHT_DARK_SQ = (110, 188, 211)
PREMOVE_LIGHT_SQ = (244, 134, 122)
PREMOVE_DARK_SQ = (214, 98, 90)
CHECK_RED = (220, 50, 47, 145)
RIGHT_CLICK_RED = (235, 97, 80, 204)
ARROW_ORANGE = (255, 170, 0, 204)
ANNOTATION_GREEN = (172, 206, 89, 204)
ANNOTATION_BLUE = (82, 176, 220, 204)
TEXT_BG = (0, 0, 0)

PIECES = {
    'P': "wp.png", 'N': "wn.png", 'B': "wb.png", 'R': "wr.png", 'Q': "wq.png", 'K': "wk.png",
    'p': "bp.png", 'n': "bn.png", 'b': "bb.png", 'r': "br.png", 'q': "bq.png", 'k': "bk.png",
}


class ChessView:
    def __init__(self, screen: pygame.Surface, flipped: bool = False):
        self.flipped = flipped
        self.screen = screen
        self.banner_font = pygame.font.SysFont("arial", 36, bold=True)
        self.board_image = pygame.transform.scale(
            pygame.image.load("assets/board.png"),
            (WIDTH, HEIGHT),
        )
        self.piece_images = {}
        for symbol, file_name in PIECES.items():
            image = pygame.image.load("assets/pieces/" + file_name).convert_alpha()
            self.piece_images[symbol] = pygame.transform.smoothscale(image, (SQ_SIZE, SQ_SIZE))

    def draw_game_state(
        self,
        board: chess.Board,
        shown: chess.Board,
        selected_sq: int | None,
        targets: list[int],
        premoves: list[chess.Move],
        mouse_pos: tuple[int, int] | None,
        drag_pos: tuple[int, int] | None,
        last_move: chess.Move | None = None,
        highlighted_squares: dict[int, tuple[int, int, int, int]] | None = None,
        arrows: dict[tuple[int, int], tuple[int, int, int, int]] | None = None,
        preview_arrow: tuple[int, int, tuple[int, int, int, int]] | None = None,
    ):
        """
        board is the real game
        shown is the board with premoves applied
        mouse_pos is the mouse in any case
        drag_pos is the mouse while dragging
        last_move is the most recent non-player move (blue highlight)
        """
        dragged_sq = selected_sq if drag_pos else None
        self.screen.blit(self.board_image, (0, 0))

        if last_move is not None:
            self._highlight(last_move.from_square, HIGHLIGHT_LIGHT_SQ, HIGHLIGHT_DARK_SQ)
            self._highlight(last_move.to_square, HIGHLIGHT_LIGHT_SQ, HIGHLIGHT_DARK_SQ)

        for move in premoves:
            self._highlight(move.from_square, PREMOVE_LIGHT_SQ, PREMOVE_DARK_SQ)
            self._highlight(move.to_square, PREMOVE_LIGHT_SQ, PREMOVE_DARK_SQ)

        if board.is_check():
            king_sq = board.king(board.turn)
            if king_sq is not None:
                self._highlight_alpha(king_sq, CHECK_RED)

        if selected_sq is not None:
            self._highlight(selected_sq, HIGHLIGHT_LIGHT_SQ, HIGHLIGHT_DARK_SQ)

        if highlighted_squares:
            for sq, rgba in highlighted_squares.items():
                self._highlight_alpha(sq, rgba)

        self._draw_pieces(shown, dragged_sq)
        self._draw_move_hints(shown, targets, mouse_pos)
        self._draw_hover(shown, mouse_pos, drag_pos)
        self._draw_arrows(arrows, preview_arrow)

        if dragged_sq is not None and drag_pos is not None:
            self._draw_dragged(shown.piece_at(dragged_sq), drag_pos)
        if board.is_game_over():
            self._draw_game_over(board)

    def square_rect(self, sq: int) -> pygame.Rect:
        col = chess.square_file(sq)
        row = 7 - chess.square_rank(sq)
        if self.flipped:
            col, row = 7 - col, 7 - row
        return pygame.Rect(col * SQ_SIZE, row * SQ_SIZE, SQ_SIZE, SQ_SIZE)

    def _highlight(self, sq: int, light: tuple[int, int, int], dark: tuple[int, int, int]):
        rect = self.square_rect(sq)
        is_light = (rect.x // SQ_SIZE + rect.y // SQ_SIZE) % 2 == 0
        pygame.draw.rect(self.screen, light if is_light else dark, rect)

    def _highlight_alpha(self, sq: int, rgba: tuple[int, int, int, int]):
        overlay = pygame.Surface((SQ_SIZE, SQ_SIZE), pygame.SRCALPHA)
        overlay.fill(rgba)
        self.screen.blit(overlay, self.square_rect(sq).topleft)

    def _draw_transparent_circle(self, color, center, radius, width=0):
        target_rect = pygame.Rect(center, (0, 0)).inflate((radius * 2, radius * 2))
        shape_surface = pygame.Surface(target_rect.size, pygame.SRCALPHA)
        pygame.draw.circle(shape_surface, color, (radius, radius), radius, width)
        self.screen.blit(shape_surface, target_rect)

    def get_mouse_sq(self, mouse_pos: tuple[int, int]):
        col = min(max(mouse_pos[0] // SQ_SIZE, 0), DIMENSION - 1)
        row = min(max(mouse_pos[1] // SQ_SIZE, 0), DIMENSION - 1)
        mouse_sq = chess.square(col, 7 - row)
        if self.flipped:
            mouse_sq = chess.square(7 - col, row)
        return mouse_sq

    def _draw_move_hints(self, board: chess.Board, targets: list[int], mouse_pos: tuple[int, int]):
        for sq in set(targets):
            center = self.square_rect(sq).center
            if board.piece_at(sq):
                self._draw_transparent_circle((0, 0, 0, 30), center, SQ_SIZE // 2, 7)
            else:
                mouse_sq = self.get_mouse_sq(mouse_pos)
                radius = SQ_SIZE // 6
                if sq == mouse_sq:
                    radius *= 1.5
                self._draw_transparent_circle((0, 0, 0, 30), center, radius)

    def _draw_pieces(self, board: chess.Board, dragged_sq: int | None):
        for sq, piece in board.piece_map().items():
            image = self.piece_images[piece.symbol()]
            if sq == dragged_sq:
                image = image.copy()
                image.set_alpha(90)  # faded ghost on the origin square if dragged
            self.screen.blit(image, self.square_rect(sq))

    def _draw_dragged(self, piece: chess.Piece | None, pos: tuple[int, int]):
        if piece is None:
            return
        image = self.piece_images[piece.symbol()]
        enlarged_image = pygame.transform.smoothscale(image, (SQ_SIZE * 1.07, SQ_SIZE * 1.07))
        self.screen.blit(enlarged_image, enlarged_image.get_rect(center=pos))

    def _draw_hover(self, board: chess.Board, mouse_pos: tuple[int, int], drag_pos):
        if mouse_pos is None:
            return
        mouse_sq = self.get_mouse_sq(mouse_pos)
        col = min(max(mouse_pos[0] // SQ_SIZE, 0), DIMENSION - 1)
        row = min(max(mouse_pos[1] // SQ_SIZE, 0), DIMENSION - 1)
        if board.piece_at(mouse_sq) or drag_pos is not None:
            hover = pygame.Rect(col * SQ_SIZE, row * SQ_SIZE, SQ_SIZE, SQ_SIZE)
            pygame.draw.rect(self.screen, (255, 255, 255), hover, 3)

    def _draw_arrows(
        self,
        arrows: dict[tuple[int, int], tuple[int, int, int, int]] | None,
        preview_arrow: tuple[int, int, tuple[int, int, int, int]] | None = None,
    ):
        preview_key = (preview_arrow[0], preview_arrow[1]) if preview_arrow else None
        if arrows:
            for (from_sq, to_sq), color in arrows.items():
                if preview_arrow and (from_sq, to_sq) == preview_key and color != preview_arrow[2]:
                    continue
                self._draw_arrow(from_sq, to_sq, color)
        if preview_arrow:
            from_sq, to_sq, color = preview_arrow
            # Avoid double-blending alpha when dragging over an identical arrow to toggle it off
            if not (arrows and arrows.get((from_sq, to_sq)) == color):
                self._draw_arrow(from_sq, to_sq, color)

    def _draw_arrow(self, from_sq: int, to_sq: int, color: tuple[int, int, int, int]):
        if from_sq == to_sq:
            return

        x0, y0 = self.square_rect(from_sq).center
        x1, y1 = self.square_rect(to_sq).center

        shaft_half_w = SQ_SIZE * 0.11
        head_half_w = SQ_SIZE * 0.26
        head_len = SQ_SIZE * 0.38
        start_offset = SQ_SIZE * 0.30

        df = abs(chess.square_file(to_sq) - chess.square_file(from_sq))
        dr = abs(chess.square_rank(to_sq) - chess.square_rank(from_sq))

        if {df, dr} == {1, 2}:
            # Knight arrow: travel 2 squares along the long axis first, then turn 90 degrees for 1 square
            if dr == 2:
                corner_sq = chess.square(chess.square_file(from_sq), chess.square_rank(to_sq))
            else:
                corner_sq = chess.square(chess.square_file(to_sq), chess.square_rank(from_sq))
            cx, cy = self.square_rect(corner_sq).center

            len1 = math.hypot(cx - x0, cy - y0)
            len2 = math.hypot(x1 - cx, y1 - cy)
            ux, uy = (cx - x0) / len1, (cy - y0) / len1
            vx, vy = (x1 - cx) / len2, (y1 - cy) / len2

            sx, sy = x0 + ux * start_offset, y0 + uy * start_offset
            bx, by = x1 - vx * head_len, y1 - vy * head_len

            points = [
                (sx - vx * shaft_half_w, sy - vy * shaft_half_w),
                (cx - vx * shaft_half_w + ux * shaft_half_w, cy - vy * shaft_half_w + uy * shaft_half_w),
                (bx + ux * shaft_half_w, by + uy * shaft_half_w),
                (bx + ux * head_half_w, by + uy * head_half_w),
                (x1, y1),
                (bx - ux * head_half_w, by - uy * head_half_w),
                (bx - ux * shaft_half_w, by - uy * shaft_half_w),
                (cx + vx * shaft_half_w - ux * shaft_half_w, cy + vy * shaft_half_w - uy * shaft_half_w),
                (sx + vx * shaft_half_w, sy + vy * shaft_half_w),
            ]
        else:
            dx, dy = x1 - x0, y1 - y0
            dist = math.hypot(dx, dy)
            if dist < 1e-6:
                return
            ux, uy = dx / dist, dy / dist
            nx, ny = -uy, ux

            actual_start_offset = min(start_offset, max(0.0, dist - head_len - 2))
            sx, sy = x0 + ux * actual_start_offset, y0 + uy * actual_start_offset
            bx, by = x1 - ux * head_len, y1 - uy * head_len

            points = [
                (sx - nx * shaft_half_w, sy - ny * shaft_half_w),
                (bx - nx * shaft_half_w, by - ny * shaft_half_w),
                (bx - nx * head_half_w, by - ny * head_half_w),
                (x1, y1),
                (bx + nx * head_half_w, by + ny * head_half_w),
                (bx + nx * shaft_half_w, by + ny * shaft_half_w),
                (sx + nx * shaft_half_w, sy + ny * shaft_half_w),
            ]

        # Render as a single polygon on a 2x supersampled surface for anti-aliased edges with no overlap seams
        pad = 4
        min_x = max(0, int(math.floor(min(p[0] for p in points))) - pad)
        min_y = max(0, int(math.floor(min(p[1] for p in points))) - pad)
        max_x = min(WIDTH, int(math.ceil(max(p[0] for p in points))) + pad)
        max_y = min(HEIGHT, int(math.ceil(max(p[1] for p in points))) + pad)
        w, h = max_x - min_x, max_y - min_y
        if w <= 0 or h <= 0:
            return

        scale = 2
        surf = pygame.Surface((w * scale, h * scale), pygame.SRCALPHA)
        surf.fill((color[0], color[1], color[2], 0))
        scaled_points = [((px - min_x) * scale, (py - min_y) * scale) for px, py in points]
        pygame.draw.polygon(surf, color, scaled_points)
        smooth_surf = pygame.transform.smoothscale(surf, (w, h))
        self.screen.blit(smooth_surf, (min_x, min_y))

    def _draw_game_over(self, board: chess.Board):
        outcome = board.outcome()
        if outcome is None:
            return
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