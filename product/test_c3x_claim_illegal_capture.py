"""An impossible capture asserted as the next move in a line is refuted.

Positions: stored replay sentences (llm_reasons_v2 critical200-070, llm_reasons
critical200-024) and two hand-made rook positions for the negative controls.
"""
import unittest
from unittest import mock

import c3x_claim_guard as guard

PIN_ROOT = "3r1k1r/p4ppp/8/R2Bp3/4b3/4PN2/3K1PPP/7R w - - 3 20"
STORED = ("Ke2 leaves the h1 rook and g2 pawn where they are while the d5 bishop stays tied up, "
          "so Black grabs the pawn with Bxg2 hitting rook and knight, whereas Rd1 reinforces "
          "the d-file and gets the rook off the long diagonal.")
THREAT_ROOT = "3r1rk1/pp4p1/4p2p/2ppq3/4p3/1PP2P2/PKP1Q1P1/3R3R b - - 0 21"
BLOCKED = "4k3/8/8/rP1P4/8/8/4K3/8 w - - 0 1"
TWO_ROOKS = "4k3/8/8/r2P3r/8/8/4K3/8 w - - 0 1"


def reasons(fen, text):
    out = guard.guard_explanation({"fen": fen}, text)
    return out["sentences"][0]["verdict"], [c["reason"] for c in out["sentences"][0]["claims"]]


class IllegalCaptureTest(unittest.TestCase):
    def test_stored_invented_capture_is_refuted(self):
        verdict, why = reasons(PIN_ROOT, STORED)
        self.assertEqual(verdict, "REFUTED")
        self.assertIn("ILLEGAL_CAPTURE_IN_LINE", why)

    def test_control_without_the_rule_it_is_only_unverifiable(self):
        with mock.patch.object(guard, "impossible_capture", return_value=False):
            self.assertEqual(reasons(PIN_ROOT, STORED)[0], "UNVERIFIABLE")

    def test_blocked_rook_capture_is_refuted(self):
        self.assertEqual(reasons(BLOCKED, "Kf2 lets Black play Rxd5.")[0], "REFUTED")

    def test_ambiguous_but_legal_capture_is_not_refuted(self):
        self.assertEqual(reasons(TWO_ROOKS, "Kf2 lets Black play Rxd5.")[0], "UNVERIFIABLE")

    def test_same_side_threat_is_not_refuted(self):
        text = "d4 attacks c3, threatening dxc3+."
        self.assertEqual(reasons(THREAT_ROOT, text)[0], "UNVERIFIABLE")

    def test_after_a_contrast_word_the_line_is_not_assumed(self):
        text = "Ke2 waits, whereas Bxg2 takes a pawn."
        self.assertNotIn("ILLEGAL_CAPTURE_IN_LINE", reasons(PIN_ROOT, text)[1])


if __name__ == "__main__":
    unittest.main()
