import unittest

import reply_words as W


def row(old=None, kind=None, fake=(), second=None):
    return {"ask": {"old": old, "purpose": {"kind": kind}, "fake": [{"yes": f} for f in fake]}, "second": second}


class ReplyWordsTests(unittest.TestCase):
    def test_verdicts(self):
        yes = {"asked": True, "yes": True}
        got = W.summary([row(kind="THREAT", fake=[False], second=yes) for _ in range(70)] + [row(fake=[False]) for _ in range(30)])
        self.assertEqual((got["use"], got["trust"]), ("USEFUL", "TRUST"))
        got = W.summary([row(kind="THREAT", fake=[i % 3 == 0], second=yes) for i in range(100)])
        self.assertEqual(got["trust"], "NOT_TRUSTED")
        self.assertEqual(W.summary([row(kind="THREAT", fake=[False], second=yes)] * 59)["use"], "HOLD")

    def test_a_kept_pawn_is_not_told(self):
        got = W.summary([row(kind="TAKES", fake=[False]) for _ in range(80)])
        self.assertEqual((got["new"], got["use"]), (0, "MARGINAL"))


if __name__ == "__main__":
    unittest.main()
