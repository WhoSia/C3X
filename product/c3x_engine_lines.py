"""Engine adapter: a score bound belongs to the last score line only."""


class LastLineBounds:
    """Delegate to a python-chess SimpleEngine, correcting stale bound flags.

    python-chess merges every info line into one dict, and a line without a
    bound does not clear an earlier lowerbound/upperbound. Stockfish prints
    such lines in searches longer than 3 seconds, so an exact final score was
    reported as bounded and every long comparison ended in HOLD.
    """

    def __init__(self, engine):
        self._engine = engine

    def __getattr__(self, name):
        return getattr(self._engine, name)

    def analyse(self, board, limit, *, multipv=None, **kwargs):
        last = {}
        with self._engine.analysis(board, limit, multipv=multipv, **kwargs) as stream:
            for line in stream:
                if "score" in line:
                    last[line.get("multipv", 1)] = line
            stream.wait()
            rows = [dict(row) for row in stream.multipv]
        for rank, row in enumerate(rows, 1):
            for flag in ("lowerbound", "upperbound"):
                row.pop(flag, None)
                if last.get(rank, {}).get(flag):
                    row[flag] = True
        return rows[0] if multipv is None else rows
