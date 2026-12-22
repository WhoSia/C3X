import unittest

from castling_edge_atlas import build_followup_plan, gate_depth_ladder, _shared_order, _shared_order_summary
from product.c3x_rights_factorial import collect

FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w - - 0 1"


def world(mask):
    rights = "KQkq"
    return "".join(c for i, c in enumerate(rights) if mask & (1 << i)) or "-"


def make_result(gap_fn, move_fn, *, repeats=1, incomplete_root=None, root_cp_fn=None,
                root_multipv=1, top3_fn=None):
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
            if root_multipv > 1:
                moves = top3_fn(mask, repeat) if top3_fn else [root["best_move"], "d2d4", "b2b4"][:root_multipv]
                root["multipv_requested"] = root_multipv
                root["multipv_complete"] = len(moves) == root_multipv
                root["multipv_lines"] = [
                    {"rank": rank, "best_move": move, "depth": 16, "depth_complete": True,
                     "cp": 100 - rank, "mate": None, "bound": "none", "pv": [move], "pv_san": [move]}
                    for rank, move in enumerate(moves, 1)]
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
            "root_multipv": root_multipv,
            "cells": cells,
            "status": "COMPLETE_FINITE_GAPS" if all(c["gap_cp"] is not None for c in cells) else "HOLD_INCOMPLETE",
        })
    return {
        "schema": "c3x-rights-factorial-search-v1",
        "summaries": summaries,
        "searches": [],
    }


def ladder(gap_fn, *, noise=5, depths=(15, 16, 17), best="e2e4"):
    """Results per depth; the root score of e2e4 is its forced score + noise."""
    out = []
    for depth in depths:
        result = make_result(lambda mask, repeat: gap_fn(mask, depth), lambda mask, repeat: best,
                             root_cp_fn=lambda mask, repeat: gap_fn(mask, depth) + noise)
        summary = result["summaries"][0]
        summary["depth_requested"] = depth
        for cell in summary["cells"]:
            for row in (*cell["forced"], cell["unrestricted"]):
                row["depth"] = depth
        out.append(result)
    return out


class DepthLadderGateTests(unittest.TestCase):
    def test_reversal_and_shift_beyond_the_band_are_selected(self):
        gate = gate_depth_ladder(ladder(lambda mask, depth: (-20 if mask & 1 else 20) + (8 if mask & 2 else 0)))
        self.assertEqual((gate["status"], [n["band_cp"] for n in gate["noise"]]), ("READY", [5, 5, 5]))
        self.assertEqual({(e["right"], e["evidence"]) for e in gate["selected_edges"]},
                         {("K", "RESOLVED_REVERSAL"), ("Q", "RESOLVED_SHIFT")})
        self.assertEqual(gate["selected_edges"][0]["right"], "K")

    def test_sign_flip_inside_the_band_is_rejected_although_the_atlas_selects_it(self):
        results = ladder(lambda mask, depth: -2 if mask & 1 else 2)
        self.assertEqual(build_followup_plan(results[1])["followup_plan"]["selected_pairs"][0]["classification"], "GAP_ONLY")
        gate = gate_depth_ladder(results)
        self.assertEqual((gate["status"], gate["selected_edges"]), ("NO_RESOLVED_EDGE", []))

    def test_effect_that_changes_sign_with_depth_is_rejected(self):
        gate = gate_depth_ladder(ladder(lambda mask, depth: (30 if depth == 16 else -30) * (1 if mask & 1 else -1)))
        self.assertEqual(gate["status"], "NO_RESOLVED_EDGE")

    def test_unmeasured_noise_or_missing_gap_holds(self):
        strong = lambda mask, depth: -20 if mask & 1 else 20
        self.assertEqual(gate_depth_ladder(ladder(strong, best="g1f3"))["status"], "HOLD_BAND_UNMEASURED")
        results = ladder(strong)
        results[0]["summaries"][0]["cells"][3]["gap_cp"] = None
        results[0]["summaries"][0]["status"] = "HOLD_INCOMPLETE"
        gate = gate_depth_ladder(results)
        self.assertEqual((gate["status"], {e["evidence"] for e in gate["edges"]}), ("HOLD_INCOMPLETE", {"HOLD"}))

    def test_bad_ladders_are_rejected(self):
        flat = lambda mask, depth: 10
        for depths, error in (((15, 16), "NEEDS_3"), ((14, 16, 18), "NOT_CONSECUTIVE")):
            with self.assertRaisesRegex(ValueError, error):
                gate_depth_ladder(ladder(flat, depths=depths))
        mixed = ladder(flat)
        mixed[2]["summaries"][0]["candidates"] = ["d2d4", "e2e4"]
        with self.assertRaises(ValueError):
            gate_depth_ladder(mixed)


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
            best_move = "d2d4" if mask & 1 else "e2e4"
            row = {
                "world": kw["world"], "repeat": kw["repeat"], "kind": kw["kind"],
                "candidate": kw["candidate"], "score_pov": "root_side_to_move",
                "depth_requested": kw["depth"], "depth": kw["depth"],
                "depth_complete": True, "bound": "none", "mate": None, "cp": cp,
                "best_move": best_move, "fen": board.fen(), "scope": kw["scope"],
            }
            if kw["kind"] == "unrestricted" and kw.get("multipv") == 3:
                moves = [best_move, "e2e4" if best_move == "d2d4" else "d2d4", "b2b4"]
                row.update({"multipv_requested": 3, "multipv_complete": True,
                    "multipv_lines": [{"rank": rank, "best_move": move, "depth": kw["depth"],
                        "depth_complete": True, "cp": 30 - rank, "mate": None,
                        "bound": "none", "pv": [move], "pv_san": [move]}
                        for rank, move in enumerate(moves, 1)]})
            return row

        result = collect(FEN, ["e2e4", "d2d4"], 16, 1,
                         lambda fen, rights: FakeBoard(fen), observe, root_multipv=3)
        atlas = build_followup_plan(result)
        self.assertEqual(atlas["hypercube_edge_count"], 32)
        self.assertEqual(atlas["status"], "READY")
        self.assertEqual(atlas["root_multipv"], 3)
        self.assertTrue(any(p["right_toggled"] == "K" for p in atlas["followup_plan"]["selected_pairs"]))

    def test_factorial_collector_rejects_missing_requested_multipv_rows(self):
        class FakeBoard:
            def __init__(self, fen): self._fen = fen
            def parse_uci(self, move): return move
            def fen(self): return self._fen

        def observe(board, **kw):
            return {"world": kw["world"], "repeat": kw["repeat"], "kind": kw["kind"],
                    "candidate": kw["candidate"], "score_pov": "root_side_to_move",
                    "depth_requested": kw["depth"], "depth": kw["depth"],
                    "depth_complete": True, "bound": "none", "mate": None, "cp": 0,
                    "best_move": "e2e4", "fen": board.fen(), "scope": kw["scope"]}

        with self.assertRaisesRegex(ValueError, "FACTORIAL_MULTIPV_MISMATCH"):
            collect(FEN, ["e2e4", "d2d4"], 16, 1,
                    lambda fen, rights: FakeBoard(fen), observe, root_multipv=3)

    def test_top3_membership_and_order_changes_are_detected_independently(self):
        def top3(mask, repeat):
            if mask == 0: return ["e2e4", "d2d4", "b2b4"]
            if mask == 1: return ["e2e4", "b2b4", "g1f3"]
            if mask == 2: return ["e2e4", "b2b4", "d2d4"]
            return ["e2e4", "d2d4", "b2b4"]

        result = make_result(lambda mask, repeat: 10, lambda mask, repeat: "e2e4",
                             root_multipv=3, top3_fn=top3)
        atlas = build_followup_plan(result)
        edge_k = next(e for e in atlas["edges"] if e["right"] == "K" and e["rights_without"] == "-")
        edge_q = next(e for e in atlas["edges"] if e["right"] == "Q" and e["rights_without"] == "-")
        self.assertEqual(edge_k["classification"], "NEITHER")
        self.assertEqual(edge_k["top3_membership_stability"], "STABLE_TRUE")
        self.assertEqual(edge_k["top3_order_stability"], "STABLE_TRUE")
        self.assertEqual(edge_k["top3_classification"], "TOP3_MEMBERSHIP_AND_ORDER")
        self.assertEqual(edge_q["top3_membership_stability"], "STABLE_FALSE")
        self.assertEqual(edge_q["top3_order_stability"], "STABLE_TRUE")
        self.assertEqual(edge_q["top3_classification"], "TOP3_ORDER_ONLY")
        self.assertEqual(edge_k["top3_shared_order_stability"], "STABLE_FALSE")
        self.assertEqual(edge_q["top3_shared_order_stability"], "STABLE_TRUE")
        self.assertTrue(any(p["stability"] == "STABLE_TRUE" for p in edge_q["top3_shared_pair_evidence"]))
        self.assertTrue(any(p["right_toggled"] == "K" for p in atlas["followup_plan"]["selected_pairs"]))

    def test_shared_order_censors_unobserved_pairs_and_repeat_identity(self):
        from itertools import combinations, permutations
        rankings = list(permutations("abcdef", 3))
        for a in rankings:
            for b in rankings:
                evidence = _shared_order(a, b)
                shared = sorted(set(a) & set(b))
                expected = any((a.index(x) - a.index(y)) * (b.index(x) - b.index(y)) < 0
                               for x, y in combinations(shared, 2))
                self.assertEqual(evidence["any_reversal"], expected if len(shared) >= 2 else None)
                self.assertEqual(evidence, _shared_order(b, a))
        self.assertIsNone(_shared_order(None, ["a", "b", "c"]))
        rows = [{"top3_shared_order": _shared_order(["a", "b", "c"], ["b", "a", "d"])},
                {"top3_shared_order": _shared_order(["a", "c", "d"], ["c", "a", "e"])}]
        self.assertTrue(all(p["stability"] == "PARTIAL" for p in _shared_order_summary(rows, 2)))
        self.assertEqual(_shared_order_summary([rows[0], rows[0]], 2)[0]["stability"], "STABLE_TRUE")

    def test_incomplete_top3_is_partial_not_a_false_no_change(self):
        result = make_result(lambda mask, repeat: 10, lambda mask, repeat: "e2e4",
                             root_multipv=3)
        result["summaries"][0]["cells"][1]["unrestricted"]["multipv_complete"] = False
        atlas = build_followup_plan(result)
        edge = next(e for e in atlas["edges"] if e["right"] == "K" and e["rights_without"] == "-")
        self.assertEqual(edge["top3_membership_stability"], "PARTIAL")
        self.assertEqual(edge["top3_classification"], "TOP3_PARTIAL")
        self.assertEqual(atlas["status"], "PARTIAL_ROOT")

    def test_mixed_root_multipv_is_rejected(self):
        result = make_result(lambda mask, repeat: 10, lambda mask, repeat: "e2e4",
                             root_multipv=3)
        result["summaries"][0]["cells"][0]["unrestricted"]["multipv_requested"] = 1
        with self.assertRaisesRegex(ValueError, "EDGE_ATLAS_MIXED_MULTIPV"):
            build_followup_plan(result)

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
