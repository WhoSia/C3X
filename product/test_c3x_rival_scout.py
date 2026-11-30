import unittest
import chess

from c3x_rival_scout import SCHEMA, select_distinct_rival
from test_c3x_explain_two_moves import SimulatedEngine


class IncompleteEngine:
    def analyse(self, *args, **kwargs):
        return []


class RivalScoutTests(unittest.TestCase):
    def test_returns_first_ranked_legal_move_distinct_from_played(self):
        board = chess.Board()
        engine = SimulatedEngine()
        result = select_distinct_rival(board, "a2a3", engine)
        self.assertEqual(result["schema"], SCHEMA)
        self.assertEqual(result["played_san"], "a3")
        self.assertEqual(result["rival"]["uci"], "a2a4")
        self.assertEqual(result["rival"]["rank"], 2)
        self.assertEqual(result["score_perspective"], "SIDE_TO_MOVE")
        self.assertTrue(result["not_global_best_proof"])
        self.assertTrue(result["not_independent_referee"])

    def test_played_move_outside_scout_top_three_uses_rank_one(self):
        result = select_distinct_rival(chess.Board(), "e2e4", SimulatedEngine())
        self.assertEqual(result["rival"]["rank"], 1)

    def test_illegal_or_terminal_input_rejected(self):
        board = chess.Board()
        with self.assertRaisesRegex(ValueError, "NOT_LEGAL"):
            select_distinct_rival(board, "e2e5", SimulatedEngine())
        terminal = chess.Board("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1")
        with self.assertRaisesRegex(ValueError, "TERMINAL"):
            select_distinct_rival(terminal, "h8g8", SimulatedEngine())

    def test_incomplete_multipv_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "MULTIPV_INCOMPLETE"):
            select_distinct_rival(chess.Board(), "e2e4", IncompleteEngine())


if __name__ == "__main__":
    unittest.main()
