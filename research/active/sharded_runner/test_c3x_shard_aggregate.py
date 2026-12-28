"""Offline tests for c3x_shard_aggregate.py using synthetic shard files.

Covers: four-shard normal split, restart duplicates, mode-mix fail-closed,
missing-cap F5, G1 360-game interim integrity without an efficacy look, the
720-game sample-size line, exploratory Wilson CIs / engineering agreement /
novel Top-K, schema failures and the CLI writer.
"""
import json
import tempfile
import unittest
from pathlib import Path

import c3x_shard_aggregate as A

FEN_TMPL = "8/8/8/8/8/8/8/K{n} w - - 0 1"


def exp_row(game_id, engine_id, fen, bestmove, loss_cp, kind="MISTAKE"):
    """One exploratory shard row."""
    return {"schema": "c3x-shard-row-v1", "mode": "exploratory_unpatched", "game_id": game_id,
            "engine_id": engine_id, "uci_name": "Stockfish " + engine_id, "sha256": "a" * 64,
            "bench": None, "depth": 18, "status": "ok", "fen": fen, "ply": 24,
            "bestmove": bestmove, "loss_cp": loss_cp, "kind_exploratory": kind, "block": 1}


def g1_row(game_id, block, silent=False, status="ok", bench16=2593605, bench17=2030154):
    """One g1_strict shard row with valid pins and PGN metadata."""
    return {"schema": "c3x-shard-row-v1", "mode": "g1_strict", "game_id": game_id,
            "engine_id": "SF16-patched", "uci_name": "Stockfish 16", "sha256": "b" * 64,
            "bench": bench16, "depth": 20, "status": status, "block": block,
            "event": "Test Open 2015", "round": "1", "white": "A", "black": "B", "result": "1-0",
            "fen": FEN_TMPL.format(n=1), "ply": 30, "silent": silent,
            "engines": {"sf16": {"bench": bench16, "sha256": "b" * 64, "can_forbid": True},
                        "sf17": {"bench": bench17, "sha256": "c" * 64, "can_forbid": True}}}


def write_shard(directory, stem, rows, mode):
    """Write <stem>.jsonl plus its summary sidecar with the declared mode."""
    Path(directory, stem + ".jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    summary = {"schema": "c3x-shard-summary-v1", "mode": mode, "rows_total": len(rows)}
    Path(directory, stem + "_summary.json").write_text(json.dumps(summary), encoding="utf-8")


def exploratory_fixture(directory):
    """4 shards, 8 games, 2 engines per game; 6 games agree on bestmove, 2 differ."""
    rows_by_shard = {0: [], 1: [], 2: [], 3: []}
    for i in range(8):
        fen = FEN_TMPL.format(n=i)
        agree = i < 6
        best_dev = "e2e4" if agree else "d2d4"
        rows_by_shard[i // 2].append(exp_row(f"g{i:02d}", "SF19", fen, "e2e4", 100 + i, "MISTAKE"))
        rows_by_shard[i // 2].append(exp_row(f"g{i:02d}", "SF-dev-20261226", fen, best_dev,
                                             120 + i, "MISTAKE" if i < 4 else "INACCURACY"))
    for shard, rows in rows_by_shard.items():
        write_shard(directory, f"exploratory_unpatched_shard_{shard:02d}_of_04", rows, "exploratory_unpatched")


class AggregateTests(unittest.TestCase):
    def test_wilson_bounds(self):
        self.assertEqual(A.wilson(0, 0), [0.0, 1.0])
        self.assertAlmostEqual(A.wilson(0, 10)[1], 0.2775, places=3)
        low, high = A.wilson(84, 84)
        self.assertGreater(low, 0.95)
        self.assertEqual(high, 1.0)

    def test_fen4_takes_first_four_fields(self):
        self.assertEqual(A.fen4("8/8/8/8/8/8/8/K7 w - - 0 1"), "8/8/8/8/8/8/8/K7 w - -")
        self.assertEqual(A.fen4(""), "")

    def test_four_shards_normal_split_with_stats_and_novel_topk(self):
        with tempfile.TemporaryDirectory() as tmp:
            exploratory_fixture(tmp)
            stored = Path(tmp) / "stored.json"
            stored.write_text(json.dumps({"rows": [{"fen": FEN_TMPL.format(n=0)}]}), encoding="utf-8")
            code, report = A.build_report(Path(tmp), [], [stored], 5)
        self.assertEqual(code, 0)
        self.assertEqual(report["status"], "OK")
        self.assertEqual(report["mode"], "exploratory_unpatched")
        self.assertEqual(report["totals"], {"files": 4, "rows_read": 16, "rows_unique": 16, "duplicate_keys": 0})
        exp = report["exploratory"]
        self.assertEqual(exp["rows_ok"], 16)
        self.assertEqual(exp["kinds"], {"MISTAKE": 12, "INACCURACY": 4})
        self.assertEqual(exp["mistake_share"]["k"], 12)
        self.assertEqual(exp["mistake_share"]["n"], 16)
        self.assertEqual(sorted(exp["per_engine"]), ["SF-dev-20261226", "SF19"])
        agree = exp["agreement"]
        self.assertEqual(agree["positions_multi_engine"], 8)
        self.assertEqual(agree["bestmove_agree"]["k"], 6)
        self.assertEqual(agree["bestmove_agree"]["n"], 8)
        self.assertEqual(len(agree["disagreements_top"]), 2)
        self.assertEqual(exp["novel"]["stored_fens"], 1)
        self.assertEqual(exp["novel"]["novel_rows"], 14)
        self.assertEqual(len(exp["novel"]["top_k"]), 5)
        losses = [abs(item["loss_cp"]) for item in exp["novel"]["top_k"]]
        self.assertEqual(losses, sorted(losses, reverse=True))

    def test_restart_duplicate_is_counted_and_dropped(self):
        with tempfile.TemporaryDirectory() as tmp:
            exploratory_fixture(tmp)
            path = Path(tmp) / "exploratory_unpatched_shard_00_of_04.jsonl"
            with path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(exp_row("g00", "SF19", FEN_TMPL.format(n=0), "e2e4", 100, "MISTAKE")) + "\n")
            code, report = A.build_report(Path(tmp), [], [], 5)
        self.assertEqual(code, 0)
        self.assertEqual(report["totals"]["rows_read"], 17)
        self.assertEqual(report["totals"]["rows_unique"], 16)
        self.assertEqual(report["totals"]["duplicate_keys"], 1)
        self.assertEqual(report["duplicates"]["dropped"], 1)

    def test_mode_mix_is_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            exploratory_fixture(tmp)
            write_shard(tmp, "g1_strict_blocks_01-01", [g1_row("x00", 1)], "g1_strict")
            code, report = A.build_report(Path(tmp), [], [], 5)
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "FAIL_MODE_MIX")
        self.assertEqual(report["mode_check"]["modes"], ["exploratory_unpatched", "g1_strict"])
        self.assertIsNone(report["g1"])
        self.assertIsNone(report["exploratory"])

    def test_unknown_mode_and_sidecar_mismatch_are_schema_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = exp_row("g00", "SF19", FEN_TMPL.format(n=0), "e2e4", 100, "MISTAKE")
            bad["mode"] = "mystery"
            write_shard(tmp, "mystery", [bad], "mystery")
            code, report = A.build_report(Path(tmp), [], [], 5)
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "FAIL_SCHEMA")
        with tempfile.TemporaryDirectory() as tmp:
            write_shard(tmp, "mixed", [exp_row("g00", "SF19", FEN_TMPL.format(n=0), "e2e4", 100, "MISTAKE")], "g1_strict")
            code2, report2 = A.build_report(Path(tmp), [], [], 5)
        self.assertEqual(code2, 1)
        self.assertEqual(report2["status"], "FAIL_SCHEMA")

    def test_broken_json_line_is_schema_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "bad.jsonl").write_text("{not json}\n", encoding="utf-8")
            code, report = A.build_report(Path(tmp), [], [], 5)
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "FAIL_SCHEMA")
        self.assertTrue(report["parse_errors"])

    def test_empty_folder_is_schema_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, report = A.build_report(Path(tmp), [], [], 5)
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "FAIL_SCHEMA")

    def _block_rows(self, block, per_block=60):
        return [g1_row(f"g{block:02d}-{i:03d}", block) for i in range(per_block)]

    def _g1_rows(self, blocks=6, per_block=60, start_block=1):
        rows = []
        for block in range(start_block, start_block + blocks):
            rows += self._block_rows(block, per_block)
        return rows

    def test_g1_interim_360_integrity_without_efficacy_look(self):
        rows = self._g1_rows()
        with tempfile.TemporaryDirectory() as tmp:
            write_shard(tmp, "g1_strict_blocks_01-06", rows, "g1_strict")
            code, report = A.build_report(Path(tmp), [], [], 5)
            brief = A.render_brief(report)
        self.assertEqual(code, 0)
        self.assertEqual(report["status"], "OK")
        g1 = report["g1"]
        self.assertEqual(g1["stage"], "interim_360")
        self.assertEqual(g1["games"], 360)
        self.assertTrue(g1["integrity_pass"])
        self.assertNotIn("sample_size", g1)
        self.assertIn("WITHHELD", g1["efficacy_look"])
        self.assertNotIn("silent", brief.lower())

    def test_g1_rows_from_an_engine_not_shown_to_forbid_fail_integrity(self):
        rows = self._g1_rows()
        del rows[7]["engines"]["sf16"]["can_forbid"]
        with tempfile.TemporaryDirectory() as tmp:
            write_shard(tmp, "g1_strict_blocks_01-06", rows, "g1_strict")
            code, report = A.build_report(Path(tmp), [], [], 5)
        self.assertEqual((code, report["status"]), (1, "HOLD_INTEGRITY"))
        self.assertEqual([c["name"] for c in report["g1"]["checks"] if not c["ok"]], ["engine_bench_pin"])

    def test_g1_interim_bench_mismatch_and_duplicates_fail_integrity(self):
        rows = self._g1_rows()
        rows[5]["engines"]["sf17"]["bench"] = 1
        with tempfile.TemporaryDirectory() as tmp:
            write_shard(tmp, "g1_strict_blocks_01-06", rows, "g1_strict")
            code, report = A.build_report(Path(tmp), [], [], 5)
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "HOLD_INTEGRITY")
        failed = [c["name"] for c in report["g1"]["checks"] if not c["ok"]]
        self.assertEqual(failed, ["engine_bench_pin"])
        rows2 = self._g1_rows()
        rows2.append(dict(rows2[0]))
        with tempfile.TemporaryDirectory() as tmp:
            write_shard(tmp, "g1_strict_blocks_01-06", rows2, "g1_strict")
            code2, report2 = A.build_report(Path(tmp), [], [], 5)
        self.assertEqual(code2, 1)
        self.assertEqual(report2["status"], "HOLD_INTEGRITY")
        failed2 = [c["name"] for c in report2["g1"]["checks"] if not c["ok"]]
        self.assertEqual(failed2, ["duplicate_game_ids"])

    def test_g1_block_over_60_fails_block_size(self):
        rows = self._g1_rows()
        moved = rows.pop(0)
        moved["block"] = 2
        rows.append(moved)
        with tempfile.TemporaryDirectory() as tmp:
            write_shard(tmp, "g1_strict_blocks_01-06", rows, "g1_strict")
            code, report = A.build_report(Path(tmp), [], [], 5)
        self.assertEqual(code, 1)
        failed = [c["name"] for c in report["g1"]["checks"] if not c["ok"]]
        self.assertIn("block_size", failed)

    def test_g1_missing_cap_f5_boundary(self):
        ok_rows = self._g1_rows()
        rows_5pct = [dict(r) for r in ok_rows]
        for i in range(18):
            rows_5pct[i]["status"] = "engine_error"
        with tempfile.TemporaryDirectory() as tmp:
            write_shard(tmp, "g1_strict_blocks_01-06", rows_5pct, "g1_strict")
            code, report = A.build_report(Path(tmp), [], [], 5)
        self.assertEqual(code, 0)
        self.assertTrue(report["missing"]["cap_ok"])
        self.assertAlmostEqual(report["missing"]["missing_share"], 0.05)
        rows_over = [dict(r) for r in ok_rows]
        for i in range(19):
            rows_over[i]["status"] = "engine_error"
        with tempfile.TemporaryDirectory() as tmp:
            write_shard(tmp, "g1_strict_blocks_01-06", rows_over, "g1_strict")
            code2, report2 = A.build_report(Path(tmp), [], [], 5)
        self.assertEqual(code2, 1)
        self.assertEqual(report2["status"], "HOLD_F5")
        self.assertFalse(report2["missing"]["cap_ok"])

    def test_g1_final_720_sample_size_and_refutation_floor(self):
        rows = self._g1_rows(blocks=12)
        for i in range(84):
            rows[i]["silent"] = True
        with tempfile.TemporaryDirectory() as tmp:
            write_shard(tmp, "g1_strict_blocks_01-12", rows, "g1_strict")
            code, report = A.build_report(Path(tmp), [], [], 5)
        self.assertEqual(code, 0)
        g1 = report["g1"]
        self.assertEqual(g1["stage"], "final_720")
        self.assertEqual(g1["sample_size"]["refutations"], 720)
        self.assertTrue(g1["sample_size"]["refutations_ge_150"])
        self.assertEqual(g1["sample_size"]["silent_rows"], 84)
        self.assertTrue(g1["sample_size"]["silent_stop_84_reached"])
        few = [dict(r) for r in rows]
        for i in range(620):
            few[i]["status"] = "no_refutation"
        with tempfile.TemporaryDirectory() as tmp:
            write_shard(tmp, "g1_strict_blocks_01-12", few, "g1_strict")
            code2, report2 = A.build_report(Path(tmp), [], [], 5)
        self.assertEqual(code2, 1)
        self.assertEqual(report2["status"], "HOLD_INTEGRITY")
        self.assertFalse(report2["g1"]["sample_size"]["refutations_ge_150"])

    def test_cli_main_writes_report_and_brief(self):
        with tempfile.TemporaryDirectory() as tmp:
            exploratory_fixture(tmp)
            code = A.main(["--results-dir", tmp, "--out-dir", tmp, "--stored"])
            report = json.loads(Path(tmp, "AGGREGATE_REPORT.json").read_text(encoding="utf-8"))
            brief = Path(tmp, "AGGREGATE_BRIEF.md").read_text(encoding="utf-8")
        self.assertEqual(code, 0)
        self.assertEqual(report["status"], "OK")
        self.assertEqual(report["outputs"]["brief"], "AGGREGATE_BRIEF.md")
        self.assertIn("status: **OK**", brief)
        self.assertIn("exploratory_unpatched", brief)


if __name__ == "__main__":
    unittest.main()
