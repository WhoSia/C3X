import json
import unittest

import chess
import c3x_claim_guard as guard
import c3x_commentary_taxonomy as tax
import c3x_idea_coverage as audit
import c3x_phase_concepts as phase
import c3x_polywdl_bridge as bridge


def facts(fen, san):
    board = chess.Board(fen)
    return phase.facts(board, board.parse_san(san))


M2 = next(c for c in audit.CASES if c[0] == "M2")


class PhaseFactTests(unittest.TestCase):
    def test_opposition_only_when_gained_and_control(self):
        fen = "8/8/8/4k3/8/3K4/8/8 w - - 0 1"
        self.assertEqual(facts(fen, "Ke3")["opposition_facts"], ["opposition_gained"])
        self.assertEqual(facts(fen, "Kc3")["opposition_facts"], [])

    def test_king_activity_and_control(self):
        fen = "4k3/8/8/3p4/8/8/8/4K3 w - - 0 1"
        self.assertEqual(facts(fen, "Ke2")["king_activity_facts"], ["king_nearer_to_centre", "king_nearer_to_pawn"])
        self.assertEqual(facts(fen, "Kd1")["king_activity_facts"], [])
        self.assertEqual(facts("4k3/8/8/3p4/8/8/8/R3K2R w KQ - 0 1", "O-O")["king_activity_facts"], [])

    def test_promotion_timing_and_control(self):
        self.assertEqual(facts("7k/P7/8/8/8/8/8/4K3 w - - 0 1", "a8=Q+")["promotion_facts"], ["promotes_now"])
        far = facts("7k/8/8/P7/8/8/8/4K3 w - - 0 1", "Ke2")["promotion_facts"]
        self.assertEqual(far, ["passed_pawn_outside_enemy_king_square"])
        self.assertEqual(facts("1k6/8/8/P7/8/8/8/4K3 w - - 0 1", "Ke2")["promotion_facts"], [])
        self.assertEqual(facts("r6k/8/8/P7/8/8/8/4K3 w - - 0 1", "Ke2")["promotion_facts"], [])

    def test_weakness_and_lever_with_controls(self):
        got = facts("4k3/p7/8/p7/8/8/8/R3K3 w - - 0 1", "Ra4")["weakness_facts"]
        self.assertEqual(got, ["attacks_doubled_pawn", "attacks_isolated_pawn"])
        self.assertEqual(facts("4k3/pp6/8/8/8/8/8/R3K3 w - - 0 1", "Ra6")["weakness_facts"], [])
        self.assertEqual(facts(M2[2], "e4")["pawn_lever_facts"], ["creates_pawn_lever"])
        self.assertEqual(facts(M2[2], "a3")["pawn_lever_facts"], [])

    def test_facts_are_pure_and_json(self):
        board = chess.Board(M2[2])
        before = board.fen()
        first = phase.facts(board, board.parse_san("e4"))
        self.assertEqual(before, board.fen())
        self.assertEqual(first, phase.facts(board, board.parse_san("e4")))
        json.dumps(first, allow_nan=False)


class PhaseTrackTests(unittest.TestCase):
    def evidence(self, **pv):
        ev = facts(M2[2], "e4")
        if pv:
            ev["plan_pv"] = dict({"track": bridge.ENGINE_TRACK, "plies": ["e3e4", "d5e4", "f3e5"]}, **pv)
        return ev

    def test_track_names_match_claim_guard_and_taxonomy_untouched(self):
        self.assertEqual(bridge.ENGINE_TRACK, guard.POLYWDL_ENGINE_TRACK)
        self.assertEqual(bridge.BOOK_TRACK, guard.POLYWDL_BOOK_TRACK)
        self.assertEqual(len(tax.TAXONOMY), 9)
        self.assertFalse(set(phase.NEEDS) & set(tax.TAXONOMY))
        self.assertTrue(all(v == bridge.ENGINE_TRACK for k, v in phase.NEEDS.items() if k.endswith("_plan")))

    def test_plan_counts_only_from_pinned_sf(self):
        for concept in ("multi_move_plan", "pawn_break_plan"):
            self.assertEqual(phase.classify(concept, self.evidence(track="pinned_sf"))["status"], "agree")
            self.assertEqual(phase.classify(concept, self.evidence())["reason"], "MISSING_PINNED_SF_PLAN")
            for track in (bridge.CLOUD_TRACK, bridge.BOOK_TRACK):
                got = phase.classify(concept, self.evidence(track=track))
                self.assertEqual((got["status"], got["reason"]), ("unverified", "TRACK_CONFUSION"))

    def test_plan_negative_controls(self):
        self.assertEqual(phase.classify("multi_move_plan", self.evidence(plies=["e3e4", "d5e4"]))["status"], "disagree")
        self.assertEqual(phase.classify("multi_move_plan", self.evidence(plies=["a2a3", "a7a6", "a3a4"]))["status"], "disagree")
        no_lever = facts(M2[2], "a3")
        no_lever["plan_pv"] = {"track": "pinned_sf", "plies": ["a2a3", "a7a6", "a3a4"]}
        self.assertEqual(phase.classify("pawn_break_plan", no_lever)["reason"], "NO_PAWN_LEVER")
        self.assertEqual(phase.classify("multi_move_plan", no_lever)["status"], "agree")

    def test_bad_inputs_raise(self):
        for bad in (("king_safety", {}), ("opposition", []), ("multi_move_plan", {"plan_pv": {"plies": "x"}})):
            with self.assertRaises(ValueError):
                phase.classify(*bad)


if __name__ == "__main__":
    unittest.main()
