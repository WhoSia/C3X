"""Regression tests for two 2026-12-30 corrections to the 2026-12-28 research notes.

The XAI 2027 REV2 audit found two prose counts that disagreed with the data the notes
themselves point at. Both notes are fixed; these tests recompute the two numbers from
the stored evidence so the prose cannot drift again.

  LLM_REASONS_20261228.md  "three reasons outside the engine's line families"
      -> five confirmed BLIND reasons whose ban code is in no move of the four
         candidate families (REPLY, FOLLOW_UP, BREAK, CASTLING).
  BISHOP_PAIR_MEN_20261228.md  "15 to 18 cp with 25 men or more"
      -> the table's own Search, APART minus ALIKE row for the 25-and-more band is
         SF16 +18 [10, 27] and SF17.1 +14 [6, 24], i.e. 14 to 18 cp.
"""
import json
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOCS = HERE.parents[2] / "docs" / "research"
LLM_DIR = HERE / "llm_reasons_20261228"


class LlmReasonsDocCount(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        engine = json.loads((LLM_DIR / "engine_result.json").read_text(encoding="utf-8"))
        grade = json.loads((LLM_DIR / "grade_result.json").read_text(encoding="utf-8"))
        reports = {r["fen"]: r for r in engine["reports"]}
        outside = []
        for row in grade["rows"]:
            claim = row["BLIND"]
            if claim["status"] != "EXPLAINS":
                continue
            rep = reports[row["fen"]]
            moves = {m for reason in rep["reasons"].values() for m in reason["moves"]}
            if claim["code"] not in moves:
                outside.append((row["id"], claim["answer"]["san"]))
        cls.outside = outside
        cls.doc = (DOCS / "LLM_REASONS_20261228.md").read_text(encoding="utf-8")

    def test_confirmed_blind_reasons_outside_the_four_families_are_five(self):
        self.assertEqual(
            self.outside,
            [
                ("critical200-022", "Rxb1"),
                ("critical200-024", "dxc3+"),
                ("critical200-042", "Rxf4"),
                ("critical200-056", "Qxd4"),
                ("critical200-066", "Nxg5"),
            ],
        )

    def test_note_states_five_reasons_and_lists_them(self):
        self.assertIn(
            "Without lines the model found five reasons outside the engine's line families\n"
            "  (critical200-022 ...Rxb1, -024 ...dxc3+, -042 ...Rxf4, -056 Qxd4, -066 Nxg5), so a",
            self.doc,
        )
        self.assertNotIn("found three reasons outside", self.doc)


class BishopPairDocRange(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = (DOCS / "BISHOP_PAIR_MEN_20261228.md").read_text(encoding="utf-8")

    @staticmethod
    def _band_numbers(doc, label):
        """The three band entries (first number of each estimator cell) of one table row."""
        for line in doc.splitlines():
            if line.startswith("| " + label + " |"):
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                numbers = [int(re.match(r"([+-]?\d+)", c).group(1)) for c in cells[1:]]
                return numbers
        raise AssertionError("table row not found: " + label)

    def test_table_search_control_gives_14_to_18_for_the_full_board(self):
        sf16 = self._band_numbers(self.doc, "Search, APART minus ALIKE, SF16")
        sf17 = self._band_numbers(self.doc, "the same, SF17.1")
        self.assertEqual(sf16, [62, 39, 18])   # at most 16 men, 17 to 24, 25 and more
        self.assertEqual(sf17, [68, 39, 14])
        self.assertEqual((min(sf16[2], sf17[2]), max(sf16[2], sf17[2])), (14, 18))

    def test_note_prose_matches_the_table(self):
        self.assertIn("worth about 14 to 18 cp with 25 men or more, 39 cp with 17 to 24, and 62 to", self.doc)
        self.assertNotIn("15 to 18 cp", self.doc)


if __name__ == "__main__":
    unittest.main()
