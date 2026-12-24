import json
import unittest

from annotated_pgn_intake import inventory


def pgn(moves):
    return ('[Event "Synthetic"]\n[Result "*"]\n\n' + moves + ' *\n\n').encode()


class IntakeTests(unittest.TestCase):
    def test_nested_branches_and_anchors(self):
        result = inventory(pgn("1. e4 {purpose} (1. d4 {alternative} d5 (1... Nf6)) e5 2. Nf3"), "fixture")
        game = result["games"][0]
        self.assertEqual(result["counts"]["with_both"], 1)
        self.assertEqual(game["mainline_uci"], ["e2e4", "e7e5", "g1f3"])
        self.assertEqual({(tuple(b["origin_path"]), b["alternative_uci"]) for b in game["branches"]},
                         {((), "d2d4"), (("d2d4",), "g8f6")})
        self.assertEqual({(tuple(n["path"]), n["on_mainline"]) for n in game["notes"]},
                         {(("e2e4",), True), (("d2d4",), False)})
        self.assertNotIn("purpose", json.dumps(result))

    def test_engine_metadata_not_human_text(self):
        result = inventory(pgn("1. e4 $1 {[%eval 0.3] [%clk 0:05:00]} e5"), "fixture")
        self.assertEqual(result["counts"]["with_text_candidates"], 0)
        self.assertEqual(result["games"][0]["nag_nodes"], 1)
        self.assertEqual(result["status"], "HOLD_SOURCE_REVIEW")

    def test_duplicate_mainline_not_new_game(self):
        result = inventory(pgn("1. e4") + pgn("1. e4 {another note}"), "fixture")
        self.assertEqual(result["counts"]["unique_valid"], 1)
        self.assertEqual(result["counts"]["duplicate"], 1)
        self.assertEqual(result["counts"]["with_text_candidates"], 1)

    def test_invalid_game_quarantined(self):
        result = inventory(pgn("1. e5"), "fixture")
        self.assertEqual(result["counts"]["quarantined"], 1)
        self.assertEqual(result["status"], "HOLD_NO_VALID_GAMES")

    def test_html_and_decoding_fail_closed(self):
        for raw in (b"<html>error</html>", b"\xff"):
            with self.assertRaises(ValueError):
                inventory(raw, "fixture")


if __name__ == "__main__":
    unittest.main()
