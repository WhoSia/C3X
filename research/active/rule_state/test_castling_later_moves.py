import unittest

import chess

import c3x_reason_check as R
import later_moves as L

FEN = "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3"
LINES = [["g8f6", "d2d3", "f8c5", "e1g1", "e8g8", "c2c3", "d7d6"], ["f7f6", "d2d4", "e5d4", "f3d4", "f8c5", "d4c6"]]


def rows(n=50, named=20, control=0, exact=True, source=1):
    s = lambda ok: {"status": "EXPLAINS" if ok else "CONTRIBUTES", "kept": 0}
    return [{"options": [{"kind": "LATER_REPLY", "ply": 3, **s(i < named), "exact": exact, "control": {**s(i < control), "exact": False}}]} for i in range(n)]


class LaterTests(unittest.TestCase):
    def test_moves_of_the_right_side_at_the_right_place(self):
        got = {k: (v["san"], v["side"]) for k, v in R.later(chess.Board(FEN), *LINES).items()}
        self.assertEqual(got, {("LATER_REPLY", 3): ("Nxd4", "white"), ("LATER_REPLY", 5): ("Nxc6", "white"), ("LATER_FOLLOW", 4): ("O-O", "black"), ("LATER_FOLLOW", 6): ("d6", "black")})
        with self.assertRaisesRegex(ValueError, "ILLEGAL"):
            R.later(chess.Board(FEN), ["e2e4"], [])

    def test_tried_moves_are_skipped_and_controls_differ(self):
        tried = [["wNf3d4"]]
        got = L.options(FEN, LINES, tried, "k")
        self.assertEqual([(f, p) for f, p, _, _ in got], [("LATER_REPLY", 5), ("LATER_FOLLOW", 4), ("LATER_FOLLOW", 6)])
        for _, _, moves, control in got:
            self.assertNotEqual(moves, control)
            self.assertNotIn(control, tried)
            self.assertEqual(moves[0][0], control[0][0])

    def verdict(self, middle, exact, gates=None):
        r = L.analyze(middle, exact, gates or {"engine": {"pass": True}}, 400)
        return r["A"]["status"], r["S"]["pass"], r["T"]["status"], r["offer"]

    def test_offer_needs_all_three(self):
        good = rows(30, 15)
        self.assertEqual(self.verdict(rows(), good), ("ADDS", True, "PASS", True))
        self.assertEqual(self.verdict(rows(), rows(30, 15, exact=False)), ("ADDS", True, "FAIL", False))
        self.assertEqual(self.verdict(rows(), rows(30, 5)), ("ADDS", True, "HOLD", False))
        self.assertEqual(self.verdict(rows(named=0), good), ("CLOSED", True, "PASS", False))
        self.assertEqual(self.verdict(rows(named=20, control=20), good)[1:], (False, "PASS", False))
        self.assertEqual(self.verdict(rows(), good, {"engine": {"pass": False}})[0], "HOLD")


if __name__ == "__main__":
    unittest.main()
