import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import llm_reasons_v2 as V  # noqa: E402

ENGINE = HERE / "llm_reasons_20261228" / "engine_result.json"


def row(blind, lines, ctl="NO_RESOLVED_EFFECT"):
    g = lambda s: {"status": s, "same_move": False, "recapture": False, "wrong_piece": False}
    return {"BLIND": g(blind), "LINES": g(lines), "CONTROL": {"status": ctl}}


class V2Tests(unittest.TestCase):
    def test_mcnemar_anchors(self):
        self.assertAlmostEqual(V.mcnemar(2, 8), 0.109375)
        self.assertEqual(V.mcnemar(0, 0), 1.0)
        self.assertAlmostEqual(V.mcnemar(0, 6), 2 / 64)
        self.assertEqual(V.mcnemar(5, 5), 1.0)

    def test_power_matches_v1_brief(self):
        self.assertAlmostEqual(V.power(30), 0.365, places=2)
        self.assertGreater(V.power(56), 0.69)
        self.assertLess(V.power(56), 0.72)

    def test_sample_is_the_56_after_v1(self):
        e, sample = V.v2_sample(ENGINE)
        ids = [it["id"] for it, _ in sample]
        self.assertEqual(len(ids), V.N)
        self.assertFalse(set(ids) & set(e["sample"]))
        self.assertEqual(len(set(ids)), len(ids))
        order = [it["id"] for it in e["items"]]
        self.assertEqual(ids, sorted(ids, key=order.index))

    def test_wrong_piece_control(self):
        fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        self.assertFalse(V.wrong_piece(fen, "e2e4", "wNg1f3"))
        self.assertTrue(V.wrong_piece(fen, "e2e4", "wQf8d6"))
        self.assertFalse(V.wrong_piece(fen, "e2e4", "bPe7e5"))
        self.assertIsNone(V.wrong_piece(fen, "e2e4", None))

    def test_reading_rules(self):
        helps = [row("NO_RESOLVED_EFFECT", "EXPLAINS")] * 12 + [row("EXPLAINS", "EXPLAINS")] * 4 + [row("NO_RESOLVED_EFFECT", "NO_RESOLVED_EFFECT")] * 40
        s = V.summarize(helps)
        self.assertEqual(s["reading"]["lines"], "helps")
        self.assertTrue(s["reading"]["usable"])
        hurts = [row("EXPLAINS", "NO_RESOLVED_EFFECT")] * 12 + [row("NO_RESOLVED_EFFECT", "NO_RESOLVED_EFFECT")] * 44
        self.assertEqual(V.summarize(hurts)["reading"]["lines"], "hurts")
        tie = [row("EXPLAINS", "NO_RESOLVED_EFFECT")] * 3 + [row("NO_RESOLVED_EFFECT", "EXPLAINS")] * 6 + [row("NO_RESOLVED_EFFECT", "NO_RESOLVED_EFFECT")] * 47
        self.assertEqual(V.summarize(tie)["reading"]["lines"], "no measurable difference")

    def test_gates_fail_closed(self):
        bad = [row("MALFORMED", "EXPLAINS")] * 10 + [row("NO_RESOLVED_EFFECT", "NO_RESOLVED_EFFECT")] * 46
        self.assertFalse(V.summarize(bad)["reading"]["usable"])
        loud = [row("EXPLAINS", "NO_RESOLVED_EFFECT", "EXPLAINS")] * 8 + [row("NO_RESOLVED_EFFECT", "EXPLAINS")] * 48
        self.assertFalse(V.summarize(loud)["reading"]["control_ok"])


if __name__ == "__main__":
    unittest.main()
