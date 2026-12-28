#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_c3x_rt_and_4axis.py — unittest suite for c3x_rt_and_4axis.py (RT-1..RT-4 + 4 axes).

Run (from the workspace root):
    python3 -m unittest work/c3x_rt_4axis_dispatch_tsv_20261227/test_c3x_rt_and_4axis.py -v
    python3 -m unittest discover -s work/c3x_rt_4axis_dispatch_tsv_20261227 -p "test_*.py"
or directly:
    python3 work/c3x_rt_4axis_dispatch_tsv_20261227/test_c3x_rt_and_4axis.py
"""

from __future__ import annotations

import itertools
import json
import math
import shutil
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import c3x_rt_and_4axis as c3x  # noqa: E402


def _find(*rel_candidates: str) -> Path | None:
    """Return the first existing path among workspace-relative candidates."""
    for base, rel in itertools.product((WORKSPACE, Path.cwd(), HERE), rel_candidates):
        candidate = base / rel
        if candidate.exists():
            return candidate
    return None


JSONL = _find("work/xai2027_draft4_en_kr_20261227/evidence/cross_engine_20261227-043253.jsonl")
META = _find("work/xai2027_draft4_en_kr_20261227/evidence/cross_engine_20261227-043253_meta.json")
SEEDS = _find("work/c3x_commentary_seeds_20261227/C3X_COMMENTARY_SEEDS.md")
DISPATCH = _find("work/dispatch_zaidi_kim_c3x_20261227/DISPATCH_NEXT.md")


def _row(engine_id: str, bestmove: str, scores, depth: int = 20, score_type: str = "cp") -> dict:
    """Build a minimal engine row with 1st/2nd lines for unit tests."""
    lines = []
    for idx, score in enumerate(scores):
        lines.append({"multipv": idx + 1, "depth": depth, "score_type": score_type,
                      "score_value": score, "score_bound": "", "pv": bestmove + " a7a6"})
    return {"engine_id": engine_id, "bestmove": bestmove, "depth": depth,
            "score_type": score_type, "score_value": scores[0], "lines": lines}


class TestRT1LabelInversion(unittest.TestCase):
    """RT-1: the 1881 meaning inversion of (!) must not leak into labels."""

    def test_parenthesised_exclamation_pre1881_is_blunder(self) -> None:
        verdict = c3x.resolve_annotation_label("(!)", 1857, "Chess Player's Chronicle Vol.1 p.4")
        self.assertEqual(verdict.meaning, "blunder")
        self.assertTrue(verdict.provenance_complete)
        self.assertFalse(verdict.guard_triggered)

    def test_parenthesised_exclamation_1881_is_best(self) -> None:
        verdict = c3x.resolve_annotation_label("(!)", 1881, "BCM 1881 p.23")
        self.assertEqual(verdict.meaning, "best")
        self.assertFalse(verdict.guard_triggered)

    def test_parenthesised_exclamation_without_provenance_is_unknown(self) -> None:
        verdict = c3x.resolve_annotation_label("(!)")
        self.assertEqual(verdict.meaning, "UNKNOWN")
        self.assertFalse(verdict.provenance_complete)
        self.assertTrue(verdict.guard_triggered)
        partial = c3x.resolve_annotation_label("(!)", 1875, None)
        self.assertEqual(partial.meaning, "UNKNOWN")
        self.assertTrue(partial.guard_triggered)

    def test_modern_symbols_and_pre1881_symbol_unknown(self) -> None:
        self.assertEqual(c3x.resolve_annotation_label("!!", 2026, "Chess Informant").meaning, "brilliant")
        self.assertEqual(c3x.resolve_annotation_label("?", 2026, "Chess Informant").meaning, "mistake")
        old = c3x.resolve_annotation_label("!", 1875, "Chess Player's Chronicle")
        self.assertEqual(old.meaning, "UNKNOWN")
        self.assertTrue(old.guard_triggered)

    def test_rt1_scan_rows_clean_and_triggered(self) -> None:
        clean = c3x.rt1_scan_position([_row("SF19", "h2h3", [27, -22])])
        self.assertEqual(clean["status"], "CLEAN")
        self.assertEqual(clean["evidence"]["symbols_found"], [])
        dirty = c3x.rt1_scan_position([{"engine_id": "SF19", "annotation": "!!"}])
        self.assertEqual(dirty["status"], "TRIGGERED")
        self.assertIn("symbol_label_present", dirty["triggered"])


class TestRT2DepthInversion(unittest.TestCase):
    """RT-2: late discovery / depth inversion guard."""

    def _strong_rows(self, spec: dict) -> dict:
        rows = {}
        for eng, (mv, scores, depth) in spec.items():
            rows[eng] = _row(eng, mv, scores, depth)
        return rows

    def test_same_family_depth_inversion_tie_triggered(self) -> None:
        rows = self._strong_rows({
            "SF19": ("d7e8", [608, 608], 38),
            "SF-dev-20261226": ("d7e7", [474, 474], 48),
            "Lc0-v0.33.0-rc0-dnnl": ("d7e7", [50, 50], 6),
            "Lc0-onnx-dml": ("d7e8", [114, 96], 11),
            "Komodo-Dragon": ("d7e8", [593, 585], 30),
            "Komodo-13.02": ("d7e8", [844, 697], 25),
        })
        out = c3x.rt2_late_discovery("XAI2027-TB2", rows)
        self.assertEqual(out["status"], "TRIGGERED")
        self.assertIn("depth_inversion_tie:stockfish", out["triggered"])
        self.assertIn("depth_inversion_tie:lc0", out["triggered"])
        self.assertNotIn("depth_inversion_tie:komodo", out["triggered"])

    def test_clean_when_families_agree(self) -> None:
        rows = self._strong_rows({
            "SF19": ("h2h3", [27, -22], 21),
            "SF-dev-20261226": ("h2h3", [28, -26], 22),
            "Lc0-v0.33.0-rc0-dnnl": ("h2h3", [33, -39], 5),
            "Lc0-onnx-dml": ("h2h3", [37, -61], 10),
            "Komodo-Dragon": ("h2h3", [72, -6], 17),
            "Komodo-13.02": ("h2h3", [62, 7], 18),
        })
        out = c3x.rt2_late_discovery("XAI2027-FIG1", rows)
        self.assertIn("archived_depth_below_floor", out["triggered"])
        self.assertIn("archived_gap_shrinks_at_deeper_search", out["triggered"])
        self.assertNotIn("depth_inversion_tie:stockfish", out["triggered"])

    def test_shallow_depth_and_archive_ratio(self) -> None:
        rows = self._strong_rows({
            "SF19": ("h2h3", [27, 15], 12),
            "SF-dev-20261226": ("h2h3", [28, -26], 22),
            "Lc0-v0.33.0-rc0-dnnl": ("h2h3", [33, -39], 5),
            "Lc0-onnx-dml": ("h2h3", [37, -61], 10),
            "Komodo-Dragon": ("h2h3", [72, -6], 17),
            "Komodo-13.02": ("h2h3", [62, 7], 18),
        })
        out = c3x.rt2_late_discovery("XAI2027-FIG1", rows)
        self.assertIn("shallow_depth:SF19", out["triggered"])
        ratio = out["evidence"]["archive"]["ratio"]
        self.assertLess(ratio, 0.75)
        self.assertEqual(out["evidence"]["archive"]["archived_gap_median_cp"], 101.5)


class TestMateAndCpGapsStayApart(unittest.TestCase):
    """Mate distances are not centipawns, and uniqueness needs a measured margin."""

    def test_winning_mate_over_losing_mate_is_a_positive_gap(self) -> None:
        self.assertGreater(c3x.line_gap(_row("SF19", "a2a3", [3, -2], score_type="mate"))["value"], 0)

    def test_uniqueness_is_not_claimed_from_negative_or_mate_gaps(self) -> None:
        # XAI2027-KPK1: four engines mate by either line, two rank the second line higher.
        rows = {e: _row(e, "c2c4", [1, 2], score_type="mate") for e in c3x.STRONG_ENGINE_IDS[:4]}
        rows.update({e: _row(e, "c2c4", [1810, 9876]) for e in c3x.STRONG_ENGINE_IDS[4:]})
        out = c3x.axis_counterfactual_uniqueness(rows, rows, [])["values"]
        self.assertEqual(out["uniqueness_verdict"], "CP_GAP_NOT_ESTABLISHED")

    def test_uniqueness_needs_a_positive_cp_gap_in_every_engine(self) -> None:
        rows = {e: _row(e, "c2c4", [90, 10]) for e in c3x.STRONG_ENGINE_IDS}
        self.assertEqual(c3x.axis_counterfactual_uniqueness(rows, rows, [])["values"]["uniqueness_verdict"],
                         "UNIQUE_BY_CP_GAP")
        rows[c3x.STRONG_ENGINE_IDS[0]] = _row(c3x.STRONG_ENGINE_IDS[0], "c2c4", [9, 12], score_type="mate")
        self.assertEqual(c3x.axis_counterfactual_uniqueness(rows, rows, [])["values"]["uniqueness_verdict"],
                         "CP_GAP_NOT_ESTABLISHED")

    def test_archive_ratio_ignores_mate_distances(self) -> None:
        rows = {e: _row(e, "h2h3", [90, 10]) for e in c3x.STRONG_ENGINE_IDS[:3]}
        rows.update({e: _row(e, "h2h3", [3, 4], score_type="mate") for e in c3x.STRONG_ENGINE_IDS[3:]})
        arch = c3x.rt2_late_discovery("XAI2027-FIG1", rows)["evidence"]["archive"]
        self.assertEqual(arch["current_gap_median_cp"], 80.0)

    def test_short_mate_distance_is_not_a_near_tie_in_centipawns(self) -> None:
        rows = {"SF19": _row("SF19", "a2a3", [3, 5], score_type="mate"),
                "SF-dev-20261226": _row("SF-dev-20261226", "b2b3", [4, 9], score_type="mate")}
        self.assertEqual(c3x.rt2_late_discovery("x", rows)["triggered"], ["depth_inversion_split:stockfish"])


class TestRT3BrilliantGuard(unittest.TestCase):
    """RT-3: brilliant label from separate conditions, not sacrifice alone."""

    def test_tie_blocks_brilliant(self) -> None:
        cond = c3x.BrilliantConditions("Ke8", 1.0, 0.0, 0.0, True, False, False, False, None)
        out = c3x.rt3_brilliant_guard(cond)
        self.assertEqual(out["label"], "NOT_BRILLIANT_TIE_BLOCKED")
        self.assertIn("tie_best_no_unique", out["triggered"])
        self.assertFalse(out["condition_flags"]["unique_no_tie"])

    def test_non_sacrifice_brilliant_candidate(self) -> None:
        cond = c3x.BrilliantConditions("h2h3", 1.0, 0.06, 0.0, False, False, False, False, None)
        out = c3x.rt3_brilliant_guard(cond)
        self.assertEqual(out["label"], "BRILLIANT_CANDIDATE_NON_SACRIFICE")
        self.assertTrue(out["condition_flags"]["human_hard"])
        self.assertTrue(out["condition_flags"]["unique_no_tie"])

    def test_already_winning_sacrifice_not_brilliant(self) -> None:
        cond = c3x.BrilliantConditions("c2c4", 1.0, 0.0, 0.0, False, True, True, False, None)
        out = c3x.rt3_brilliant_guard(cond)
        self.assertEqual(out["label"], "NOT_BRILLIANT_ALREADY_WINNING_SACRIFICE")
        self.assertIn("already_winning_sacrifice_not_brilliant", out["triggered"])

    def test_tablebase_non_alone_blocks_despite_gap(self) -> None:
        cond = c3x.BrilliantConditions("g6g7", 1.0, 0.05, 0.6, False, False, False, False, False)
        out = c3x.rt3_brilliant_guard(cond)
        self.assertEqual(out["label"], "NOT_BRILLIANT_NON_ALONE_BY_TABLEBASE")
        self.assertIn("tablebase_non_alone", out["triggered"])

    def test_capture_preference_split_contested(self) -> None:
        cond = c3x.BrilliantConditions("f6e4", 0.667, 0.06, 0.0, False, False, False, True, None)
        out = c3x.rt3_brilliant_guard(cond)
        self.assertEqual(out["label"], "BRILLIANT_CANDIDATE_CONTESTED")
        self.assertIn("capture_preference_split", out["triggered"])

    def test_easy_for_humans_blocked(self) -> None:
        cond = c3x.BrilliantConditions("e7e6", 1.0, 0.05, 1.0, False, False, False, False, None)
        out = c3x.rt3_brilliant_guard(cond)
        self.assertEqual(out["label"], "NOT_BRILLIANT_EASY_FOR_HUMANS")
        self.assertIn("human_difficulty_low", out["triggered"])


class TestRT4Saturation(unittest.TestCase):
    """RT-4: accuracy saturation and the missing-difficulty alert."""

    def test_historical_pair_probe(self) -> None:
        probe = c3x.rt4_historical_probe()
        self.assertEqual(probe["cp_drop"], 21.9)
        self.assertAlmostEqual(probe["win_percent_delta"], 2.01, places=2)
        self.assertAlmostEqual(probe["accuracy_percent"], 91.34, places=2)
        self.assertEqual(probe["flag"], "cp_saturation")

    def test_win_percent_and_accuracy_formula(self) -> None:
        self.assertAlmostEqual(c3x.lichess_win_percent(27), 52.48, places=2)
        self.assertAlmostEqual(c3x.lichess_win_percent(0), 50.0, places=2)
        self.assertAlmostEqual(c3x.lichess_accuracy(52.48, 48.0), 81.72, places=1)
        self.assertEqual(c3x.ep_bin(0.0), "best")
        self.assertEqual(c3x.ep_bin(0.045), "good")
        self.assertEqual(c3x.ep_bin(0.06), "inaccuracy")
        self.assertEqual(c3x.ep_bin(0.3), "blunder")

    def test_saturation_and_missing_difficulty_axis(self) -> None:
        rows = {
            "SF19": _row("SF19", "g4g5", [997, 10], 20),
            "SF-dev-20261226": _row("SF-dev-20261226", "g4g5", [723, 0], 20),
        }
        out = c3x.rt4_position_check(rows, maia_present=False)
        self.assertEqual(out["status"], "TRIGGERED")
        self.assertIn("win_percent_or_cp_saturation", out["triggered"])
        self.assertIn("DIFFICULTY_AXIS_MISSING", out["triggered"])
        out2 = c3x.rt4_position_check(rows, maia_present=True)
        self.assertNotIn("DIFFICULTY_AXIS_MISSING", out2["triggered"])

    def test_decoupling_pairs(self) -> None:
        summary = [
            {"position_id": "A", "accuracy_median": 99.4, "maia_support_rate": 0.0},
            {"position_id": "B", "accuracy_median": 100.0, "maia_support_rate": 1.0},
            {"position_id": "C", "accuracy_median": 50.0, "maia_support_rate": 0.0},
        ]
        pairs = c3x.rt4_decoupling_pairs(summary)
        self.assertEqual(len(pairs), 1)
        self.assertEqual({pairs[0]["a"], pairs[0]["b"]}, {"A", "B"})
        self.assertEqual(pairs[0]["flag"], "accuracy_difficulty_decoupling")


class TestSchemaAndDogfood(unittest.TestCase):
    """4-axis schema and the real 160-row dogfood run."""

    def test_schema_four_axes_never_folded(self) -> None:
        self.assertEqual(len(c3x.AXIS_SPECS), 4)
        self.assertEqual([s.axis_id for s in c3x.AXIS_SPECS],
                         ["objective_strength", "human_difficulty",
                          "counterfactual_uniqueness", "semantic_grounding"])
        for spec in c3x.AXIS_SPECS:
            self.assertFalse(spec.folded_into_scalar)
            self.assertTrue(spec.question)

    def test_dogfood_160_rows(self) -> None:
        if JSONL is None or META is None:
            self.skipTest("cross_engine inputs not found next to the script")
        result = c3x.run_dogfood(JSONL, META, SEEDS)
        self.assertEqual(result["schema"], c3x.SCHEMA)
        self.assertEqual(result["inputs"]["jsonl"]["rows"], 160)
        self.assertEqual(len(result["positions"]), 10)
        by_id = {rec["position_id"]: rec for rec in result["positions"]}
        for rec in result["positions"]:
            self.assertIsNone(rec["composite"])
            self.assertEqual(set(rec["axes"]), {"objective_strength", "human_difficulty",
                                                "counterfactual_uniqueness", "semantic_grounding"})
            self.assertEqual(set(rec["rt_verdicts"]), {"RT-1", "RT-2", "RT-3", "RT-4"})
            self.assertEqual(rec["rt_verdicts"]["RT-1"]["status"], "CLEAN")
        fig1 = by_id["XAI2027-FIG1"]
        self.assertEqual(fig1["axes"]["objective_strength"]["values"]["consensus_bestmove"], "h2h3")
        self.assertEqual(fig1["axes"]["objective_strength"]["values"]["consensus_count"], 6)
        self.assertEqual(fig1["axes"]["human_difficulty"]["values"]["tier_support_count"], 0)
        self.assertEqual(fig1["rt_verdicts"]["RT-3"]["label"], "BRILLIANT_CANDIDATE_NON_SACRIFICE")
        self.assertIn("archived_gap_shrinks_at_deeper_search", fig1["rt_verdicts"]["RT-2"]["triggered"])
        tb2 = by_id["XAI2027-TB2"]
        self.assertIn("SF19", tb2["axes"]["counterfactual_uniqueness"]["values"]["tie_engines"])
        self.assertIn("depth_inversion_tie:stockfish", tb2["rt_verdicts"]["RT-2"]["triggered"])
        self.assertEqual(tb2["rt_verdicts"]["RT-3"]["label"], "NOT_BRILLIANT_TIE_BLOCKED")
        kpk1 = by_id["XAI2027-KPK1"]
        warnings = kpk1["axes"]["counterfactual_uniqueness"]["values"]["scale_inversion_warnings"]
        self.assertIn("negative_gap:Lc0-v0.33.0-rc0-dnnl", warnings)
        self.assertEqual(kpk1["rt_verdicts"]["RT-3"]["label"], "NOT_BRILLIANT_ALREADY_WINNING")
        or2 = by_id["XAI2027-OR2"]
        self.assertEqual(or2["axes"]["objective_strength"]["values"]["consensus_bestmove"], "f6e4")
        self.assertEqual(or2["rt_verdicts"]["RT-3"]["label"], "BRILLIANT_CANDIDATE_CONTESTED")
        sc2 = by_id["XAI2027-SC2"]
        self.assertIn("Lc0-onnx-dml", sc2["axes"]["counterfactual_uniqueness"]["values"]["tie_engines"])
        pairs = {(p["a"], p["b"]) for p in result["rt4_decoupling_pairs"]}
        self.assertIn(("XAI2027-KPK1", "XAI2027-TB2"), pairs)
        self.assertIn(("XAI2027-OR1", "XAI2027-TB3"), pairs)

    def test_dogfood_commentary_seed_alignment_is_zero(self) -> None:
        if JSONL is None or META is None or SEEDS is None:
            self.skipTest("inputs not found")
        result = c3x.run_dogfood(JSONL, META, SEEDS)
        for rec in result["positions"]:
            alignment = rec["axes"]["semantic_grounding"]["values"]["seed_alignment"]
            self.assertEqual(alignment["seed_count"], 75)
            self.assertEqual(alignment["matched"], 0)


class TestCommentaryTagger(unittest.TestCase):
    """Deterministic utterance tagger over the 75 seed entries."""

    def test_parse_75_entries_and_denominators(self) -> None:
        if SEEDS is None:
            self.skipTest("C3X_COMMENTARY_SEEDS.md not found")
        entries = c3x.parse_commentary_seeds(SEEDS.read_text(encoding="utf-8"))
        self.assertEqual(len(entries), 75)
        statuses = [e.status for e in entries]
        self.assertEqual(statuses.count("FULL_SNIPPET"), 4)
        self.assertEqual(statuses.count("PARTIAL_SNIPPET"), 69)
        self.assertEqual(statuses.count("METADATA_ONLY"), 2)
        self.assertEqual(sum(len(e.quotes) for e in entries), 191)
        groups = [c3x.channel_group(e.entry_id) for e in entries]
        self.assertEqual(groups.count("KR"), 38)
        self.assertEqual(groups.count("EN"), 32)
        self.assertEqual(groups.count("BONUS"), 5)

    def test_commentary_aggregate_cues_and_rates(self) -> None:
        if SEEDS is None:
            self.skipTest("C3X_COMMENTARY_SEEDS.md not found")
        entries = c3x.parse_commentary_seeds(SEEDS.read_text(encoding="utf-8"))
        agg = c3x.aggregate_commentary(entries)
        overall = agg["buckets"]["overall"]
        self.assertEqual(overall["entries"], 75)
        self.assertEqual(overall["quotes"], 191)
        for cue in ("why_not", "human_eye", "only_move", "reversal"):
            self.assertEqual(overall["cue_quote_hits"][cue], 0)
        rates = c3x.commentary_rates(agg)
        self.assertEqual(rates[("status", "PARTIAL_SNIPPET")]["entries"], 69)
        self.assertEqual(rates[("status", "METADATA_ONLY")]["quotes"], 3)
        self.assertLessEqual(overall["axis_entry_hits"]["semantic_grounding"], 75)
        self.assertGreaterEqual(overall["axis_entry_hits"]["semantic_grounding"], 1)

    def test_tag_entry_detects_cue_phrase(self) -> None:
        entry = c3x.SeedEntry("CI-T01", "vid", "chessinside", "KO", "PARTIAL_SNIPPET", "제목",
                              ["사람 눈에는 이 수가 유일수이고 왜 안 되는가 역전이다"], [],
                              ["opening_plan"], "")
        tagged = c3x.tag_entry(entry)
        self.assertEqual(tagged["cue_quote_hits"]["human_eye"], 1)
        self.assertEqual(tagged["cue_quote_hits"]["only_move"], 1)
        self.assertEqual(tagged["cue_quote_hits"]["why_not"], 1)
        self.assertEqual(tagged["cue_quote_hits"]["reversal"], 1)
        self.assertEqual(tagged["group"], "KR")


class TestDispatchTsv(unittest.TestCase):
    """DISPATCH_NEXT.md -> O(1) TSV mirror."""

    def test_parse_tickets_and_rows(self) -> None:
        if DISPATCH is None:
            self.skipTest("DISPATCH_NEXT.md not found")
        md_text = DISPATCH.read_text(encoding="utf-8")
        tickets = c3x.parse_dispatch_tickets(md_text)
        self.assertEqual([t["id"] for t in tickets], ["DSP-001", "DSP-002", "DSP-003", "DSP-004", "DSP-005"])
        rows = c3x.build_dispatch_rows(tickets)
        ids = {row["ticket"]: row for row in rows}
        self.assertEqual(ids["DSP-001"]["input_id"], "youtube:TI7QeBuPCwk")
        self.assertEqual(ids["DSP-002"]["input_id"], "WhoSia/C3X@877d9bf8")
        self.assertEqual(ids["DSP-003"]["input_id"], "1TtzARTtgXFemVFzFV7ryl7trQetqOOxZ")
        self.assertEqual(ids["DSP-004"]["input_id"], "WhoSia/ChatGPT-Web-HWPX-MCP@5e26491")
        self.assertEqual(ids["DSP-005"]["input_id"], "server:BOOK-DCFR8U3IME")
        for row in rows:
            self.assertEqual(row["status"], "READY")
            self.assertTrue(row["verify_short"])
            self.assertNotIn("\t", row["verify_short"])
            self.assertLess(len(row["verify_short"]), 80)

    def test_tsv_shape_and_size(self) -> None:
        if DISPATCH is None:
            self.skipTest("DISPATCH_NEXT.md not found")
        tickets = c3x.parse_dispatch_tickets(DISPATCH.read_text(encoding="utf-8"))
        rows = c3x.build_dispatch_rows(tickets)
        tsv = c3x.build_dispatch_tsv(rows)
        lines = tsv.splitlines()
        self.assertEqual(lines[0].split("\t"), list(c3x.TSV_COLUMNS))
        self.assertEqual(len(lines), 6)
        self.assertEqual(len(set(row["ticket"] for row in rows)), 5)
        self.assertLessEqual(len(tsv.encode("utf-8")), 2048)
        archive = c3x.build_archive_tsv()
        self.assertEqual(archive.splitlines()[0].split("\t"), list(c3x.ARCHIVE_COLUMNS))
        self.assertEqual(len(archive.splitlines()), 1)

    def test_dispatch_bench_reduction(self) -> None:
        if DISPATCH is None:
            self.skipTest("DISPATCH_NEXT.md not found")
        tickets = c3x.parse_dispatch_tickets(DISPATCH.read_text(encoding="utf-8"))
        rows = c3x.build_dispatch_rows(tickets)
        tmp_dir = HERE / "_tmp_test"
        tmp_dir.mkdir(exist_ok=True)
        active = tmp_dir / "active.tsv"
        archive = tmp_dir / "archive.tsv"
        active.write_text(c3x.build_dispatch_tsv(rows), encoding="utf-8")
        archive.write_text(c3x.build_archive_tsv(), encoding="utf-8")
        try:
            bench = c3x.dispatch_bench(DISPATCH, active, archive)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        self.assertEqual(bench["source"]["bytes"], 7461)
        self.assertLess(bench["active"]["bytes"], 2048)
        self.assertGreater(bench["reduction"]["full_queue_bytes_pct"], 85.0)
        self.assertGreater(bench["reduction"]["single_row_lookup_bytes_pct"], 95.0)


class TestSelftest(unittest.TestCase):
    """The CLI selftest returns the historical fixture values."""

    def test_selftest(self) -> None:
        out = c3x.selftest()
        self.assertEqual(out["rt1_pre1881"], "blunder")
        self.assertEqual(out["rt1_1881"], "best")
        self.assertEqual(out["rt1_no_provenance"], "UNKNOWN")
        self.assertEqual(out["rt4_probe"]["flag"], "cp_saturation")
        self.assertTrue(math.isclose(out["rt4_probe"]["accuracy_percent"], 91.34, abs_tol=0.01))



class TestSacrificeClassifier(unittest.TestCase):
    """RT-3: real legal-capture SEE sacrifice detection separate from is_capture."""

    def test_dearer_attacker_can_be_the_right_one(self) -> None:
        """9...g5 gives a pawn: Nxg5 wins it, Bxg5 (cheapest attacker first) does not."""
        fen = "r2qk2r/1bppbppp/n3pB2/p7/1p1P4/2PQ1NP1/PP2PPBP/RN3RK1 b kq - 0 9"
        out = c3x.classify_sacrifice(fen, "g7g5")
        self.assertEqual((out["see_net_delta"], out["kind"]), (-1, "quiet_destination_sacrifice"))

    def test_greek_gift_capture_sacrifice(self) -> None:
        # Classic Bxh7+ where Kxh7 wins the bishop for a pawn (net -2)
        fen = "r1bq1rk1/pppn1ppp/4p3/3pP3/3P4/3B1N2/PPP2PPP/R1BQ1RK1 w - - 0 1"
        out = c3x.classify_sacrifice(fen, "d3h7", pv=["d3h7", "g8h7"])
        self.assertTrue(out["is_capture"])
        self.assertTrue(out["is_sacrifice"])
        self.assertEqual(out["kind"], "capture_sacrifice")
        self.assertEqual(out["see_net_delta"], -2)
        self.assertEqual(out["pv_status"], "accepted")

    def test_greek_gift_declined_on_ply2(self) -> None:
        fen = "r1bq1rk1/pppn1ppp/4p3/3pP3/3P4/3B1N2/PPP2PPP/R1BQ1RK1 w - - 0 1"
        out = c3x.classify_sacrifice(fen, "d3h7", pv=["d3h7", "g8h8"])
        self.assertTrue(out["is_sacrifice"])
        self.assertEqual(out["pv_status"], "declined")

    def test_quiet_destination_sacrifice(self) -> None:
        # Quiet Nd5 into pawn c6/e6? Use clean position: knight steps onto square attacked by pawn
        fen = "r1bqkbnr/pp3ppp/2p1p3/8/3P4/2N2N2/PPP2PPP/R1BQKB1R w KQkq - 0 1"
        out = c3x.classify_sacrifice(fen, "c3d5", pv=["c3d5", "c6d5"])
        self.assertFalse(out["is_capture"])
        self.assertTrue(out["is_sacrifice"])
        self.assertEqual(out["kind"], "quiet_destination_sacrifice")
        self.assertEqual(out["see_net_delta"], -3)
        self.assertEqual(out["pv_status"], "accepted")

    def test_equal_trade_is_not_sacrifice(self) -> None:
        # Bishop takes knight defended by pawn (net 0) — old is_capture proxy failed here
        fen = "r1bqkb1r/ppp2ppp/2n2n2/3p4/3P4/5N2/PPP2PPP/RNBQKB1R w KQkq - 0 1"
        # Move c1-g5? First give exact FEN with Bg5xf6
        fen2 = "r1bqkb1r/ppp2ppp/2n2n2/3p2B1/3P4/5N2/PPP2PPP/RN1QKB1R w KQkq - 0 1"
        out = c3x.classify_sacrifice(fen2, "g5f6", pv=["g5f6", "d8f6"])
        self.assertTrue(out["is_capture"])
        self.assertFalse(out["is_sacrifice"])
        self.assertEqual(out["kind"], "equal_trade")
        self.assertEqual(out["see_net_delta"], 0)

    def test_free_pawn_capture_is_not_sacrifice(self) -> None:
        # Hanging pawn captured cleanly (net +1)
        fen = "4k3/8/8/4p3/8/8/8/4Q2K w - - 0 1"
        out = c3x.classify_sacrifice(fen, "e1e5")
        self.assertTrue(out["is_capture"])
        self.assertFalse(out["is_sacrifice"])
        self.assertEqual(out["kind"], "material_gain")
        self.assertEqual(out["see_net_delta"], 1)

    def test_checkmate_capture_is_not_sacrifice(self) -> None:
        # Queen takes pawn delivering mate (Qxf7# protected by Bc4)
        fen = "r1bqk2r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 0 1"
        out = c3x.classify_sacrifice(fen, "h5f7")
        self.assertTrue(out["is_capture"])
        self.assertTrue(out["is_checkmate"])
        self.assertFalse(out["is_sacrifice"])
        self.assertEqual(out["kind"], "checkmate")

    def test_or2_hxg4_vs_ne4_flips_proxy_error(self) -> None:
        # Real dogfood position XAI2027-OR2:
        # old proxy marked hxg4=sacrifice and Ne4=non-sacrifice; SEE fixes both.
        fen = "r4rk1/5pp1/pp2pnb1/7p/P1BP2Pq/BQ2PP1P/6K1/R4R2 b - - 4 20"
        hxg4 = c3x.classify_sacrifice(fen, "h5g4", pv=["h5g4", "h3g4", "f6g4"])
        ne4 = c3x.classify_sacrifice(fen, "f6e4", pv=["f6e4", "a1a2", "e4g5"])
        self.assertTrue(hxg4["is_capture"])
        self.assertFalse(hxg4["is_sacrifice"])
        self.assertEqual(hxg4["kind"], "equal_trade")
        self.assertFalse(ne4["is_capture"])
        self.assertTrue(ne4["is_sacrifice"])
        self.assertEqual(ne4["kind"], "quiet_destination_sacrifice")
        self.assertEqual(ne4["see_net_delta"], -2)
        self.assertEqual(ne4["left_en_prise_other"]["square"], "f8")

    def test_sc2_later_trade_does_not_false_trigger(self) -> None:
        # Real dogfood position XAI2027-SC2: equal knight trade on ply 6-7 is NOT Na5 sacrifice
        fen = "r2q1rk1/1b2bppp/p1n1p3/1pnpP3/5P2/P1P2N2/1BBPQ1PP/R2N1RK1 b - - 0 1"
        out = c3x.classify_sacrifice(
            fen, "c6a5", pv=["c6a5", "d1f2", "a8c8", "d2d4", "c5e4", "f2e4", "d5e4"]
        )
        self.assertFalse(out["is_sacrifice"])
        self.assertEqual(out["kind"], "non_sacrifice")

    def test_tb1_already_hanging_piece_is_left_en_prise(self) -> None:
        # Real dogfood position XAI2027-TB1: Bd3 was already hanging before g6g7
        fen = "4b3/p7/6P1/1P6/7K/3Bk3/8/8 w - - 0 1"
        out = c3x.classify_sacrifice(fen, "g6g7", pv=["g6g7", "e8f7"])
        self.assertFalse(out["is_sacrifice"])
        self.assertIsNone(out["newly_exposed_other"])
        self.assertEqual(out["left_en_prise_other"]["square"], "d3")

    def test_newly_exposed_other_piece_accepted(self) -> None:
        # Moving rook a1->a2 leaves knight? Better: queen moves off guarding e4 rook -> Rxe4
        fen = "4r1k1/8/8/8/4R3/8/4Q3/6K1 w - - 0 1"
        out = c3x.classify_sacrifice(fen, "e2h2", pv=["e2h2", "e8e4"])
        self.assertFalse(out["is_capture"])
        self.assertTrue(out["is_sacrifice"])
        self.assertEqual(out["kind"], "newly_exposed_sacrifice")
        self.assertEqual(out["newly_exposed_other"]["square"], "e4")
        self.assertEqual(out["newly_exposed_other"]["see_delta"], -5)
        self.assertEqual(out["pv_status"], "accepted")

if __name__ == "__main__":
    unittest.main(verbosity=2)
