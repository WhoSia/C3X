"""Tests for the C3X-H2 dry-run harness and validator (h2_role_separation.py).

Positive controls: exact Fisher p-values against published tables, the three
deterministic synthetic scenarios, and a reproducibility check of the fixtures.
Negative controls: the validator must catch sample and axis leakage, flipped
labels (verdict or kept tampered away from the raw ban-test numbers), and
degenerate inputs (empty rows, bad tier counts, duplicates, illegal pairs,
failed gates, malformed measurements).
"""
import copy
import json
import unittest

import h2_role_separation as H


class FisherExactTests(unittest.TestCase):
    def test_known_two_sided_values(self):
        # Figures match scipy.stats.fisher_exact(..., alternative="two-sided").
        anchors = {
            (3, 1, 1, 3): 0.48571428571428565,
            (10, 0, 0, 10): 1.082508822446903e-05,
            (50, 50, 50, 50): 1.0,
            (80, 20, 20, 80): 6.753923694513967e-18,
            (1, 9, 11, 3): 0.0027594561852200836,
            (0, 60, 0, 140): 1.0,
        }
        for (a, b, c, d), want in anchors.items():
            got = H.fisher_exact(a, b, c, d)["p_two_sided"]
            self.assertAlmostEqual(got, want, delta=max(1e-15, abs(want) * 1e-9), msg=str((a, b, c, d)))

    def test_symmetric_in_swapping_rows_and_columns(self):
        p = H.fisher_exact(7, 3, 2, 8)["p_two_sided"]
        self.assertAlmostEqual(p, H.fisher_exact(2, 8, 7, 3)["p_two_sided"], places=15)
        self.assertAlmostEqual(p, H.fisher_exact(3, 7, 8, 2)["p_two_sided"], places=15)

    def test_rejects_non_integer_or_negative_cells(self):
        for bad in ((-1, 2, 3, 4), (1.5, 2, 3, 4), ("1", 2, 3, 4), (True, 2, 3, 4)):
            with self.assertRaises(ValueError):
                H.fisher_exact(*bad)


class ReadingTests(unittest.TestCase):
    def test_three_readings(self):
        self.assertEqual(H.read_table(50, 50, 50, 50)["reading"], "SEPARATION")
        self.assertEqual(H.read_table(80, 20, 20, 80)["reading"], "COUPLED")
        self.assertEqual(H.read_table(0, 60, 0, 140)["reading"], "DEGENERATE")

    def test_alpha_boundary_decides_coupled_against_all_positive_cells(self):
        # (3,1,1,3) has p = 0.4857 and no empty cell.
        self.assertEqual(H.read_table(3, 1, 1, 3, alpha=0.05)["reading"], "SEPARATION")
        self.assertEqual(H.read_table(3, 1, 1, 3, alpha=0.6)["reading"], "COUPLED")
        # (80,20,20,80) is significant but an alpha below its p flips it.
        self.assertEqual(H.read_table(80, 20, 20, 80, alpha=1e-20)["reading"], "SEPARATION")

    def test_empty_cell_with_non_significant_p_is_degenerate_not_separation(self):
        out = H.read_table(0, 60, 0, 140)
        self.assertEqual(out["reading"], "DEGENERATE")
        self.assertEqual(out["fisher"]["p_two_sided"], 1.0)


class SyntheticFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = H.synthetic_batch("separation")

    def test_fixture_is_deterministic(self):
        again = H.synthetic_batch("separation")
        self.assertEqual(json.dumps(self.base, sort_keys=True), json.dumps(again, sort_keys=True))

    def test_base_batch_validates_and_reads_separation(self):
        self.assertEqual(H.validate_batch(self.base, require_n=H.N_REGISTERED), [])
        s = H.summarize(self.base)
        self.assertEqual(s["table_oriented"], [[50, 50], [50, 50]])
        self.assertEqual(s["reading"], "SEPARATION")
        self.assertEqual(s["fisher"]["p_two_sided"], 1.0)
        self.assertIsNone(s["composite"])
        self.assertEqual(s["n"], 200)
        self.assertEqual(H.verify_reading_prose(s)["reading"], "SEPARATION")

    def test_coupled_and_degenerate_scenarios(self):
        coupled = H.summarize(H.synthetic_batch("coupled"))
        self.assertEqual(coupled["table_oriented"], [[80, 20], [20, 80]])
        self.assertEqual(coupled["reading"], "COUPLED")
        self.assertLess(coupled["fisher"]["p_two_sided"], H.ALPHA)
        self.assertLess(coupled["cluster_bootstrap"]["ci"][0], coupled["cluster_bootstrap"]["stat"])
        self.assertGreater(coupled["cluster_bootstrap"]["ci"][1], coupled["cluster_bootstrap"]["stat"])
        deg = H.summarize(H.synthetic_batch("degenerate"))
        self.assertEqual(deg["table_oriented"], [[0, 60], [0, 140]])
        self.assertEqual(deg["reading"], "DEGENERATE")
        self.assertIsNone(deg["cluster_bootstrap"]["ci"])

    def test_dry_run_passes_all_scenarios(self):
        out = H.dry_run()
        self.assertTrue(out["ok"])
        self.assertEqual(set(out["scenarios"]), {"separation", "coupled", "degenerate"})
        for name, res in out["scenarios"].items():
            self.assertTrue(res["valid"], (name, res["issues"]))
            self.assertEqual(res["summary"]["reading"], res["expected_reading"])

    def test_raw_numbers_rejudge_to_the_stored_verdict_and_rows_are_unique(self):
        rows = self.base["rows"]
        self.assertEqual(len({r["position_id"] for r in rows}), 200)
        self.assertEqual(len({r["fen"] for r in rows}), 200)
        self.assertEqual(len({r["game_id"] for r in rows}), 200)
        for row in rows:
            de = row["delta_e"]
            self.assertEqual(H.R.judge(de["gap_cp"], de["blocked_cp"], de["bands_cp"])["status"], de["verdict"])
            self.assertFalse(de["recapture"])
            counts = row["delta_p"]["tier_top1"]
            self.assertEqual(set(counts), set(H.TIERS))
            self.assertTrue(all(type(v) is int and 0 <= v <= 10 for v in counts.values()))

    def test_labels_are_recomputed_from_raw_fields(self):
        rows = self.base["rows"]
        present = [r for r in rows if H.delta_e_present(r)]
        low = [r for r in rows if H.maia_low(r)]
        self.assertEqual(len(present), 100)
        self.assertEqual(len(low), 100)
        # Boundary of the low-support rule: 4 of 20 is low, 5 is high.
        r = copy.deepcopy(rows[0])
        r["delta_p"]["tier_top1"]["1500"], r["delta_p"]["tier_top1"]["1900"] = 2, 2
        self.assertTrue(H.maia_low(r))
        r["delta_p"]["tier_top1"]["1900"] = 3
        self.assertFalse(H.maia_low(r))


class NegativeControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = H.synthetic_batch("separation")
        cls.exposed_ids, cls.exposed_fens = H.exposed_sample()
        assert cls.exposed_ids and cls.exposed_fens
        cls.explains_index = next(i for i, r in enumerate(cls.base["rows"]) if H.delta_e_present(r))

    def broken(self, mutate):
        batch = copy.deepcopy(self.base)
        mutate(batch)
        return H.validate_batch(batch)

    def assertCaught(self, mutate, code):
        issues = self.broken(mutate)
        self.assertTrue(any(code in s for s in issues), "%s not in %r" % (code, issues))

    # --- leakage ----------------------------------------------------------
    def test_exposed_prior_sample_id_is_leakage(self):
        self.assertIn("critical200-000", self.exposed_ids)
        self.assertCaught(lambda b: b["rows"][0].__setitem__("position_id", "critical200-000"),
                          "leakage_exposed_id")

    def test_exposed_prior_sample_fen_is_leakage(self):
        own_fen = self.base["rows"][0]["fen"]
        old_pair = self.base["rows"][0]["pair"]
        self.assertNotIn(own_fen, self.exposed_fens)
        self.assertCaught(lambda b: b["rows"][0].__setitem__("fen", sorted(self.exposed_fens)[0]),
                          "leakage_exposed_fen")

    def test_cross_axis_field_is_leakage(self):
        self.assertCaught(lambda b: b["rows"][0]["delta_p"].__setitem__("verdict", "EXPLAINS"),
                          "leakage_cross_axis")
        self.assertCaught(lambda b: b["rows"][0]["delta_e"].__setitem__("tier_top1", {}),
                          "leakage_cross_axis")

    def test_non_null_composite_is_leakage(self):
        self.assertCaught(lambda b: b["rows"][0].__setitem__("composite", 0.5),
                          "leakage_composite_not_null")
        self.assertCaught(lambda b: b.__setitem__("composite", 0.5),
                          "leakage_composite_not_null")

    def test_unexpected_field_is_leakage(self):
        self.assertCaught(lambda b: b["rows"][0].__setitem__("combined_score", 1),
                          "leakage_unexpected_field")
        self.assertCaught(lambda b: b["rows"][0]["delta_p"].__setitem__("selection_rate", 0.5),
                          "leakage_unexpected_field")

    # --- flipped labels ---------------------------------------------------
    def test_flipped_verdict_is_caught(self):
        i = self.explains_index

        def flip(b):
            de = b["rows"][i]["delta_e"]
            de["verdict"] = "NO_RESOLVED_EFFECT" if de["verdict"] == "EXPLAINS" else "EXPLAINS"
        self.assertCaught(flip, "flipped_label verdict")

    def test_tampered_kept_is_caught(self):
        def tamper(b):
            b["rows"][self.explains_index]["delta_e"]["kept"] = 0.99
        self.assertCaught(tamper, "flipped_label kept")

    def test_blocked_equals_gap_contradicts_explains(self):
        def wipe(b):
            de = b["rows"][self.explains_index]["delta_e"]
            de["blocked_cp"] = list(de["gap_cp"])
        self.assertCaught(wipe, "flipped_label verdict")

    # --- degenerate inputs ------------------------------------------------
    def test_empty_and_short_batches(self):
        self.assertCaught(lambda b: b.__setitem__("rows", []), "degenerate_empty_no_rows")
        self.assertCaught(lambda b: b.__setitem__("rows", b["rows"][:1]), "degenerate_row_count")

    def test_registered_n_is_enforced_on_request(self):
        issues = H.validate_batch(self.base, require_n=199)
        self.assertTrue(any("degenerate_row_count" in s for s in issues), issues)

    def test_bad_tier_counts(self):
        for bad in (5.0, 11, -1, "5", None, True):
            self.assertCaught(lambda b, bad=bad: b["rows"][0]["delta_p"]["tier_top1"].__setitem__("1500", bad),
                              "degenerate_tiers")
        self.assertCaught(lambda b: b["rows"][0]["delta_p"]["tier_top1"].pop("1500"), "degenerate_tiers")
        self.assertCaught(lambda b: b["rows"][0]["delta_p"]["tier_top1"].__setitem__("2100", 0),
                          "degenerate_tiers")

    def test_duplicates_are_caught(self):
        self.assertCaught(lambda b: b["rows"][1].__setitem__("position_id", b["rows"][0]["position_id"]),
                          "duplicate_position_id")
        self.assertCaught(lambda b: b["rows"][1].__setitem__("game_id", b["rows"][0]["game_id"]),
                          "duplicate_game_id")
        self.assertCaught(lambda b: b["rows"][1].__setitem__("fen", b["rows"][0]["fen"]),
                          "duplicate_fen")

    def test_illegal_or_identical_pair(self):
        self.assertCaught(lambda b: b["rows"][0].__setitem__("pair", ["a1a1", b["rows"][0]["pair"][1]]),
                          "degenerate_pair")
        self.assertCaught(lambda b: b["rows"][0].__setitem__("pair", [b["rows"][0]["pair"][0]] * 2),
                          "degenerate_pair_same_move")
        self.assertCaught(lambda b: b["rows"][0].__setitem__("pair", ["e2e5", "e2e4"]),
                          "degenerate_pair_illegal")
        self.assertCaught(lambda b: b["rows"][0].__setitem__("fen", "not a fen"),
                          "degenerate_fen_invalid")

    def test_recapture_is_not_excluded(self):
        self.assertCaught(lambda b: b["rows"][0]["delta_e"].__setitem__("recapture", True),
                          "recapture_not_excluded")

    def test_failed_gates(self):
        self.assertCaught(lambda b: b["gates"].__setitem__("bench", 0), "gate_bench")
        self.assertCaught(lambda b: b["gates"].__setitem__("capability", False), "gate_capability")
        self.assertCaught(lambda b: b["gates"].__setitem__("repeat_first_three_identical", False),
                          "gate_repeat_first_three")
        self.assertCaught(lambda b: b.pop("gates"), "gate_missing")

    def test_malformed_measurements_and_verdicts(self):
        self.assertCaught(lambda b: b["rows"][0]["delta_e"].__setitem__("gap_cp", [1, 2]),
                          "degenerate_measurement_shape")
        self.assertCaught(lambda b: b["rows"][0]["delta_e"].__setitem__("verdict", "MAYBE"),
                          "invalid_verdict")
        self.assertCaught(lambda b: b["rows"][0]["delta_e"].__setitem__("bands_cp", [999, 999, 999, 999]),
                          "degenerate_pair_not_separated")

    def test_summarize_raises_on_invalid_batch(self):
        batch = copy.deepcopy(self.base)
        batch["rows"][0]["composite"] = 1.0
        with self.assertRaises(H.Invalid) as ctx:
            H.summarize(batch)
        self.assertTrue(any("leakage_composite_not_null" in s for s in ctx.exception.issues))


if __name__ == "__main__":
    unittest.main()
