import unittest

import better_move_truth as T


def row(told, first, true=("bKe5d5",)):
    reasons = [{"codes": [c]} for c in dict.fromkeys(x for x in (told, first) if x)]
    card = {"status": "EXPLAINED", "reasons": reasons, "reason": {"codes": [told]}} if told else {"status": "NO_REPLY_FOUND"}
    return {"status": "USED", "card": card, "first": ["bKe5d5"] if first else ["bKe5e4"], "true": list(true), "replies": 6}


class TruthTests(unittest.TestCase):
    def test_verdicts(self):
        good = [row("bKe5d5", None) for _ in range(60)]
        self.assertEqual((T.summary(good, 200)["precision"], T.summary(good, 200)["search"]), ("TRUE", "BETTER"))
        same = [row("bKe5d5", "bKe5d5") for _ in range(60)]
        self.assertEqual(T.summary(same, 200)["search"], "NOT_BETTER")
        wrong = [row("bKe5e6", None) for _ in range(60)]
        self.assertEqual(T.summary(wrong, 200)["precision"], "FALSE")
        self.assertEqual(T.summary(good[:20], 200)["precision"], "HOLD")

    def test_silence_is_not_found(self):
        self.assertEqual(T.summary([row(None, None)] * 50, 50)["found"], 0)


if __name__ == "__main__":
    unittest.main()
