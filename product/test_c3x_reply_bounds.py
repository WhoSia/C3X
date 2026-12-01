import itertools
import unittest
from fractions import Fraction
from c3x_reply_bounds import first_reply_bounds, compare_bounds


def root(states):
    branches = []
    for i, state in enumerate(states):
        if state == "U":
            continue
        # C: complete positive; F: observed counterexample; P: positive partial;
        # T: terminal (undefined geometric goal).
        n = 0 if state == "T" else 2
        k = 0 if state == "T" else 1 if state in ("F", "P") else 2
        reply = f"r{i}"
        paths = [{"trace_uci": ["m", reply, "own", f"s{j}", "own2"],
                  "goals": [] if state == "F" else ["central"], "terminal": None} for j in range(k)]
        if state == "T":
            paths = [{"trace_uci": ["m", reply, "own"], "goals": None, "terminal": "1-0"}]
        branches.append({"reply_uci": reply, "second_total": n, "second_sampled": k, "paths": paths})
    return {"uci": "m", "first_total": len(states), "first_sampled": len(branches), "first_replies": branches}


class BoundsTests(unittest.TestCase):
    def test_exhaustive_free_completion(self):
        tested = 0
        for n in range(1, 7):
            for states in itertools.product("CFPUT", repeat=n):
                actual = first_reply_bounds(root(states), "central")
                unknown = sum(x not in "CF" for x in states)
                values = [states.count("C") + sum(bits) for bits in itertools.product((0, 1), repeat=unknown)]
                self.assertEqual((actual["lower_numerator"], actual["upper_numerator"]), (min(values), max(values)))
                self.assertEqual(actual["confirmed"]+actual["refuted"]+actual["unresolved"], n)
                tested += 1
        self.assertEqual(tested, 19530)

    def test_sample_unanimity_does_not_certify(self):
        a = first_reply_bounds(root("PPU"), "central")
        self.assertEqual((a["lower_numerator"], a["upper_numerator"]), (0, 3))
        self.assertEqual(compare_bounds(a, a)["direction"], "UNRESOLVED")

    def test_counterexample_refutes_despite_missing(self):
        a = first_reply_bounds(root("FPU"), "central")
        self.assertEqual((a["lower_numerator"], a["upper_numerator"]), (0, 2))

    def test_exact_sign_and_swap(self):
        a = first_reply_bounds(root("CCP"), "central")
        b = first_reply_bounds(root("FFPU"), "central")
        ab, ba = compare_bounds(a,b),compare_bounds(b,a)
        self.assertEqual((ab["direction"],ba["direction"]),("A","B"))
        self.assertEqual(Fraction(*ab["gap_lower"]), -Fraction(*ba["gap_upper"]))
        self.assertEqual(compare_bounds(a, first_reply_bounds(root(""),"central"))["direction"],"INELIGIBLE")

    def test_duplicate_second_reply_rejected(self):
        r = root("C")
        r["first_replies"][0]["paths"][1]["trace_uci"][3] = "s0"
        with self.assertRaisesRegex(ValueError, "DUPLICATE_SECOND_REPLY"):
            first_reply_bounds(r,"central")

    def test_terminal_not_vacuously_true(self):
        a = first_reply_bounds(root("T"), "central")
        self.assertEqual((a["confirmed"],a["refuted"],a["unresolved"]),(0,0,1))


if __name__ == "__main__":
    unittest.main()
