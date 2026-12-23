import unittest

import why_strong_171 as S
from test_castling_why_strong import D4, ITEM, T, gap, world

JOB = {**{k: ITEM[k] for k in ("case", "group", "fen", "pair", "option")}, "said": ["THREATENS"], "threat": [T], "controls": {"WINS": None, "THREATENS": ["wPa2a3"]}}


def run(rule):
    make, patch = world(gap(rule))
    with patch:
        return S.run(make, JOB)


def rows(n=60, kept=50, fake=5, explains=True, better="a"):
    return [{"status": "SEPARATED", "better": better, "pair": ["a", "b"], "explains": explains, "said": list(S.KINDS), "placebo": ["NO_RESOLVED_EFFECT"],
             "holds": dict.fromkeys(S.KINDS, i < kept), "fakes": dict.fromkeys(S.KINDS, i < fake)} for i in range(n)]


class TransferTests(unittest.TestCase):
    def test_the_stored_threat_is_asked_not_a_new_one(self):
        r = run(lambda b, d: 0 if D4 in b or T in b else 100)
        self.assertEqual((r["explains"], r["holds"], r["fakes"]), (True, {"THREATENS": True}, {"THREATENS": False}))
        r = run(lambda b, d: 0 if D4 in b or "wPa2a3" in b else 100)
        self.assertEqual((r["holds"], r["fakes"]), ({"THREATENS": False}, {"THREATENS": True}))

    def test_a_move_that_no_longer_explains_is_recorded(self):
        self.assertFalse(run(lambda b, d: 100)["explains"])

    def verdict(self, *args, gate=True, **kw):
        return S.analyze(rows(*args, **kw), {"G1": {"pass": gate}}, 400)["kinds"]["WINS"]["status"]

    def test_verdicts(self):
        self.assertEqual(self.verdict(), "TRANSFERS")
        self.assertEqual(self.verdict(60, 10, 0), "ENGINE_BOUND")
        self.assertEqual(self.verdict(60, 50, 50), "ENGINE_BOUND")
        self.assertEqual(self.verdict(60, 33, 5), "PARTLY")
        for held in (self.verdict(gate=False), self.verdict(explains=False), self.verdict(better="b"), self.verdict(59)):
            self.assertEqual(held, "HOLD")


if __name__ == "__main__":
    unittest.main()
