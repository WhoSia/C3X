"""Offline check of the Table 1 re-run inputs (no engine, no stored result)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research/paper_mainline"))

import table1_rerun as T  # noqa: E402


class Table1Rerun(unittest.TestCase):
    def test_inputs_are_legal_and_codes_match(self):
        T.check_inputs()

    def test_archived_values_have_four_depths(self):
        for key in ("advantage", "Ng4", "noise"):
            self.assertEqual(len(T.ARCHIVED[key]), 4)


if __name__ == "__main__":
    unittest.main()
