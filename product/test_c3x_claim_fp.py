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


class UnstatedMoveTests(unittest.TestCase):
    ITALIAN = "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3"

    def test_capture_that_needs_a_reply_is_not_refuted(self):
        self.assertEqual(reasons(self.ITALIAN, "Black takes the initiative and can answer Nxd4 later."), [])
        self.assertEqual(reasons(self.ITALIAN, "Bxf7+ is a capture for White."), [])

    def test_control_impossible_captures_stay_refuted(self):
        self.assertTrue(reasons(self.ITALIAN, "Black can answer Rxd4, which takes."))
        self.assertTrue(reasons(self.ITALIAN, "Nxd4 wins a pawn by a capture."))


class WrongMoveBindingTests(unittest.TestCase):
    ITALIAN = UnstatedMoveTests.ITALIAN

    def test_pronoun_capture_is_not_pinned_on_the_first_move(self):
        self.assertEqual(reasons(self.ITALIAN, "Nf6 hits e4, and if it takes on e4 there is d3."), [])

    def test_control_the_named_mover_is_still_judged(self):
        self.assertIn("NOT_A_CAPTURE", reasons(self.ITALIAN, "Nf6 takes on e4."))

    def test_capture_after_an_unnamed_recapture_is_unjudged(self):
        self.assertEqual(reasons(self.ITALIAN, "The queen takes it, and after Nxd4 it is level."), [])

    def test_file_claim_uses_the_move_next_to_it(self):
        fen = "4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1"
        self.assertEqual(reasons(fen, "Kd2 waits, whereas exd5 opens the e-file."), [])
        self.assertIn("FILE_STILL_HAS_PAWNS", reasons(fen, "Kd2 opens the e-file."))


class RookDevelopmentTests(unittest.TestCase):
    FEN = "r4rk1/pQp1qppp/3b1n2/2p5/8/2N1P3/PP3PPP/R1B2RK1 b - - 0 15"

    def test_back_rank_rook_move_is_unjudged(self):
        self.assertEqual(reasons(self.FEN, "Rfe8 develops."), [])

    def test_control_a_pawn_does_not_develop(self):
        self.assertIn("NOT_A_DEVELOPING_MOVE", reasons(self.FEN, "c4 develops."))


if __name__ == "__main__":
    unittest.main()
