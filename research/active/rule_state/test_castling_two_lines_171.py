import contextlib
import unittest
from unittest import mock

import two_lines as T
import two_lines_171 as S

GATES = {"g": {"pass": True}}


def rows(ban, two, n=160):
    """ban, two: i -> (SF16 names it, 17.1 names it)."""
    word = lambda x: "EXPLAINS" if x else "NO"
    return [{"status": "SEPARATED", "same": True, "options": [{"kind": "REPLY", "sf16": {"BAN": word(ban(i)[0]), "TWO": word(two(i)[0])}, "BAN": {"status": word(ban(i)[1])}, "TWO": {"status": word(two(i)[1])}}]} for i in range(n)]


class CarryTests(unittest.TestCase):
    def verdict(self, *a, **k):
        return S.analyze(rows(*a, **k), GATES, 300)["D"]["status"]

    def test_verdicts(self):
        good, poor = (lambda i: (i % 2 == 0, i % 2 == 0)), (lambda i: (i % 2 == 0, i % 4 < 2))
        self.assertEqual(self.verdict(good, poor), "BAN_CARRIES")
        self.assertEqual(self.verdict(poor, good), "TWO_CARRIES")
        self.assertEqual(self.verdict(good, good), "EQUAL")
        self.assertEqual(self.verdict(good, good, n=90), "HOLD")
        self.assertEqual(self.verdict(good, lambda i: (i % 8 == 0, True)), "HOLD")
        self.assertEqual(S.analyze(rows(good, poor), {"g": {"pass": False}}, 50)["D"]["status"], "HOLD")

    def test_agreement_by_chance_is_told_apart(self):
        x = S.analyze(rows(lambda i: (i % 2 == 0, i % 2 == 0), lambda i: (i % 2 == 0, i % 4 < 2)), GATES, 50)["rules"]
        self.assertEqual((x["BAN"]["J"]["mean"], x["BAN"]["kept"]["mean"]), (1, 1))
        self.assertAlmostEqual(x["TWO"]["J"]["mean"], x["TWO"]["J_if_dealt"], delta=.03)

    def test_other_preference_gets_no_verdict(self):
        item = {"case": "k", "group": "ERROR", "fen": "f", "pair": ["a", "b"], "options": [1], "lines": []}
        for own in ({"status": "NOISE"}, {"status": "SEPARATED", "pair": ["b", "a"]}):
            with mock.patch.object(T, "separated", return_value=own):
                row = S.run(contextlib.nullcontext, item)
            self.assertEqual((row["options"], row["same"]), ([], False))


if __name__ == "__main__":
    unittest.main()
