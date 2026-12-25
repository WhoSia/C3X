import unittest

import only_reply_endgame as E


def answer(results, legal=None):
    moves = [{"uci": u, "result_for_mover": r} for u, r in results.items()]
    return {"status": "ok", "source": "tablebase", "legal_moves": len(moves) if legal is None else legal, "moves": moves}


class Verdict(unittest.TestCase):
    def test_only_winning_reply_agrees(self):
        self.assertEqual(E.verdict(answer({"a": "win", "b": "draw", "c": "loss"}), "a"), "AGREE")

    def test_other_wins_too(self):
        self.assertEqual(E.verdict(answer({"a": "win", "b": "win", "c": "draw"}), "a"), "OTHERS")

    def test_named_reply_not_best(self):
        self.assertEqual(E.verdict(answer({"a": "draw", "b": "win"}), "a"), "WORSE")

    def test_all_lose_is_no_contrast(self):
        self.assertEqual(E.verdict(answer({"a": "loss", "b": "loss"}), "a"), "NO_CONTRAST")

    def test_cursed_win_counts_as_draw(self):
        self.assertEqual(E.verdict(answer({"a": "draw", "b": "cursed-win", "c": "loss"}), "a"), "OTHERS")
        self.assertEqual(E.verdict(answer({"a": "blessed-loss", "b": "loss"}), "a"), "AGREE")

    def test_unknown_or_missing_holds(self):
        self.assertEqual(E.verdict(answer({"a": "maybe-win", "b": "draw"}), "a"), "HOLD")
        self.assertEqual(E.verdict(answer({"a": "win", "b": "draw"}, legal=3), "a"), "HOLD")
        self.assertEqual(E.verdict(answer({"a": "win"}), "z"), "HOLD")
        self.assertEqual(E.verdict({"status": "ok", "source": "cloud-eval"}, "a"), "HOLD")
        self.assertEqual(E.verdict(None, "a"), "HOLD")


class Reaches(unittest.TestCase):
    def test_no_captures_never_reaches(self):
        self.assertFalse(E.reaches(["g1f3", "g8f6", "f3g1", "f6g8"] * 5))

    def test_last_position_is_not_a_candidate(self):
        # Knights shuffle, so men never drop: the check only looks at counts.
        moves = ["g1f3", "g8f6", "f3g1", "f6g8"] * 4
        self.assertFalse(E.reaches(moves[:13]))


class Judge(unittest.TestCase):
    def test_rules(self):
        rows = [{"fen": "8/8/8/8/8/8/8/K6k w - - 0 1", "move": "a1a2", "reply": "h1h2"}] * 3
        fen = E.after(rows[0]).fen()
        got = E.judge([dict(r) for r in rows], {fen: answer({"h1h2": "draw", "h1g2": "draw"})})
        self.assertEqual((got["NO_CONTRAST"], got["comparable"], got["verdict"]), (3, 0, "HOLD"))


if __name__ == "__main__":
    unittest.main()
