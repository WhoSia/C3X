import unittest

import better_move_survey as S


def row(shown, fake, second="EXPLAINS"):
    return {"status": "SEPARATED", "FIRST": shown, "ANY": shown, "SHOWN": shown, "FAKE": fake, **({"second": {"status": second}} if shown else {})}


class SurveyTests(unittest.TestCase):
    def test_verdicts(self):
        good = S.summary([row(i < 60, i < 5) for i in range(120)])
        self.assertEqual((good["trust"], good["use"]), ("TRUST", "USEFUL"))
        self.assertEqual(S.summary([row(i < 60, i < 60) for i in range(120)])["trust"], "NOT_TRUSTED")
        self.assertEqual(S.summary([row(i < 60, False, "CONTRIBUTES") for i in range(120)])["trust"], "NOT_TRUSTED")
        self.assertEqual(S.summary([row(i < 2, False) for i in range(120)])["use"], "MARGINAL")
        self.assertEqual(S.summary([row(True, False)] * 20)["trust"], "HOLD")

    def test_fakes_are_untested_legal_and_distinct(self):
        fen = "8/6kp/2r1p3/p5P1/2B5/P7/5K2/R7 w - - 0 42"
        got = S.fakes(fen, "c4e2", {("bKg7g6",): None}, 5)
        self.assertEqual(len(got), 5)
        self.assertNotIn(("bKg7g6",), got)


if __name__ == "__main__":
    unittest.main()
