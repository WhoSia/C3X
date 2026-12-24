import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "research" / "paper_mainline"), str(ROOT / "product")]
import c3x_reason_check as R
import reproduce as P


class ReproduceTests(unittest.TestCase):
    def test_rule_equals_the_product_on_many_rows(self):
        import random
        rng, seen = random.Random(5), {True: 0, False: 0}
        for _ in range(20000):
            gap = [rng.randint(1, 40) for _ in range(3)]
            left, noise = [g // 2 + rng.randint(-6, 2) for g in gap], [rng.randint(0, 9) for _ in range(3)]
            mine = P.explains(gap, left, noise)
            self.assertEqual(mine, R.judge(gap, left, noise)["status"] == "EXPLAINS", (gap, left, noise))
            seen[mine] += 1
        self.assertGreater(min(seen.values()), 500)

    def test_rule_refuses_bad_rows(self):
        self.assertTrue(P.explains([10, 10], [5, 4], [2, 2]))
        for left in ([5], [5, None], [], None, [5, float("nan")], [5, True], [5, 6]):
            self.assertFalse(P.explains([10, 10], left, [2, 2]), left)

    def test_each_option_of_the_rule_changes_one_thing(self):
        gap, noise = [10, 10, 10], [2, 2, 2]
        self.assertTrue(P.explains(gap, [5, 5, 5], noise))
        self.assertFalse(P.explains(gap, [5, 5, 5], noise, keep=1 / 3))
        self.assertFalse(P.explains(gap, [9, 1, 1], noise))
        self.assertFalse(P.explains(gap, [9, 1, 1], noise, when="average"))  # the change must still exceed the noise at each depth
        self.assertTrue(P.explains(gap, [7, 1, 1], noise, when="average"))
        self.assertTrue(P.explains(gap, [9, 9, 1], noise, when="last"))
        self.assertFalse(P.explains(gap, [5, 5, 5], [6, 6, 6]))
        self.assertTrue(P.explains(gap, [5, 5, 5], [6, 6, 6], band=False))
        self.assertFalse(P.explains([5, 5, 5], [0, 0, 0], [6, 6, 6], band=False))

    def test_wilson_at_the_edges(self):
        self.assertIsNone(P.wilson(0, 0))
        self.assertEqual(P.wilson(0, 61), [0.0, 0.0, 5.9])
        self.assertEqual(P.wilson(61, 61), [100.0, 94.1, 100.0])
        self.assertEqual(P.wilson(50, 80), [62.5, 51.5, 72.3])

    def test_a_wrong_count_is_reported(self):
        right = {k: list(v) for k, v in P.CLAIMS.items()}
        self.assertEqual(P.compare(right), [])
        self.assertEqual(len(P.compare({**right, "either": [107, 225]})), 1)
        self.assertEqual(len(P.compare({k: v for k, v in right.items() if k != "wins"})), 1)

    def test_claims_stand_in_the_ledger(self):
        """Every claimed count is printed in the ledger or in the report on the cheaper rules."""
        import json
        import re
        text = " ".join(q for r in json.loads((ROOT / "research/paper_mainline/claim_ledger.json").read_text(encoding="utf-8"))["rows"] for q in [r["claim"], r["n"], r["control"], *r["quotes"]])
        text += (ROOT / "docs/research/PAPER_CHEAPER_RULES_20261224.md").read_text(encoding="utf-8")
        seen = set(re.findall(r"\d+", text))
        self.assertEqual([k for k, v in P.CLAIMS.items() if k != "national" and str(v[0]) not in seen], [])


if __name__ == "__main__":
    unittest.main()
