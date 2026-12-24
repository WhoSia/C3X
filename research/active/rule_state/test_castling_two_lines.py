import contextlib
import unittest
from unittest import mock

import chess
import chess.engine

import two_lines as T
import c3x_reason_check as R

FEN = "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3"
ITEM = {"case": "k", "group": "ERROR", "fen": FEN, "pair": ["g8f6", "f7f6"], "gap_cp": [100] * 4, "bands_cp": [5] * 4, "lines": [["g8f6", "d2d3", "f8c5"], ["f7f6", "d2d4"]]}
D4 = ["wPd3d4", "wPd2d4"]


def info(cp, move, depth, **kw):
    return {"score": chess.engine.PovScore(chess.engine.Cp(cp), chess.WHITE), "pv": [chess.Move.from_uci(move)], "depth": depth, **kw}


class Engine:
    """Two lines for White after 3...f6: first d4, then the second move."""
    def __init__(self, second, top="d2d4", **kw):
        self.second, self.top, self.kw, self.asked = second, top, kw, []

    def analyse(self, board, limit, **options):
        self.asked.append((board.fen(), limit.depth, options["multipv"]))
        return [info(80, self.top, limit.depth), info(self.second, "d2d3" if self.top == "d2d4" else "d2d4", limit.depth, **self.kw)]


def verdict(engine, moves=D4):
    return T.two(lambda: contextlib.nullcontext((engine, None)), ITEM, moves, ITEM["lines"][1], 1)


class TwoLinesTests(unittest.TestCase):
    def test_a_much_worse_second_reply_names_the_first(self):
        engine = Engine(20)
        self.assertEqual(verdict(engine), {"status": "EXPLAINS", "blocked_cp": [40] * 4})
        self.assertEqual([a[1:] for a in engine.asked], [(11, 2), (12, 2), (13, 2), (14, 2)])
        self.assertEqual(engine.asked[0][0].split()[1], "w")

    def test_close_second_other_best_and_unusable_scores_name_nothing(self):
        self.assertEqual(verdict(Engine(60))["status"], "NO")
        self.assertEqual(verdict(Engine(-300, top="b1c3"))["blocked_cp"], [100] * 4)
        self.assertEqual(verdict(Engine(20, lowerbound=True))["blocked_cp"], [None] * 4)
        self.assertEqual(verdict(Engine(20), ["wNb1c3"])["status"], "NO")

    def test_unequal_depth_is_no_score(self):
        code = lambda m: [m.uci()]
        self.assertIsNone(T.cost([info(80, "d2d4", 11), info(0, "d2d3", 10)], 11, chess.WHITE, ["d2d4"], code))
        self.assertEqual(T.cost([info(80, "d2d4", 11), info(0, "d2d3", 11)], 11, chess.WHITE, ["d2d4"], code), 80)
        self.assertIsNone(T.cost([info(80, "d2d4", 11)], 11, chess.WHITE, ["d2d4"], code))

    def rows(self, ban, two, again, n=200):
        o = lambda i: {"kind": "REPLY", **{k: {"status": "EXPLAINS" if f(i) else "NO"} for k, f in (("BAN", ban), ("TWO", two), ("AGAIN", again))}, "RANDOM": {"status": "NO"}}
        return [{"group": "ERROR", "options": [o(i)]} for i in range(n)]

    def test_games_verdicts(self):
        half, third = (lambda i: i % 2 == 0), (lambda i: i % 4 == 0)
        self.assertEqual(T.games_part(self.rows(half, half, half), 200)["L"]["status"], "SAME")
        self.assertEqual(T.games_part(self.rows(half, third, half), 200)["L"]["status"], "DIFFERENT")
        self.assertEqual(T.games_part(self.rows(half, third, third), 200)["L"]["status"], "SAME")
        self.assertEqual(T.games_part(self.rows(half, half, half, 100), 200)["L"]["status"], "HOLD")

    def test_endings_verdicts_and_use(self):
        def rows(two):
            return [{"options": [{"BAN": {"status": "EXPLAINS"}, "TWO": {"status": two(i)}, "NAME": {"status": "EXPLAINS"}, "AGAIN": {"status": "EXPLAINS"}, "WHOLE": True, "ONCE": True}]} for i in range(100)]
        same, worse = T.endings(rows(lambda i: "EXPLAINS"), 200), T.endings(rows(lambda i: "EXPLAINS" if i % 3 else "NO"), 200)
        self.assertEqual([x["truths"]["ONCE"]["D"]["status"] for x in (same, worse)], ["TWO_ENOUGH", "BAN_BETTER"])
        result = lambda e, s, ok=True: {"endings": e, "games": {"L": {"status": s}}, "gates": {"g": {"pass": ok}}}
        self.assertEqual([T.use(result(same, "SAME")), T.use(result(worse, "SAME")), T.use(result(same, "DIFFERENT")), T.use(result(same, "SAME", False))],
                         ["RECOMMEND_TWO_LINES", "BAN_IS_NEEDED", "SHOW_BOTH", "HOLD"])

    def test_only_the_clock_changes(self):
        self.assertEqual(T.later_clock(FEN), FEN.replace(" 3 3", " 4 3"))


if __name__ == "__main__":
    unittest.main()
