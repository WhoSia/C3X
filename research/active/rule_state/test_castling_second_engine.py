import unittest

import build_reason_engine_171 as E
import second_engine as M

OK = {"G1": {"pass": True}, "G3": {"pass": True}}
S = lambda ok: {"status": "EXPLAINS" if ok else "NO_RESOLVED_EFFECT"}


def rows(n=100, keep=.9, control=0., better="a", placebo="NO_RESOLVED_EFFECT"):
    return [{"case": str(i), "source": 1 + i % 2, "pair": ["a", "b"], "status": "SEPARATED", "better": better, "placebo": [placebo] * 3, "own": {},
             "sf16": {"REPLY": {"explains": True}, "FOLLOW_UP": {"explains": False}}, "asked": {"REPLY": S(i < keep * n), "FOLLOW_UP": S(True)}, "controls": {"RANDOM_REPLY": S(i < control * n)}} for i in range(n)]


class SecondEngineTests(unittest.TestCase):
    def status(self, gates=OK, **k):
        return M.analyze(rows(**k), gates, 400)["status"]

    def test_verdicts(self):
        self.assertEqual([self.status(keep=x) for x in (.9, .5, .2)], ["TRANSFERS", "PARTLY", "ENGINE_BOUND"])

    def test_a_reason_refused_by_the_first_engine_does_not_count(self):
        r = M.analyze(rows(keep=0), OK, 200)
        self.assertEqual((r["T"]["kept"], r["refused_by_sf16_accepted"]), (0, [100, 100]))

    def test_random_moves_that_explain_as_well_refuse_transfer(self):
        self.assertEqual(self.status(control=.9), "PARTLY")

    def test_holds(self):
        self.assertEqual([self.status(n=50), self.status(placebo="CONTRIBUTES"), self.status(better="b"), self.status(gates={**OK, "G1": {"pass": False}})], ["HOLD"] * 4)

    def test_tasks_use_the_corrected_rule(self):
        base = {"case": "x", "status": "SEPARATED", "fen": "", "better": "a", "worse": "b", "gap_cp": [100] * 4, "bands_cp": [5] * 4, "controls": {}}
        got = M.tasks([[{**base, "reasons": {"REPLY": {"moves": ["m"], "blocked_cp": [90, 90, 10, 10]}, "FOLLOW_UP": {"moves": ["n"], "blocked_cp": [10] * 4}}}, {**base, "status": "NOT_SEPARATED"}]])
        self.assertEqual({f: x["explains"] for f, x in got[0]["sf16"].items()}, {"REPLY": False, "FOLLOW_UP": True})
        self.assertEqual(len(got), 1)

    def test_private_positions_are_not_written(self):
        got = M.public([{"source": 1, "fen": "x", "a": 1}, {"source": 2, "fen": "y"}])
        self.assertEqual(got, [{"source": 1, "a": 1}, {"source": 2, "fen": "y"}])

    def test_a_moved_patch_site_is_refused(self):
        with self.assertRaisesRegex(ValueError, "PATCH_SITE"):
            E.patch("something else", E.EDITS["movegen.cpp"], "movegen.cpp")


if __name__ == "__main__":
    unittest.main()
