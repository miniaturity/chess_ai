import pygame
import chess
from view import ChessView, WIDTH, HEIGHT, SQ_SIZE
from agent import ChessAgent

# --- GAME SETTINGS ---
# Set both to False to watch two AI agents battle each other!
HUMAN_PLAYS_WHITE = True
HUMAN_PLAYS_BLACK = False
AI_DEPTH = 3

def get_square_from_mouse(pos: tuple[int, int]) -> int:
    x, y = pos
    col = x // SQ_SIZE
    row = y // SQ_SIZE
    return chess.square(col, 7 - row)

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_icon(pygame.image.load("assets/favicon.png"))
    pygame.display.set_caption("AI Chess - MVC Architecture")
    clock = pygame.time.Clock()

    # 1. Initialize Model, View, and Agents
    board = chess.Board()
    view = ChessView(screen)
    
    white_agent = None if HUMAN_PLAYS_WHITE else ChessAgent(chess.WHITE, max_depth=AI_DEPTH)
    black_agent = None if HUMAN_PLAYS_BLACK else ChessAgent(chess.BLACK, max_depth=AI_DEPTH)

    selected_sq = None
    valid_moves_for_selected = []
    running = True

    while running:
        is_human_turn = (
            (board.turn == chess.WHITE and HUMAN_PLAYS_WHITE) or
            (board.turn == chess.BLACK and HUMAN_PLAYS_BLACK)
        )

        # 2. Handle User Input (Human Turn)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:  # Press 'R' to reset game
                    board.reset()
                    selected_sq = None
                    valid_moves_for_selected = []

            elif event.type == pygame.MOUSEBUTTONDOWN and is_human_turn and not board.is_game_over():
                clicked_sq = get_square_from_mouse(pygame.mouse.get_pos())
                
                # Check if player clicked a valid destination square
                move = chess.Move(selected_sq, clicked_sq) if selected_sq is not None else None
                
                # Auto-promote pawns to Queen for simplicity in UI
                if selected_sq is not None and board.piece_type_at(selected_sq) == chess.PAWN:
                    if chess.square_rank(clicked_sq) in (0, 7):
                        move = chess.Move(selected_sq, clicked_sq, promotion=chess.QUEEN)

                if move in board.legal_moves:
                    board.push(move)
                    selected_sq = None
                    valid_moves_for_selected = []
                else:
                    # Select a piece of the current player's color
                    piece = board.piece_at(clicked_sq)
                    if piece and piece.color == board.turn:
                        selected_sq = clicked_sq
                        valid_moves_for_selected = [
                            m for m in board.legal_moves if m.from_square == selected_sq
                        ]
                    else:
                        selected_sq = None
                        valid_moves_for_selected = []

        # 3. Render Current State (Draw before AI thinks so human sees their move!)
        view.draw_game_state(board, selected_sq, valid_moves_for_selected)
        pygame.display.flip()

        # 4. Handle AI Turn
        if not is_human_turn and not board.is_game_over():
            pygame.time.delay(150)  # Slight pause so humans can follow AI vs AI games
            active_agent = white_agent if board.turn == chess.WHITE else black_agent
            
            # Pass a copy of the board so a buggy agent can't corrupt the real game state!
            ai_move = active_agent.get_move(board.copy())
            
            if ai_move in board.legal_moves:
                board.push(ai_move)
            else:
                print(f"ILLEGAL MOVE ATTEMPTED BY AI: {ai_move}")
                running = False

        clock.tick(60)

    pygame.quit()

if __name__ == "__main__":
    main()