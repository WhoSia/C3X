"""Guard false positives found by reading the 172 stored replay sentences."""
import unittest

import c3x_claim_guard as guard

OPEN = "r1bqkbnr/pp3ppp/2n5/1Bpp4/8/3P4/PPP2PPP/RNBQK1NR w KQkq - 2 6"


def reasons(fen, text):
    out = guard.guard_explanation({"fen": fen}, text)
    assert out["error"] is None, out["error"]
    return [c["reason"] for s in out["sentences"] for c in s["claims"] if c["status"] == "REFUTED"]


class TakesIdiomTests(unittest.TestCase):
    def test_idioms_are_not_capture_claims(self):
        for text in ("Ne2 lets Black take over, so Black takes the initiative.",
                     "Qe2 takes the queen off d1.", "d4 takes the center.",
                     "Ne2 takes the e4 retreat square from Black."):
            self.assertEqual(reasons(OPEN, text), [], text)

    def test_control_a_real_takes_claim_is_still_judged(self):
        self.assertIn("NOT_A_CAPTURE", reasons(OPEN, "Ne2 takes the pawn."))
        self.assertIn("NOT_A_CAPTURE", reasons(OPEN, "Ne2 takes the knight off the board."))


if __name__ == "__main__":
    unittest.main()
