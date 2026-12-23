import chess
from agent import ChessAgent

board = chess.Board()
for uci in ["e2e4", "e7e6", "d2d4", "g8f6", "e4e5"]:
    board.push(chess.Move.from_uci(uci))

agent = ChessAgent(color=chess.BLACK, max_depth=4, use_book=False)
for m in [chess.Move.from_uci("b8c6"), chess.Move.from_uci("f6d5")]:
    board.push(m)
    print(m.uci(), "eval_side_to_move:", agent.evaluate_side_to_move(board))
    board.pop()
