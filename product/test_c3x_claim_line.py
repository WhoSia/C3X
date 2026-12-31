"""Claims are judged at the ply their move extends; pins at the named square."""
import unittest
from unittest.mock import patch

import chess

import c3x_claim_guard as guard

# Stored sentences and positions from llm_reasons_20261228 / v2_20261230.
NXE6 = ("r6q/ppbk3p/4Rp2/3N4/1Ppn4/8/P2PQPPP/1R4K1 w - - 8 28",
        "Qg4 leaves the e6 rook to be taken by Nxe6.")
PIN = ("r2q4/ppp1kppQ/2nbpnp1/6B1/3PN3/3B4/PPP1KPP1/R7 b - - 4 13",
       "The passive Qf8 does nothing against White's attack on the pinned f6-knight.")
RELATIVE = "rnbqkb1r/ppp2ppp/4pn2/6B1/3P4/8/PPP1PPPP/RN1QKBNR b KQkq - 0 1"


def claims(fen, text):
    out = guard.guard_explanation({"fen": fen}, text)
    assert out["error"] is None, out["error"]
    return [c for s in out["sentences"] for c in s["claims"]]


def statuses(fen, text, kind):
    return [(c["status"], c["reason"]) for c in claims(fen, text) if c["kind"] == kind]


class PlyBindingTests(unittest.TestCase):
    def test_capture_is_judged_after_the_first_move(self):
        self.assertEqual(statuses(*NXE6, "capture"), [("SUPPORTED", None)])

    def test_negative_control_fixed_root_board_refutes_it(self):
        with patch.object(guard, "bind", lambda s, root, p: []):
            # Black could still play Nxe6 after a move, so it is unjudged, not supported.
            self.assertEqual(statuses(*NXE6, "capture"), [("UNVERIFIABLE", "PLY_UNBOUND")])

    def test_contrast_word_returns_to_the_root(self):
        text = "Nf3 develops the knight, whereas e4 takes space and Nc6 develops."
        rows = guard.bind(text, chess.Board(), guard._TOKEN_RE)
        self.assertEqual([r["board"].fullmove_number for r in rows], [1, 1, 1])
        self.assertEqual([r["board"].turn for r in rows], [True, True, False])

    def test_invented_first_move_is_still_refuted(self):
        self.assertEqual(statuses(chess.STARTING_FEN, "Bxf7+ wins at once.", "capture"),
                         [("REFUTED", "MOVE_NOT_LEGAL_OR_UNRESOLVED")])

    def test_move_that_fits_no_ply_is_not_called_false(self):
        got = statuses(chess.STARTING_FEN, "e4 then Bxf7+ follows.", "capture")
        self.assertEqual(got, [("UNVERIFIABLE", "PLY_UNBOUND")])


class PinTests(unittest.TestCase):
    def test_square_is_read_next_to_the_pin_word(self):
        pins = [c for c in claims(*PIN) if c["kind"] == "pin"]
        self.assertEqual(pins[0]["expected"]["square"], "f6")

    def test_stored_false_refutation_is_now_supported(self):
        self.assertEqual(statuses(*PIN, "pin"), [("SUPPORTED", None)])

    def test_relative_pin_is_not_called_false(self):
        got = statuses(RELATIVE, "The f6-knight is pinned.", "pin")
        self.assertEqual(got, [("UNVERIFIABLE", "RELATIVE_PIN")])

    def test_negative_control_unpinned_piece_is_refuted(self):
        got = statuses(chess.STARTING_FEN, "The pinned g1-knight is stuck.", "pin")
        self.assertEqual(got, [("REFUTED", "PIN_MISMATCH")])


if __name__ == "__main__":
    unittest.main()
