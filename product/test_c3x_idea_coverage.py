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
        self.assertEqual(rows["M1"]["multi_move_plan"]["reason"], "MISSING_PINNED_SF_PLAN")
        self.assertEqual(rows["M3"]["prophylaxis"]["taxonomy_status"], "unverified")
        self.assertEqual(rows["T2"]["tactical_motif"]["status"], "COVERED")
        self.assertEqual(rows["T3"]["tactical_motif"]["status"], "UNCOVERED")
        self.assertEqual(rows["E1"]["opposition"]["status"], "UNCOVERED")
        self.assertEqual(rows["O3"]["book_exit_transition"]["status"], "COVERED")
        self.assertEqual(report["tracks"], {bridge.BOOK_TRACK: 1, bridge.ENGINE_TRACK: 0, bridge.CLOUD_TRACK: 0})
        self.assertEqual(report, audit.coverage())

    def test_phase_extension_moves_only_the_declared_cell(self):
        got = {p: (c["COVERED"], sum(c.values())) for p, c in audit.coverage()["per_phase"].items()}
        self.assertEqual(got, {"opening": (4, 5), "middlegame": (1, 8), "tactics": (4, 8), "endgame": (3, 8)})
        rows = {r["id"]: r["demands"] for r in audit.coverage()["rows"]}
        self.assertEqual(rows["E2"]["promotion_race"]["status"], "COVERED")
        for case, concept in (("E1", "opposition"), ("E3", "king_activity"), ("E3", "promotion_race"),
                              ("M1", "weakness_exploitation"), ("M3", "weakness_exploitation")):
            self.assertEqual(rows[case][concept]["reason"], "NO_SUPPORTING_FACT")
        for case, concept in (("M1", "multi_move_plan"), ("M2", "pawn_break_plan")):
            self.assertEqual(rows[case][concept]["taxonomy_status"], "unverified")

    def test_blunder_hangs_gate_keeps_official_counts_and_gates_m1(self):
        report = audit.coverage()
        rows = {r["id"]: r for r in report["rows"]}
        # Official counts are unchanged: the gate is a separate view.
        self.assertEqual(dict(report["per_phase"]["middlegame"]), {"COVERED": 1, "UNCOVERED": 7})
        # M1 Rc7 hangs: ...Rxc7 wins the rook for nothing (-500 cp).
        self.assertTrue(rows["M1"]["blunder_hangs"])
        self.assertEqual(rows["M1"]["hang_capture"], "Rxc7")
        self.assertEqual(rows["M1"]["hang_drop_cp"], -500)
        self.assertEqual(rows["M1"]["demands"]["piece_activity"]["status"], "COVERED")
        self.assertEqual(rows["M1"]["demands"]["piece_activity"]["warning"], "COVERED_BUT_HANGS")
        # Pawn losses (-100 cp) stay below the 300 cp blunder threshold.
        for case in ("M2", "E3"):
            self.assertFalse(rows[case]["blunder_hangs"])
            self.assertNotIn("warning", rows[case]["demands"]["pawn_structure"])
        for case in ("O1", "O2", "O3", "M3", "T1", "T2", "T3", "E1", "E2"):
            self.assertFalse(rows[case]["blunder_hangs"], case)
        qg = report["quality_gated"]
        self.assertEqual(dict(qg["per_phase"]["middlegame"]), {"GATED": 1, "UNCOVERED": 7})
        self.assertEqual(qg["per_phase"]["opening"], report["per_phase"]["opening"])
        self.assertEqual(qg["excluded"], [{"id": "M1", "concept": "piece_activity",
                                             "warning": "COVERED_BUT_HANGS",
                                             "hang_capture": "Rxc7", "hang_drop_cp": -500}])

    def test_hang_facts_positive_and_negative_controls(self):
        board = chess.Board("2r3k1/pp3ppp/4p3/3pP3/3P4/2R2N2/PP3PPP/6K1 w - - 0 1")
        got = audit.hang_facts(board, board.parse_san("Rc7"))
        self.assertEqual(got, {"blunder_hangs": True, "hang_drop_cp": -500, "hang_capture": "Rxc7"})
        start = chess.Board(chess.STARTING_FEN)
        for san in ("e4", "d4", "Nf3"):
            self.assertFalse(audit.hang_facts(start, start.parse_san(san))["blunder_hangs"], san)
        # A defended capture exchange is not a hang: 1.Nxe5 Nxe5 2.d4 recaptures? no -
        # use a simple equal trade: 1.Nxd5 Qxd5 2... nothing hangs.
        board = chess.Board("4k3/8/8/3q4/8/2N5/8/4K3 w - - 0 1")
        self.assertFalse(audit.hang_facts(board, board.parse_san("Nxd5"))["blunder_hangs"])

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
