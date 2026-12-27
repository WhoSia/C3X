import unittest

import chess
import numpy as np

import bishop_pair_men as P

TWO = "4k3/3p2pp/8/8/8/5B2/3P2PP/2B1K3 w - - 0 30"
APART = "4k3/3p2pp/8/8/8/5N2/3P2PP/2B1K3 w - - 0 30"
ALIKE = "4k3/3p2pp/8/8/8/4N3/3P2PP/2B1K3 w - - 0 30"


def rows(pair=(30, 20, 10), apart=15, alike=0, search=(30, 20, 10), n=300, spread=5, engines=("sf16", "sf171")):
    rng = np.random.default_rng(3)
    v, out = (lambda m: float(m + rng.normal(0, spread))), []
    for i, b in enumerate(P.BANDS):
        out += [{"kind": "PAIR", "band": b, "cp": v(pair[i]), "search": {e: {"cp": v(search[i])} for e in engines}} for _ in range(n)]
        out += [{"kind": k, "band": b, "cp": v(m)} for k, m in (("APART", apart), ("ALIKE", alike)) for _ in range(n)]
    return out


class BishopPairMenTests(unittest.TestCase):
    def test_kinds_and_only_two_squares_change(self):
        for fen, kind in ((TWO, "PAIR"), (APART, "APART"), (ALIKE, "ALIKE")):
            got = P.cases(chess.Board(fen), "k")
            self.assertEqual(list(got), [kind])
            c, real = got[kind], chess.Board(fen)
            boards = [chess.Board(f) for f in c["fens"]]
            x, y = map(chess.parse_square, (c["x"], c["y"]))
            self.assertEqual(["".join(b.piece_at(s).symbol() for s in (x, y)) for b in boards], ["BB", "BN", "NB", "NN"])
            self.assertIn(real.board_fen(), [b.board_fen() for b in boards])
            for b in boards:
                b.remove_piece_at(x); b.remove_piece_at(y)
            self.assertEqual(len({b.board_fen() for b in boards}), 1)
            self.assertEqual((c["band"], c["owner_moves"]), ("FEW", True))

    def test_refusals(self):
        # two bishops of one colour are no pair; a swapped knight on f6 would give check
        self.assertEqual(P.cases(chess.Board("4k3/3p2pp/8/8/8/4B3/3P2PP/2B1K3 w - - 0 30"), "k"), {})
        self.assertEqual(P.cases(chess.Board("4k3/6pp/5B2/8/8/3B4/3P2PP/4K3 w - - 0 30"), "k"), {})
        self.assertEqual([P.band(n) for n in (16, 17, 24, 25)], ["FEW", "MID", "MID", "MANY"])
        self.assertTrue(P.one_sided(chess.Board(TWO)))
        self.assertFalse(P.one_sided(chess.Board(APART)))
        self.assertFalse(P.one_sided(chess.Board()))

    def run_(self, first, second=None, gate=True):
        r = P.analyze({"1": first, "2": second or first}, {"g": {"pass": gate}}, 300)
        return list(r["verdict"].values()), r["grows"], list(r["told"].values())

    def test_verdicts(self):
        self.assertEqual(self.run_(rows()), (["SHOWN"] * 3, "GROWS", [True] * 3))
        self.assertEqual(self.run_(rows((30, 20, 0), search=(30, 20, 0))), (["SHOWN", "SHOWN", "NEGLIGIBLE"], "GROWS", [True, True, False]))
        # any two bishops do it, whatever their colour: not the pair
        self.assertEqual(self.run_(rows(alike=15))[0], ["NOT_SHOWN"] * 3)
        # one cohort only; flat; the search does not follow
        self.assertEqual(self.run_(rows(), rows((-30, -20, -10)))[0], ["NOT_SHOWN"] * 3)
        self.assertEqual(self.run_(rows((20, 20, 20)))[1], "NOT_SHOWN")
        self.assertEqual(self.run_(rows(search=(30, 0, 10)))[2], [True, False, True])
        self.assertEqual(self.run_(rows(n=199))[0], ["HOLD"] * 3)
        self.assertEqual(self.run_(rows(engines=("sf16",)))[2], ["HOLD"] * 3)
        self.assertEqual(self.run_(rows(), gate=False), (["HOLD"] * 3, "HOLD", ["HOLD"] * 3))


if __name__ == "__main__":
    unittest.main()
