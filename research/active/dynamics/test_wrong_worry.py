import unittest

import chess
import wrong_worry as W


class WrongWorryTests(unittest.TestCase):
    """16.h3 stops ...Ng4 (g4 is guarded); costs are looked up instead of searched."""
    BOARD = chess.Board("r4rk1/pppq1ppp/3p1n2/8/8/3P4/PPPQ1PPP/R4RK1 w - - 0 16")
    T = chess.Move.from_uci("f6g4")

    def with_costs(self, table, call):
        old, W.cost = W.cost, lambda engine, board, t, base, depth: table[board.fen().split()[0], depth]
        try:
            return call()
        finally:
            W.cost = old

    def key(self, uci=None):
        return (W.after(self.BOARD, uci) if uci else W.passed(self.BOARD)).fen().split()[0]

    def test_pass(self):
        self.assertEqual(W.passed(self.BOARD).turn, chess.BLACK)
        self.assertIsNone(W.passed(chess.Board("4k3/8/8/8/8/8/4r3/4K3 w - - 0 1")))

    def test_stops(self):
        ask = lambda uci, now: self.with_costs({(self.key(uci), 6): now}, lambda: W.stops(None, self.BOARD, uci, self.T, 200, 0))
        self.assertEqual([ask("h2h3", 100), ask("h2h3", 101), ask("a2a3", 200), ask("h2h3", None)], [True, False, False, False])
        # A move that takes or gives check does more than stop something.
        self.assertFalse(W.stops(None, chess.Board("4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1"), "e4d5", chess.Move.from_uci("d5e4"), 200, 0))

    def test_nothing(self):
        idle, b = self.key(), self.key("a2a3")
        ask = lambda *v: self.with_costs(dict(zip(((idle, 14), (b, 6), (b, 14)), v)), lambda: W.nothing(None, self.BOARD, W.passed(self.BOARD), "a2a3", self.T, 200, 0))
        self.assertEqual([ask(50, 0, 0), ask(51, 100, 50), ask(51, 99, 50), ask(51, 100, 51)], ["PASS", "BETTER", None, None])

    def test_verdicts(self):
        r = lambda played, other: {"worry": "Ng4", "nothing": "PASS", "played": played, "other": other, "twin": "a3"}
        self.assertEqual(W.summary([r(True, False)] * 10 + [r(False, False)] * 990)["verdict"], "RARE")
        self.assertEqual(W.summary([r(True, False)] * 50 + [r(False, False)] * 950)["verdict"], "WORTH_A_TEST")
        self.assertEqual(W.summary([r(True, True)] * 50 + [r(False, False)] * 950)["verdict"], "NOT_SPECIFIC")


if __name__ == "__main__":
    unittest.main()
