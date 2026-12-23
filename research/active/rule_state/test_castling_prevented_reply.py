import unittest

import prevented_reply as P

OK = {"engine": {"pass": True}, "repeat": {"pass": True}}


def rows(explained=.8, other=.2, n=60, fake=("STILL_GOOD", "STILL_GOOD")):
    make = lambda g, share: [{"group": g, "source": 1, "fate": "GONE" if i < share * n else "STILL_GOOD", **({"random": list(fake)} if g == "EXPLAINED" else {})} for i in range(n)]
    return make("EXPLAINED", explained) + make("OTHER", other)


class PreventedReplyTests(unittest.TestCase):
    def verdict(self, gates=OK, **k):
        r = P.analyze(rows(**k), gates, 400)
        return r["P"]["status"], r["A"]["status"]

    def test_verdicts(self):
        self.assertEqual(self.verdict(), ("PREVENTION", "MOSTLY"))
        self.assertEqual(self.verdict(explained=.2, other=.5), ("NO_LINK", "MINORITY"))
        self.assertEqual(self.verdict(explained=.5, other=.45), ("INCONCLUSIVE", "ABOUT_HALF"))

    def test_holds(self):
        self.assertEqual(self.verdict(n=30), ("HOLD", "HOLD"))
        self.assertEqual(self.verdict(gates={**OK, "repeat": {"pass": False}}), ("HOLD", "HOLD"))

    def test_a_measure_that_prevents_random_moves_too_holds(self):
        self.assertEqual(self.verdict(fake=("GONE", "STILL_GOOD")), ("HOLD", "HOLD"))
        # Bad after both moves is no prevention.
        self.assertEqual(self.verdict(fake=("ANSWERED", "ANSWERED"))[0], "PREVENTION")


if __name__ == "__main__":
    unittest.main()
