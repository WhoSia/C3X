"""Tests for the deterministic four-condition gate ablation (no engine, no LLM)."""
import unittest

import c3x_gate_ablation as abl


class GateAblationTests(unittest.TestCase):
    def test_four_condition_matrix(self):
        r = abl.ablation()
        self.assertEqual(r["conditions"], ["baseline", "hang_gate", "fact_grounding", "combined"])
        self.assertTrue(r["deterministic"])
        self.assertEqual(r["external_llm_calls"], 0)
        self.assertIsNone(r["engine"])
        expected = {
            "baseline": ((12, 0, 1), (0, 0, 3, 0)),
            "hang_gate": ((11, 1, 0), (2, 0, 3, 0)),
            "fact_grounding": ((12, 0, 1), (0, 2, 3, 0)),
            "combined": ((11, 1, 0), (2, 2, 3, 0)),
        }
        for cond, (cov, sent) in expected.items():
            g, s = r["coverage"][cond], r["sentences"][cond]
            got_cov = (g["covered_cells"], g["gated_cells"], g["hanging_cells_covered"])
            got_sent = (s["hang_plan_flagged"], s["false_claim_stripped"], s["true_kept"], s["control_alarms"])
            self.assertEqual(got_cov, cov, cond)
            self.assertEqual(got_sent, sent, cond)

    def test_bench_gold_counts_and_single_sentence(self):
        s = abl.ablation()["sentences"]["combined"]
        self.assertEqual((s["hang_plan_total"], s["false_claim_total"], s["true_total"], s["control_total"]),
                         (2, 2, 3, 3))
        self.assertEqual({i["sentences_split"] for i in s["items"]}, {1})
        labels = {i["id"]: i["label"] for i in s["items"]}
        self.assertEqual(labels["plan_en"], "BLUNDER_HANGS_ABSTAIN")
        self.assertEqual(labels["plan_ko"], "BLUNDER_HANGS_ABSTAIN")

    def test_real_move_layer_and_fact_grounding_na(self):
        r = abl.ablation()["real_moves"]
        b, h = r["baseline"], r["hang_gate"]
        self.assertEqual((b["moves"], b["positive"], b["hanging_positive_remaining"]), (357, 188, 2))
        self.assertEqual((h["positive"], h["gated"], h["hanging_positive_remaining"]), (186, 2, 0))
        self.assertEqual(r["fact_grounding"]["status"], "N/A")

    def test_official_counts_unchanged_in_baseline(self):
        c = abl.ablation()["coverage"]
        self.assertEqual(c["baseline"]["per_phase"]["middlegame"], {"COVERED": 1, "UNCOVERED": 7})
        self.assertEqual(c["hang_gate"]["per_phase"]["middlegame"], {"GATED": 1, "UNCOVERED": 7})


if __name__ == "__main__":
    unittest.main()
