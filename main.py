import threading
import pygame
import chess
from view import (
    ChessView, WIDTH, HEIGHT, SQ_SIZE,
    RIGHT_CLICK_RED, ARROW_ORANGE, ANNOTATION_GREEN, ANNOTATION_BLUE,
)
from agent import ChessAgent

# Load sounds
pygame.mixer.init()
SOUND_NAMES = [
    "capture", "castle", "game-end", "game-start", "illegal",
    "move-check", "move-opponent", "move-self", "premove", "promote",
]
SOUNDS = {}
for s in SOUND_NAMES:
    SOUNDS[s] = pygame.mixer.Sound("assets/sounds/" + s + ".ogg")

# --- GAME SETTINGS ---
# Set both to False to watch two AI agents battle each other!
HUMAN_PLAYS_WHITE = True
HUMAN_PLAYS_BLACK = False
AI_DEPTH = 6
AI_MIN_DELAY_MS = 500  # Minimum time before the AI's move appears


def get_square_from_mouse(pos: tuple[int, int]) -> int:
    col = min(max(pos[0] // SQ_SIZE, 0), 7)
    row = min(max(pos[1] // SQ_SIZE, 0), 7)
    return chess.square(col, 7 - row)


def get_annotation_color(mods: int, is_arrow: bool) -> tuple[int, int, int, int]:
    """Match chess.com modifier colors for right-click highlights and arrows."""
    if mods & pygame.KMOD_SHIFT:
        return ANNOTATION_GREEN
    if mods & pygame.KMOD_ALT:
        return ANNOTATION_BLUE
    if mods & (pygame.KMOD_CTRL | pygame.KMOD_META):
        return RIGHT_CLICK_RED
    return ARROW_ORANGE if is_arrow else RIGHT_CLICK_RED


def as_move(board: chess.Board, from_sq: int, to_sq: int) -> chess.Move:
    """Build a move, auto-promoting pawns to a Queen."""
    promotion = None
    if board.piece_type_at(from_sq) == chess.PAWN and chess.square_rank(to_sq) in (0, 7):
        promotion = chess.QUEEN
    return chess.Move(from_sq, to_sq, promotion=promotion)


def apply_premoves(board: chess.Board, premoves: list[chess.Move]) -> chess.Board:
    """Return the board as it should LOOK with all premoves made."""
    virtual = board.copy(stack=False)
    for move in premoves:
        piece = virtual.remove_piece_at(move.from_square)
        if piece is None:
            continue
        if move.promotion:
            piece = chess.Piece(move.promotion, piece.color)
        virtual.set_piece_at(move.to_square, piece)
        # Castling: bring the rook along
        df = chess.square_file(move.to_square) - chess.square_file(move.from_square)
        if piece.piece_type == chess.KING and abs(df) == 2:
            rank = chess.square_rank(move.from_square)
            rook = virtual.remove_piece_at(chess.square(7 if df > 0 else 0, rank))
            if rook:
                virtual.set_piece_at(chess.square(5 if df > 0 else 3, rank), rook)
    return virtual


def premove_targets(board: chess.Board, from_sq: int) -> list[int]:
    """Squares a piece could ever reach, ignoring blockers, checks and captures."""
    piece = board.piece_at(from_sq)
    if piece is None:
        return []
    kind, color = piece.piece_type, piece.color
    f0, r0 = chess.square_file(from_sq), chess.square_rank(from_sq)
    targets = []
    for sq in chess.SQUARES:
        if sq == from_sq:
            continue
        df, dr = chess.square_file(sq) - f0, chess.square_rank(sq) - r0
        diagonal, straight = abs(df) == abs(dr), df == 0 or dr == 0
        if kind == chess.PAWN:
            step = 1 if color == chess.WHITE else -1
            start = 1 if color == chess.WHITE else 6
            ok = (abs(df) <= 1 and dr == step) or (df == 0 and dr == 2 * step and r0 == start)
        elif kind == chess.KNIGHT:
            ok = {abs(df), abs(dr)} == {1, 2}
        elif kind == chess.BISHOP:
            ok = diagonal
        elif kind == chess.ROOK:
            ok = straight
        elif kind == chess.QUEEN:
            ok = diagonal or straight
        else:
            ok = max(abs(df), abs(dr)) == 1
            home = chess.E1 if color == chess.WHITE else chess.E8
            if from_sq == home and dr == 0 and abs(df) == 2:
                ok = (
                    board.has_kingside_castling_rights(color)
                    if df > 0
                    else board.has_queenside_castling_rights(color)
                )
        if ok:
            targets.append(sq)
    return targets


def start_ai(agent: ChessAgent, board: chess.Board) -> dict:
    """Run the agent in the background so the window stays responsive."""
    job = {"move": None, "error": None, "done": False, "started": pygame.time.get_ticks()}

    def work(board_copy):
        try:
            job["move"] = agent.get_move(board_copy)
        except Exception as e:
            job["error"] = e
        job["done"] = True

    # Pass a copy of the board so a buggy agent can't corrupt the real game state!
    threading.Thread(target=work, args=(board.copy(),), daemon=True).start()
    return job


def get_draw_termination(board: chess.Board) -> chess.Termination | None:
    """Return a draw termination if threefold repetition or the 50-move rule applies."""
    if board.is_repetition(3) or board.can_claim_threefold_repetition():
        return chess.Termination.THREEFOLD_REPETITION
    if board.is_fifty_moves() or board.can_claim_fifty_moves():
        return chess.Termination.FIFTY_MOVES
    return None


def is_game_over_with_draws(board: chess.Board) -> bool:
    return board.is_game_over(claim_draw=True) or get_draw_termination(board) is not None


def push_move_with_sound(board, move, default_sound):
    is_capture = board.is_capture(move)
    is_castling = board.is_castling(move)
    is_promotion = move.promotion is not None
    board.push(move)
    if board.is_check():
        SOUNDS["move-check"].play()
    elif is_capture:
        SOUNDS["capture"].play()
    elif is_castling:
        SOUNDS["castle"].play()
    elif is_promotion:
        SOUNDS["promote"].play()
    else:
        SOUNDS[default_sound].play()


def reset_search_contexts(agents: dict[chess.Color, ChessAgent | None]) -> None:
    """Clear transposition tables, killers, and history for all active AI agents."""
    for agent in agents.values():
        if agent is not None:
            agent.ctx.tt.clear()
            agent.ctx.killers.clear()
            agent.ctx.history.clear()


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_icon(pygame.image.load("assets/favicon.png"))
    pygame.display.set_caption("Trickyfish (1900)")
    clock = pygame.time.Clock()

    # 1. Initialize Model, View, and Agents
    board = chess.Board()
    view = ChessView(screen)
    humans = {chess.WHITE: HUMAN_PLAYS_WHITE, chess.BLACK: HUMAN_PLAYS_BLACK}
    agents = {c: None if humans[c] else ChessAgent(c, max_depth=AI_DEPTH) for c in chess.COLORS}

    selected_sq = None
    dragging = False
    deselect_on_release = False
    premoves = []
    highlighted_squares: dict[int, tuple[int, int, int, int]] = {}
    arrows: dict[tuple[int, int], tuple[int, int, int, int]] = {}
    right_drag_start: int | None = None
    last_ai_move = None
    ai_job = None
    game_over_sound_played = False
    running = True
    SOUNDS["game-start"].play()

    def controlled_color():
        """Which side the mouse currently controls (None for AI vs AI)."""
        if humans[board.turn]:
            return board.turn
        other = not board.turn
        return other if humans[other] else None

    def targets_for(shown, sq):
        if sq is None:
            return []
        if humans[board.turn]:
            return [m.to_square for m in board.legal_moves if m.from_square == sq]
        return premove_targets(shown, sq)

    def try_move(shown, from_sq, to_sq) -> bool:
        """Play a move on our turn, or queue it as a premove."""
        nonlocal last_move
        if to_sq not in targets_for(shown, from_sq):
            return False
        move = as_move(shown, from_sq, to_sq)
        if humans[board.turn]:
            push_move_with_sound(board, move, "move-self")
            last_move = move
        else:
            premoves.append(move)
            SOUNDS["premove"].play()
        return True

    while running:
        game_over = is_game_over_with_draws(board)

        # 2. Handle User Input (allowed on both turns)
        for event in pygame.event.get():
            keys = pygame.key.get_pressed()

            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN and keys[pygame.K_LSHIFT] and keys[pygame.K_r]:  # Reset
                board.reset()
                reset_search_contexts(agents)
                premoves.clear()
                highlighted_squares.clear()
                arrows.clear()
                right_drag_start = None
                last_ai_move = None
                selected_sq, dragging = None, False
                ai_job = None
                game_over_sound_played = False
                SOUNDS["game-start"].play()

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
                was_dragging = dragging
                premoves.clear()
                selected_sq, dragging = None, False
                if not was_dragging:
                    right_drag_start = get_square_from_mouse(event.pos)

            elif event.type == pygame.MOUSEBUTTONUP and event.button == 3 and right_drag_start is not None:
                end_sq = get_square_from_mouse(event.pos)
                mods = pygame.key.get_mods()
                if end_sq == right_drag_start:
                    color = get_annotation_color(mods, is_arrow=False)
                    if highlighted_squares.get(end_sq) == color:
                        del highlighted_squares[end_sq]
                    else:
                        highlighted_squares[end_sq] = color
                else:
                    color = get_annotation_color(mods, is_arrow=True)
                    key = (right_drag_start, end_sq)
                    if arrows.get(key) == color:
                        del arrows[key]
                    else:
                        arrows[key] = color
                right_drag_start = None

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                highlighted_squares.clear()
                arrows.clear()
                right_drag_start = None

                sq = get_square_from_mouse(event.pos)
                shown = apply_premoves(board, premoves)
                if selected_sq is not None:
                    if try_move(shown, selected_sq, sq):
                        selected_sq = None
                        continue
                    elif shown.piece_at(sq) is None:
                        SOUNDS["illegal"].play()
                piece = shown.piece_at(sq)
                if piece:
                    deselect_on_release = selected_sq == sq
                    selected_sq, dragging = sq, True
                else:
                    selected_sq = None

            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and dragging:
                dragging = False
                sq = get_square_from_mouse(event.pos)
                if sq == selected_sq:
                    if deselect_on_release:
                        selected_sq = None
                else:
                    if not try_move(apply_premoves(board, premoves), selected_sq, sq):
                        SOUNDS["illegal"].play()
                    selected_sq = None

        # 3. Handle AI Turn (never blocks the window)
        if not humans[board.turn] and not game_over:
            if ai_job is None:
                ai_job = start_ai(agents[board.turn], board)
            elif ai_job["done"] and pygame.time.get_ticks() - ai_job["started"] >= AI_MIN_DELAY_MS:
                ai_move = ai_job["move"]
                error, ai_job = ai_job["error"], None
                if error:
                    print(f"AI CRASHED: {error!r}")
                    running = False
                elif ai_move not in board.legal_moves:
                    print(f"ILLEGAL MOVE ATTEMPTED BY AI: {ai_move}")
                    running = False
                else:
                    push_move_with_sound(board, ai_move, "move-opponent")
                    last_move = ai_move
                    if premoves and humans[board.turn] and not is_game_over_with_draws(board):
                        premove = premoves.pop(0)
                        if premove in board.legal_moves:
                            push_move_with_sound(board, premove, "move-self")
                            last_move = premove
                        else:
                            premoves.clear()

        # 4. Render Current State
        game_over = is_game_over_with_draws(board)
        if game_over:
            premoves.clear()
            selected_sq, dragging = None, False
            if not game_over_sound_played:
                SOUNDS["game-end"].play()
                game_over_sound_played = True

        shown = apply_premoves(board, premoves)
        if selected_sq is not None:
            piece = shown.piece_at(selected_sq)
            if not piece:
                selected_sq, dragging = None, False

        preview_arrow = None
        if right_drag_start is not None:
            hover_sq = get_square_from_mouse(pygame.mouse.get_pos())
            if hover_sq != right_drag_start:
                preview_arrow = (
                    right_drag_start,
                    hover_sq,
                    get_annotation_color(pygame.key.get_mods(), is_arrow=True),
                )

        view.draw_game_state(
            board,
            shown,
            selected_sq,
            targets_for(shown, selected_sq),
            premoves,
            pygame.mouse.get_pos(),
            pygame.mouse.get_pos() if dragging else None,
            last_move=board.peek() if board.move_stack else None,
            highlighted_squares=highlighted_squares,
            arrows=arrows,
            preview_arrow=preview_arrow,
        )

        # Draw explicit repetition / 50-move banner if board.outcome() is None
        if game_over and board.outcome(claim_draw=True) is None:
            draw_reason = get_draw_termination(board)
            if draw_reason is not None:
                overlay = pygame.Surface((WIDTH, 80))
                overlay.set_alpha(210)
                overlay.fill((0, 0, 0))
                screen.blit(overlay, (0, HEIGHT // 2 - 40))
                text_surf = view.banner_font.render(f"Draw ({draw_reason.name})!", True, (255, 255, 255))
                screen.blit(text_surf, text_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2)))

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()

if __name__ == "__main__":
    main()