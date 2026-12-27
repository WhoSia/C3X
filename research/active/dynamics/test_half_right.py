import unittest

import half_right as W

FEN = "r4rk1/1b2ppbp/p4qp1/2p5/P1B5/2p1BN2/1P1Q1PPP/2KR3R w - - 0 17"


def row(half=None, status=None, twin=True, yes=None, attacked=False, elo=2300):
    c = {"half": half, "status": status, "attacked": attacked, "fen": FEN, "move": "b2c3", "elo": elo, "twin": {"half": None, "status": None, "attacked": False} if twin is True else twin}
    return {**c, "second_engine": {"asked": True, "yes": yes}} if yes is not None else c


class HalfRightStudyTests(unittest.TestCase):
    def test_verdicts(self):
        s = W.summary([row("SQUARE", "NEEDED", yes=True)] * 30 + [row()] * 570)["SQUARE"]
        self.assertEqual((s["told"], s["use"], s["trust"], s["human"]), (30, "USEFUL", "TRUST", "HUMAN"))
        s = W.summary([row("SQUARE", "NEEDED", yes=False)] * 30 + [row()] * 570)
        self.assertEqual((s["SQUARE"]["trust"], s["PIECE"]["use"], s["PIECE"]["trust"]), ("NOT_TRUSTED", "RARE", "HOLD"))

    def test_equally_bad_moves_that_do_the_same_are_no_human_pattern(self):
        same = {"half": "PIECE", "status": "NEEDED", "attacked": False}
        s = W.summary([row("PIECE", "NEEDED", twin=same)] * 30 + [row()] * 570)["PIECE"]
        self.assertEqual((s["use"], s["human"]), ("USEFUL", "NOT_HUMAN"))

    def test_attacked_free_and_unclear_are_not_told(self):
        rows = [row("PIECE", "NEEDED", attacked=True)] * 50 + [row("SQUARE", "FREE")] * 50 + [row("PIECE", "UNCLEAR")] * 50 + [row()] * 450
        s = W.summary(rows)
        self.assertEqual((s["SQUARE"]["told"], s["PIECE"]["told"], s["PIECE"]["needed_but_attacked"], s["PIECE"]["use"]), (0, 0, 50, "RARE"))

    def test_small_samples_hold(self):
        s = W.summary([row("SQUARE", "NEEDED", yes=True)] * 399)["SQUARE"]
        self.assertEqual((s["use"], s["trust"], s["human"]), ("HOLD",) * 3)

    def test_bad(self):
        self.assertEqual(W.bad([100] * 3, [0, 10, 20]), [100, 90, 80])
        for best, own in (([100] * 3, [0, 10, 21]), ([401] * 3, [0] * 3), ([390] * 3, [300] * 3), ([100, None, 100], [0] * 3)):
            self.assertIsNone(W.bad(best, own))


if __name__ == "__main__":
    unittest.main()
