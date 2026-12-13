import unittest

from castling_edge_atlas import build_followup_plan
from product.c3x_rights_factorial import collect

FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w - - 0 1"


def world(mask):
    rights = "KQkq"
    return "".join(c for i, c in enumerate(rights) if mask & (1 << i)) or "-"


def make_result(gap_fn, move_fn, *, repeats=1, incomplete_root=None, root_cp_fn=None):
    summaries = []
    for repeat in range(repeats):
        cells = []
        for mask in range(16):
            rights = world(mask)
            fen = " ".join(FEN.split()[:2] + [rights] + FEN.split()[3:])
            gap = gap_fn(mask, repeat)
            root = {
                "fen": fen,
                "kind": "unrestricted",
                "candidate": None,
                "scope": "root",
                "score_pov": "root_side_to_move",
                "best_move": move_fn(mask, repeat),
                "depth": 16,
                "depth_complete": True,
                "bound": "none",
                "cp": root_cp_fn(mask, repeat) if root_cp_fn else 0,
                "mate": None,
            }
            if incomplete_root == (repeat, mask):
                root["depth_complete"] = False
            forced = [
                {"fen": fen, "kind": "forced", "candidate": "e2e4", "score_pov": "root_side_to_move",
                 "depth": 16, "depth_complete": True, "bound": "none", "mate": None, "cp": gap},
                {"fen": fen, "kind": "forced", "candidate": "d2d4", "score_pov": "root_side_to_move",
                 "depth": 16, "depth_complete": True, "bound": "none", "mate": None, "cp": 0},
            ]
            cells.append({"rights": rights, "gap_cp": gap, "forced": forced, "unrestricted": root})
        summaries.append({
            "schema": "c3x-rights-factorial-v1",
            "candidates": ["e2e4", "d2d4"],
            "depth_requested": 16,
            "cells": cells,
            "status": "COMPLETE_FINITE_GAPS" if all(c["gap_cp"] is not None for c in cells) else "HOLD_INCOMPLETE",
        })
    return {
        "schema": "c3x-rights-factorial-search-v1",
        "summaries": summaries,
        "searches": [],
    }


class CastlingEdgeAtlasTests(unittest.TestCase):
    def test_consumes_real_factorial_collector_output(self):
        class FakeBoard:
            def __init__(self, fen):
                self._fen = fen

            def parse_uci(self, move):
                return move

            def fen(self):
                return self._fen

        def observe(board, **kw):
            mask = sum(1 << "KQkq".index(c) for c in kw["world"] if c in "KQkq")
            gap = -10 if mask & 1 else 10
            cp = gap if kw["candidate"] == "e2e4" else 0
            return {
                "world": kw["world"], "repeat": kw["repeat"], "kind": kw["kind"],
                "candidate": kw["candidate"], "score_pov": "root_side_to_move",
                "depth_requested": kw["depth"], "depth": kw["depth"],
                "depth_complete": True, "bound": "none", "mate": None, "cp": cp,
                "best_move": "d2d4" if mask & 1 else "e2e4", "fen": board.fen(),
                "scope": kw["scope"],
            }

        result = collect(FEN, ["e2e4", "d2d4"], 16, 1,
                         lambda fen, rights: FakeBoard(fen), observe)
        atlas = build_followup_plan(result)
        self.assertEqual(atlas["hypercube_edge_count"], 32)
        self.assertEqual(atlas["status"], "READY")
        self.assertTrue(any(p["right_toggled"] == "K" for p in atlas["followup_plan"]["selected_pairs"]))

    def test_builds_32_hypercube_edges_and_eight_per_right(self):
        result = make_result(lambda mask, repeat: 10, lambda mask, repeat: "e2e4")
        atlas = build_followup_plan(result)
        self.assertEqual(atlas["hypercube_edge_count"], 32)
        self.assertEqual(atlas["status"], "READY")
        self.assertEqual(atlas["base_fen_no_castling_rights"], FEN)
        self.assertEqual({k: v["edge_count"] for k, v in atlas["per_right"].items()},
                         {"K": 8, "Q": 8, "k": 8, "q": 8})

    def test_detects_root_switch_and_forced_gap_reversal_separately(self):
        result = make_result(
            lambda mask, repeat: -10 if mask & 1 else 10,
            lambda mask, repeat: "d2d4" if mask & 1 else "e2e4",
        )
        atlas = build_followup_plan(result)
        k_edges = [e for e in atlas["edges"] if e["right"] == "K"]
        self.assertTrue(all(e["classification"] == "BOTH" for e in k_edges))
        self.assertEqual(atlas["per_right"]["K"]["root_switch_edge_count"], 8)
        self.assertEqual(atlas["per_right"]["K"]["gap_reversal_edge_count"], 8)
        self.assertTrue(any(p["right_toggled"] == "K" for p in atlas["followup_plan"]["selected_pairs"]))

    def test_root_score_delta_is_reported_without_static_eval_claim(self):
        result = make_result(
            lambda mask, repeat: 10,
            lambda mask, repeat: "e2e4",
            root_cp_fn=lambda mask, repeat: 25 if mask & 1 else 0,
        )
        atlas = build_followup_plan(result)
        k_edges = [e for e in atlas["edges"] if e["right"] == "K"]
        self.assertTrue(all(e["classification"] == "SENSITIVITY_ONLY" for e in k_edges))
        self.assertTrue(all(e["root_score_delta_mean_cp"] == 25 for e in k_edges))
        self.assertTrue(all(e["root_switch_stability"] == "STABLE_FALSE" for e in k_edges))
        self.assertEqual(atlas["endpoint_pair"]["root_score_delta_mean_cp"], 25)
        self.assertEqual(atlas["per_right"]["K"]["mean_root_score_delta_cp"], 25)
        self.assertTrue(any("not a static evaluation" in limit for limit in atlas["interpretation_limits"]))

    def test_root_only_switch_is_not_misreported_as_gap_reversal(self):
        result = make_result(
            lambda mask, repeat: 12,
            lambda mask, repeat: "d2d4" if mask & 2 else "e2e4",
        )
        atlas = build_followup_plan(result)
        q_edges = [e for e in atlas["edges"] if e["right"] == "Q"]
        self.assertTrue(all(e["classification"] == "ROOT_ONLY" for e in q_edges))
        self.assertTrue(all(e["gap_reversal_stability"] == "STABLE_FALSE" for e in q_edges))

    def test_gap_only_reversal_is_not_misreported_as_root_switch(self):
        result = make_result(
            lambda mask, repeat: -8 if mask & 8 else 8,
            lambda mask, repeat: "e2e4",
        )
        atlas = build_followup_plan(result)
        q_edges = [e for e in atlas["edges"] if e["right"] == "q"]
        self.assertTrue(all(e["classification"] == "GAP_ONLY" for e in q_edges))
        self.assertTrue(all(e["root_switch_stability"] == "STABLE_FALSE" for e in q_edges))

    def test_incomplete_root_record_is_hold_not_false(self):
        result = make_result(
            lambda mask, repeat: 10,
            lambda mask, repeat: "e2e4",
            incomplete_root=(0, 0),
        )
        atlas = build_followup_plan(result)
        edge = next(e for e in atlas["edges"] if e["right"] == "K" and e["rights_without"] == "-")
        self.assertEqual(edge["root_switch_stability"], "PARTIAL")
        self.assertEqual(edge["classification"], "PARTIAL")

    def test_repeat_disagreement_is_preserved(self):
        result = make_result(
            lambda mask, repeat: (-10 if mask & 1 else 10) if repeat == 0 else 10,
            lambda mask, repeat: ("d2d4" if mask & 1 else "e2e4") if repeat == 0 else "e2e4",
            repeats=2,
        )
        atlas = build_followup_plan(result)
        edge = next(e for e in atlas["edges"] if e["right"] == "K" and e["rights_without"] == "-")
        self.assertEqual(edge["root_switch_stability"], "MIXED")
        self.assertEqual(edge["gap_reversal_stability"], "MIXED")
        self.assertEqual(edge["classification"], "MIXED")

    def test_no_signal_does_not_invent_single_right_followups(self):
        result = make_result(lambda mask, repeat: 10, lambda mask, repeat: "e2e4")
        atlas = build_followup_plan(result)
        self.assertEqual(atlas["followup_plan"]["selected_pairs"], [])
        self.assertEqual(atlas["endpoint_pair"]["rights_a"], "-")
        self.assertEqual(atlas["endpoint_pair"]["rights_b"], "KQkq")

    def test_complete_status_cannot_hide_gap_or_forced_record_mismatch(self):
        result = make_result(lambda mask, repeat: 10, lambda mask, repeat: "e2e4")
        result["summaries"][0]["cells"][0]["gap_cp"] = 11
        with self.assertRaisesRegex(ValueError, "EDGE_ATLAS_GAP_MISMATCH"):
            build_followup_plan(result)

    def test_complete_status_cannot_hide_incomplete_forced_search(self):
        result = make_result(lambda mask, repeat: 10, lambda mask, repeat: "e2e4")
        result["summaries"][0]["cells"][0]["forced"][0]["depth_complete"] = False
        with self.assertRaisesRegex(ValueError, "EDGE_ATLAS_STATUS_GAP_MISMATCH"):
            build_followup_plan(result)

    def test_duplicate_world_is_rejected(self):
        result = make_result(lambda mask, repeat: 10, lambda mask, repeat: "e2e4")
        result["summaries"][0]["cells"][1]["rights"] = "-"
        with self.assertRaisesRegex(ValueError, "EDGE_ATLAS_DUPLICATE_WORLD"):
            build_followup_plan(result)

    def test_missing_gap_is_partial_and_not_a_false_zero(self):
        result = make_result(lambda mask, repeat: None if mask == 1 else 10, lambda mask, repeat: "e2e4")
        atlas = build_followup_plan(result)
        self.assertEqual(atlas["status"], "PARTIAL")
        edge = next(e for e in atlas["edges"] if e["right"] == "K" and e["rights_without"] == "-")
        self.assertIsNone(edge["gap_delta_mean_cp"])
        self.assertEqual(edge["gap_reversal_stability"], "PARTIAL")

    def test_root_depth_mismatch_is_not_comparable(self):
        result = make_result(lambda mask, repeat: 10, lambda mask, repeat: "e2e4")
        result["summaries"][0]["cells"][1]["unrestricted"]["depth"] = 17
        atlas = build_followup_plan(result)
        edge = next(e for e in atlas["edges"] if e["right"] == "K" and e["rights_without"] == "-")
        self.assertEqual(edge["root_switch_stability"], "PARTIAL")
        self.assertEqual(atlas["status"], "PARTIAL_ROOT")

    def test_mixed_actual_depth_repeats_are_rejected(self):
        result = make_result(lambda mask, repeat: 10, lambda mask, repeat: "e2e4", repeats=2)
        for cell in result["summaries"][1]["cells"]:
            for row in cell["forced"]:
                row["depth"] = 17
        with self.assertRaisesRegex(ValueError, "EDGE_ATLAS_MIXED_ACTUAL_DEPTH"):
            build_followup_plan(result)

    def test_mixed_base_position_is_rejected(self):
        result = make_result(lambda mask, repeat: 10, lambda mask, repeat: "e2e4")
        row = result["summaries"][0]["cells"][2]["forced"][0]
        row["fen"] = "8/8/8/8/8/8/8/K6k w Q - 0 1"
        with self.assertRaisesRegex(ValueError, "EDGE_ATLAS_MIXED_BASE_POSITION"):
            build_followup_plan(result)


if __name__ == "__main__":
    unittest.main()
