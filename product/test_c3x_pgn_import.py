import unittest
import chess

from c3x_pgn_import import SCHEMA, parse_pgn_text


GAME = '''[Event "PGN import test"]
[Site "Local"]
[Date "2026.12.01"]
[Round "1"]
[White "White"]
[Black "Black"]
[Result "*"]

1. e4 e5 2. Nf3 Nc6 *
'''


class PGNImportTests(unittest.TestCase):
    def test_single_mainline_positions_preserve_history(self):
        result = parse_pgn_text(GAME)
        self.assertEqual(result["schema"], SCHEMA)
        self.assertEqual(result["ply_count"], 4)
        self.assertEqual(result["headers"]["White"], "White")
        first, second, third, fourth = result["positions"]
        self.assertEqual(first["played_san"], "e4")
        self.assertEqual(first["history_uci"], [])
        self.assertEqual(first["fen_before"], chess.STARTING_FEN)
        self.assertEqual(second["display_label"], "1... e5")
        self.assertEqual(second["history_uci"], ["e2e4"])
        self.assertEqual(third["history_uci"], ["e2e4", "e7e5"])
        self.assertEqual(fourth["played_san"], "Nc6")
        self.assertEqual(fourth["history_uci"][-1], "g1f3")
        self.assertTrue(result["mainline_only"])
        self.assertTrue(result["history_preserved"])

    def test_comments_and_variations_do_not_change_mainline(self):
        text = GAME.replace("1. e4 e5", "1. e4 {center} (1. d4 d5) e5")
        result = parse_pgn_text(text)
        self.assertEqual([x["played_san"] for x in result["positions"]],
                         ["e4", "e5", "Nf3", "Nc6"])

    def test_custom_start_is_explicitly_rejected(self):
        text = '''[SetUp "1"]
[FEN "8/8/8/8/8/8/4k3/6K1 w - - 0 1"]
[Result "*"]

1. Kf2 *
'''
        with self.assertRaisesRegex(ValueError, "CUSTOM_START"):
            parse_pgn_text(text)

    def test_multiple_games_rejected(self):
        with self.assertRaisesRegex(ValueError, "MULTIPLE_GAMES"):
            parse_pgn_text(GAME + "\n" + GAME)

    def test_empty_bad_and_oversized_input_rejected(self):
        for value in ("", "not a PGN"):
            with self.assertRaises(ValueError):
                parse_pgn_text(value)
        with self.assertRaisesRegex(ValueError, "TOO_LARGE"):
            parse_pgn_text(" " * (256 * 1024 + 1))


if __name__ == "__main__":
    unittest.main()
