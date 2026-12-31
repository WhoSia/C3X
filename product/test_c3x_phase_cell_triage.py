import unittest

import chess
import c3x_phase_cell_triage as triage


def rival(fen, san, concept):
    board = chess.Board(fen)
    return triage.rivals(board, board.parse_san(san), concept)


M3 = "3r2k1/pp3ppp/4p3/8/8/2N5/PP3PPP/3R2K1 w - - 0 1"


class TriageTests(unittest.TestCase):
    def test_frozen_cells_and_preregistered_verdicts(self):
        rows = triage.triage()
        self.assertEqual({tuple(r["cell"]) for r in rows}, set(triage.PREDICTED))
        for row in rows:
            self.assertEqual(row["verdict"], row["predicted"], row["cell"])
        self.assertEqual(sum(r["verdict"] == "fact too narrow" for r in rows), 3)

    def test_each_rival_has_a_positive_and_a_negative_control(self):
        pairs = (
            ("6k1/1p6/8/8/8/8/8/2R1K3 w - - 0 1", "Rc7", "k7/1p6/8/8/8/8/8/2R1K3 w - - 0 1", "Rc7", "weakness_exploitation"),
            (M3, "a3", M3, "Rd2", "pawn_structure"),
            (M3, "h3", M3, "b3", "king_safety"),
            ("8/8/8/4k3/8/3K4/8/8 w - - 0 1", "Ke3", "8/8/8/4k3/8/3K4/8/8 w - - 0 1", "Kd2", "opposition"),
            ("4k3/8/8/3p4/8/8/8/4K3 w - - 0 1", "Ke2", "4k3/8/8/3p4/8/8/8/R3K3 w - - 0 1", "Ra2", "king_activity"),
            ("4k3/8/8/8/3P4/8/8/4K3 w - - 0 1", "d5", "4k3/4p3/8/8/3P4/8/8/4K3 w - - 0 1", "d5", "promotion_race"),
        )
        for pos_fen, pos_san, neg_fen, neg_san, concept in pairs:
            self.assertTrue(rival(pos_fen, pos_san, concept), concept)
            self.assertEqual(rival(neg_fen, neg_san, concept), [], concept)

    def test_hangs_caveat_is_not_a_rival_fact(self):
        board = chess.Board("6k1/1p6/8/8/8/8/8/2R1K3 w - - 0 1")
        move = board.parse_san("Rc7")
        after = board.copy()
        after.push(move)
        self.assertEqual(triage.rivals(board, move, "weakness_exploitation"), ["attacks_undefended_pawn"])
        self.assertFalse(triage._hangs(after, move.to_square, chess.WHITE))
        self.assertEqual(rival(M3, "h3", "unknown_concept"), [])


if __name__ == "__main__":
    unittest.main()
