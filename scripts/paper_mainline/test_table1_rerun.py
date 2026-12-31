"""Offline checks of the Table 1 re-run: inputs, and the stored result (no engine)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research/paper_mainline"))

import table1_rerun as T  # noqa: E402


class Table1Rerun(unittest.TestCase):
    def test_inputs_are_legal_and_codes_match(self):
        T.check_inputs()

    def test_stored_run_matches_archived_values(self):
        out = json.loads((ROOT / "research/paper_mainline/table1_rerun_20261231.json").read_text(encoding="utf-8"))
        self.assertEqual(out["schema"], "c3x-table1-rerun-v1")
        self.assertTrue(out["engine"]["bench_pass"] and out["engine"]["capability"]["pass"])
        self.assertTrue(out["engine"]["sha256_matches_manifest"])
        self.assertEqual(out["rows"]["advantage_cp"], T.ARCHIVED["advantage"])
        self.assertEqual(out["rows"]["Ng4_forbidden_cp"], T.ARCHIVED["Ng4"])
        self.assertEqual(out["rows"]["noise_cp"], T.ARCHIVED["noise"])
        self.assertEqual(out["rows"]["b3_forbidden_cp"][out["depths"].index(12)], T.ARCHIVED["b3_depth12"])
        self.assertEqual(out["verdicts"]["Ng4"]["status"], "EXPLAINS")


if __name__ == "__main__":
    unittest.main()
