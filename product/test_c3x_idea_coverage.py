import collections
import unittest

import chess
import c3x_idea_coverage as audit
import c3x_polywdl_bridge as bridge
import c3x_commentary_taxonomy as taxonomy
from test_c3x_polywdl_bridge import _pinned_record, _cloud_record, START_BOOK

class IdeaCoverageTests(unittest.TestCase):
    def test_twelve_legal_positions_and_four_strata(self):
        report = audit.coverage()
        self.assertEqual(len(report["rows"]), 12)
        self.assertEqual(len({r["fen"] for r in report["rows"]}), 12)
        self.assertEqual(collections.Counter(r["phase"] for r in report["rows"]),
                         dict.fromkeys(("opening", "middlegame", "tactics", "endgame"), 3))
        for row in report["rows"]:
            board = chess.Board(row["fen"])
            self.assertTrue(board.is_valid())
            self.assertIn(chess.Move.from_uci(row["move"]), board.legal_moves)
            self.assertIsNone(row["eval"])
        self.assertTrue(set(taxonomy.TAXONOMY) <= set(report["by_concept"]))

    def test_missing_categories_and_evidence_never_promoted(self):
        report = audit.coverage()
        rows = {r["id"]: r["demands"] for r in report["rows"]}
        self.assertEqual(rows["M1"]["piece_activity"]["status"], "COVERED")
        self.assertEqual(rows["M1"]["multi_move_plan"]["reason"], "NO_TAXONOMY_CATEGORY")
        self.assertEqual(rows["M3"]["prophylaxis"]["taxonomy_status"], "unverified")
        self.assertEqual(rows["T2"]["tactical_motif"]["status"], "COVERED")
        self.assertEqual(rows["T3"]["tactical_motif"]["status"], "UNCOVERED")
        self.assertEqual(rows["E1"]["opposition"]["status"], "UNCOVERED")
        self.assertEqual(rows["O3"]["book_exit_transition"]["status"], "COVERED")
        self.assertEqual(report["tracks"], {bridge.BOOK_TRACK: 1, bridge.ENGINE_TRACK: 0, bridge.CLOUD_TRACK: 0})
        self.assertEqual(report, audit.coverage())

    def test_three_tracks_remain_separate(self):
        fen = chess.STARTING_FEN
        book = bridge.build_context(fen, book=START_BOOK)
        pinned = bridge.build_context(fen, eval_records=[_pinned_record()])
        cloud = bridge.build_context(fen, eval_records=[_cloud_record()])
        mixed = bridge.build_context(fen, eval_records=[_pinned_record(), _cloud_record()])
        self.assertEqual(book["tracks"], [bridge.BOOK_TRACK])
        self.assertIsNone(book["eval"])
        self.assertEqual(pinned["tracks"], [bridge.ENGINE_TRACK])
        self.assertEqual(cloud["tracks"], [bridge.CLOUD_TRACK])
        self.assertIsNone(mixed["eval"])
        self.assertIn("MIXED_SOURCE_TRACKS", mixed["warnings"])

if __name__ == "__main__":
    unittest.main()
