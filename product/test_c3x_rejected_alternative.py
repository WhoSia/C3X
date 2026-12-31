import unittest

import chess

import c3x_idea_coverage as audit
import c3x_rejected_alternative as rejected

CASES = {c[0]: c for c in audit.CASES}


class RejectedAlternativeTests(unittest.TestCase):
    def test_e1_kd4_gives_up_the_opposition(self):
        board, move = audit._play(CASES["E1"][2], CASES["E1"][3])
        self.assertEqual(move.uci(), "e4d4")
        self.assertEqual(rejected.rejected_alternative_facts(board, move),
                         {"tag": "rejected_alternative_fact", "facts": ["opposition_given_up"]})

    def test_negative_control_keeps_the_opposition(self):
        # Opposed kings, an unrelated pawn move: the opposition is still there.
        board = chess.Board("8/8/4k3/8/4K3/P7/8/8 w - - 0 1")
        self.assertEqual(rejected.rejected_alternative_facts(board, board.parse_san("a4"))["facts"], [])

    def test_negative_controls_without_opposition(self):
        for case, san in (("E3", "d5"), ("T1", "Nxd5"), ("M3", "h3")):
            board, move = audit._play(CASES[case][2], CASES[case][3])
            self.assertEqual(board.san(move), san)
            self.assertEqual(rejected.rejected_alternative_facts(board, move)["facts"], [], case)
        board = chess.Board(chess.STARTING_FEN)
        self.assertEqual(rejected.rejected_alternative_facts(board, board.parse_san("e4"))["facts"], [])

    def test_every_e1_move_gives_up_the_opposition(self):
        board, _ = audit._play(CASES["E1"][2], CASES["E1"][3])
        self.assertEqual(sorted(board.san(m) for m in board.legal_moves), ["Kd3", "Kd4", "Kf3", "Kf4"])
        for move in board.legal_moves:
            self.assertEqual(rejected.rejected_alternative_facts(board, move)["facts"],
                             ["opposition_given_up"], board.san(move))


if __name__ == "__main__":
    unittest.main()
