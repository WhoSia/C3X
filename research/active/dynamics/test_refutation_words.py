import unittest

import refutation_words as W


def row(old=None, kind=None, fake=(), second=None, strong=None):
    return {"ask": {"old": old, "old_base": .02, "purpose": {"kind": kind}, "fake": [{"yes": f} for f in fake], "strong": strong}, "second": second}


class RefutationWordsTests(unittest.TestCase):
    def test_verdicts(self):
        good = [row(kind="THREAT", fake=[False], second={"asked": True, "yes": True}) for _ in range(60)] + [row(fake=[False, False]) for _ in range(20)]
        got = W.summary(good)
        self.assertEqual((got["use"], got["trust"], got["trust_takes"]), ("USEFUL", "TRUST", "HOLD"))
        # A test that passes for any forbidden move must not be trusted.
        got = W.summary([row(kind="THREAT", fake=[True], second={"asked": True, "yes": True}) for _ in range(80)])
        self.assertEqual(got["trust"], "NOT_TRUSTED")
        # Nor one that the second engine does not see.
        got = W.summary([row(kind="NEXT", fake=[False], second={"asked": True, "yes": i % 3 == 0}) for i in range(80)])
        self.assertEqual(got["trust"], "NOT_TRUSTED")
        self.assertEqual(W.summary(good[:50])["use"], "HOLD")

    def test_moves_with_a_word_already_do_not_count_as_new(self):
        got = W.summary([row(old="외통", kind="THREAT", fake=[False]) for _ in range(40)] + [row(fake=[False]) for _ in range(40)])
        self.assertEqual((got["silent"], got["new_among_silent"], got["use"]), (40, 0, "MARGINAL"))


if __name__ == "__main__":
    unittest.main()
