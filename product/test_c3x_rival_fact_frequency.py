import collections
import unittest

import chess

import c3x_idea_coverage as audit
import c3x_rival_fact_frequency as freq

CASES = {c[0]: c for c in audit.CASES}


class RivalFactFrequencyTests(unittest.TestCase):
    def test_every_stored_move_is_legal_and_counted(self):
        moves = freq.positions()
        self.assertEqual(len(moves), 357)
        self.assertEqual(collections.Counter(m[0] for m in moves),
                         {"refutation_words": 120, "only_reply_endgame": 37,
                          "critical200_best": 100, "critical200_bad": 100})
        for sample, fen, uci in moves:
            board = chess.Board(fen)
            self.assertTrue(board.is_valid(), fen)
            self.assertIn(chess.Move.from_uci(uci), board.legal_moves, (sample, fen, uci))

    def test_positive_controls_for_each_fact(self):
        for case, san, fact in (("M3", "h3", "king_flight_squares_increased"),
                                ("M1", "Rc7", "attacks_undefended_pawn"),
                                ("E2", "a8=Q+", "promotion_race")):
            board, move = audit._play(CASES[case][2], CASES[case][3])
            self.assertEqual(board.san(move), san)
            self.assertTrue(freq.move_facts(board, move)[fact], fact)
        board = chess.Board("8/8/5p2/5Bp1/5kP1/3n4/6K1/8 b - - 5 63")
        self.assertTrue(freq.move_facts(board, chess.Move.from_uci("d3e5"))["attacks_backward_pawn"])

    def test_quiet_move_has_no_fact_and_a_hang_has_its_drop(self):
        board = chess.Board(chess.STARTING_FEN)
        quiet = freq.move_facts(board, board.parse_san("a3"))
        self.assertEqual([k for k, v in quiet.items() if v is True], [])
        board, move = audit._play(CASES["M1"][2], CASES["M1"][3])
        hang = freq.move_facts(board, move)
        self.assertTrue(hang["blunder_hangs"])
        self.assertTrue(hang["activity_or_weakness"])
        self.assertEqual(hang["hang_drop_cp"], -500)


if __name__ == "__main__":
    unittest.main()
