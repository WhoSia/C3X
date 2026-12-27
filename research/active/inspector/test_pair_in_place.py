import unittest

import numpy as np

import pair_in_place as Q


def rows(apart=60, alike=0, n=800, spread=20):
    rng = np.random.default_rng(5)
    return [{"band": b, "kind": k, "search": {e: float(m + rng.normal(0, spread)) for e in ("sf16", "sf171")}} for b in Q.BANDS for k, m in (("APART", apart), ("ALIKE", alike)) for _ in range(n)]


class PairInPlaceTests(unittest.TestCase):
    def verdict(self, r, gate=True):
        x = Q.analyze(r, {"g": gate}, 300)["FEW"]
        return x["place"], x["colour"]

    def test_verdicts(self):
        self.assertEqual(self.verdict(rows()), ("PLACE", "COLOUR"))
        # as many hits without a pair: the check does not speak about the pair
        self.assertEqual(self.verdict(rows(60, 60)), ("NOT_PLACE", "NO_COLOUR"))
        self.assertEqual(self.verdict(rows(40, 25)), ("NOT_PLACE", "COLOUR"))
        self.assertEqual(self.verdict(rows(0, 0, spread=200))[1], "OPEN")
        self.assertEqual(self.verdict(rows(n=499)), ("HOLD", "HOLD"))
        self.assertEqual(self.verdict(rows(), False), ("HOLD", "HOLD"))

    def test_mates_are_left_out_of_both_engines(self):
        r = rows()
        r[0]["search"]["sf171"] = None
        self.assertEqual(Q.analyze(r, {"g": True}, 50)["FEW"]["cases"], [799, 800])


if __name__ == "__main__":
    unittest.main()
