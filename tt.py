from collections import OrderedDict
import chess

EXACT, LOWER, UPPER = 0, 1, 2

class TTEntry:
    __slots__ = ("depth", "score", "flag", "best_move")

    def __init__(self, depth: int, score: float, flag: int, best_move: chess.Move | None):
        self.depth = depth
        self.score = score
        self.flag = flag
        self.best_move = best_move


class SearchContext:
    def __init__(self, max_entries: int = 200_000):
        self.max_entries = max_entries
        self.tt: OrderedDict[int, TTEntry] = OrderedDict()
        self.killers: dict[int, list[chess.Move | None]] = {}
        self.history: dict[tuple[bool, int, int], int] = {}

    def tt_get(self, key: int) -> TTEntry | None:
        entry = self.tt.get(key)
        if entry is not None:
            self.tt.move_to_end(key)
        return entry

    def tt_put(self, key: int, entry: TTEntry) -> None:
        self.tt[key] = entry
        self.tt.move_to_end(key)
        if len(self.tt) > self.max_entries:
            self.tt.popitem(last=False)

    def record_killer(self, ply: int, move: chess.Move) -> None:
        slots = self.killers.setdefault(ply, [None, None])
        if slots[0] != move:
            slots[1] = slots[0]
            slots[0] = move
