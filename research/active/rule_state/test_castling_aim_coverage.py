import unittest

import aim_coverage as M
import c3x_aims as A
from test_castling_reason_coverage import OK, S, rows

NO = S("NO_RESOLVED_EFFECT")


def with_aims(aim, control, n=80, single_every=2):
    out = rows(n, every=single_every)
    for r in out:
        r["aims"] = {f: S(aim) if f == "OPP_TAKES" else NO for f in A.FAMILIES}
        r["aim_controls"] = {f: S(control) if f == "OPP_TAKES" else None if f == "OWN_UNIT" else NO for f in A.FAMILIES}
    return out


class AimCoverageTests(unittest.TestCase):
    def verdict(self, *a, gates=OK, **k):
        return M.analyze(with_aims(*a, **k), gates, 400)

    def test_an_aim_that_beats_its_control_adds(self):
        r = self.verdict("EXPLAINS", "NO_RESOLVED_EFFECT")
        self.assertEqual((r["A"]["status"], r["A"]["added"], r["S"]["pass"]), ("ADDS", 40, True))
        self.assertEqual({f for f, x in r["F"].items() if x["offer"]}, {"OPP_TAKES"})

    def test_a_ban_that_names_any_target_is_refused(self):
        r = self.verdict("EXPLAINS", "EXPLAINS")
        self.assertEqual((r["A"]["status"], r["S"]["pass"]), ("CLOSED", False))
        self.assertFalse(any(x["offer"] for x in r["F"].values()))

    def test_holds(self):
        good = ("EXPLAINS", "NO_RESOLVED_EFFECT")
        for r in (self.verdict(*good, n=40), self.verdict(*good, single_every=1), self.verdict(*good, gates={**OK, "G2": {"pass": False}})):
            self.assertEqual(r["A"]["status"], "HOLD")
            self.assertFalse(any(x["offer"] for x in r["F"].values()))


if __name__ == "__main__":
    unittest.main()
