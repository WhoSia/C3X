import unittest

import right_idea as I


def row(idea, twin):
    return {"idea": idea, "twin": {"idea": twin}}


class RightIdeaTests(unittest.TestCase):
    def test_the_best_reply_must_hold_and_one_more(self):
        self.assertTrue(I.right_idea([True, True, False]))
        self.assertTrue(I.right_idea([True]))
        self.assertFalse(I.right_idea([True, False, False]))
        self.assertFalse(I.right_idea([False, True, True]))
        self.assertFalse(I.right_idea([]))

    def test_an_illegal_or_still_bad_move_does_not_hold(self):
        self.assertFalse(I.holds(100, None))
        self.assertFalse(I.holds(100, 26))
        self.assertTrue(I.holds(100, 25))
        self.assertTrue(I.holds(50, 15))

    def test_verdicts_and_the_twin_as_control(self):
        human = [row(i < 60, i < 20) for i in range(300)]
        same = [row(i < 60, i < 60) for i in range(300)]
        self.assertEqual(I.summary(human, 400)["human"], "HUMAN")
        self.assertEqual(I.summary(same, 400)["human"], "NOT_HUMAN")
        self.assertEqual(I.summary(human, 400)["often"], "FREQUENT")
        self.assertEqual(I.summary(human[:100], 400)["human"], "HOLD")


if __name__ == "__main__":
    unittest.main()
