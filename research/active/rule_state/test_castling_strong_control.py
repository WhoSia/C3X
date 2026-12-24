import unittest

import chess

import strong_control as S


def option(named, strong, matched=True):
    say = lambda x: {"status": "EXPLAINS" if x else "NO_RESOLVED_EFFECT"}
    return {"named": say(named), "strong": say(strong), "matched": matched}


class StrongControlTests(unittest.TestCase):
    def rows(self, named, strong, n=200):
        return [{"options": {"REPLY": option(i < named, i < strong)}} for i in range(n)]

    def table(self, *a):
        return S.summary(self.rows(*a), lambda k, o: o["matched"], draws=400)

    def test_verdicts(self):
        self.assertEqual(S.verdict(self.table(80, 6)), "SPECIFIC")
        self.assertEqual(S.verdict(self.table(80, 80)), "NOT_SPECIFIC")
        self.assertEqual(S.verdict(self.table(20, 10)), "UNCLEAR")
        self.assertEqual(S.verdict(self.table(20, 0, 40)), "HOLD")

    def test_skipped_and_unmatched_do_not_count(self):
        rows = [{"options": {"REPLY": {"skipped": "SAME_MOVE"}, "FOLLOW_UP": option(True, False, False)}}]
        self.assertEqual(S.summary(rows, lambda k, o: o["matched"])["options"], 0)
        self.assertEqual(S.summary(rows, lambda k, o: True, draws=10)["named"], 1)

    def test_a_control_must_be_playable_at_the_place(self):
        b = S.after(chess.STARTING_FEN, ["e2e4"])
        self.assertTrue(S.playable(b, ["bNg8f6"]))
        self.assertFalse(S.playable(b, ["bNf6e4"]))


if __name__ == "__main__":
    unittest.main()
