import contextlib
import os
import unittest

import c3x_castling_claim as C

BANDS = [{"band_cp": 10}] * 5
FOUR = "r3k2r/pppq1ppp/2npbn2/2b1p3/2B1P3/2NPBN2/PPPQ1PPP/R3K2R w KQkq - 6 9"
flat = lambda v: [v] * 5


class JudgeTests(unittest.TestCase):
    def status(self, full, without, blocked, bands=BANDS):
        return C.judge(full, without, blocked, bands)["status"]

    def test_supported_only_when_the_block_removes_the_shift(self):
        self.assertEqual(self.status(flat(50), flat(0), flat(4)), "SUPPORTED")
        self.assertEqual(self.status(flat(50), flat(0), flat(50)), "WITHHELD_SURVIVES_BLOCK")
        # Half gone but still a resolved shift, and unresolved but mostly kept.
        self.assertEqual(self.status(flat(50), flat(0), flat(20)), "WITHHELD_SURVIVES_BLOCK")
        self.assertEqual(self.status(flat(12), flat(0), flat(9)), "WITHHELD_SURVIVES_BLOCK")

    def test_noise_and_one_disagreeing_depth_are_withheld(self):
        self.assertEqual(self.status(flat(10), flat(0), None), "WITHHELD_NO_RESOLVED_EFFECT")
        self.assertEqual(self.status([50, 50, -50, 50, 50], flat(0), None), "WITHHELD_NO_RESOLVED_EFFECT")

    def test_missing_evidence_holds(self):
        self.assertEqual(self.status(flat(50), flat(0), None), "HOLD_INCOMPLETE")
        self.assertEqual(self.status(flat(50), flat(0), [0, 0, None, 0, 0]), "HOLD_INCOMPLETE")
        self.assertEqual(self.status([None] + [50] * 4, flat(0), flat(0)), "HOLD_INCOMPLETE")
        self.assertEqual(self.status(flat(50), flat(0), flat(0), [{"band_cp": None}] * 5), "HOLD_BAND_UNMEASURED")


class WorldTests(unittest.TestCase):
    def test_noise_worlds_are_sixteen_distinct_subsets_of_present_rights(self):
        for rights in ("KQkq", "Kkq", "Kq", "k"):
            fen = C.world(FOUR, rights)
            cells = [C.world(fen, r, c) for r, c in C.noise_worlds(fen)]
            self.assertEqual(len(set(cells)), 16)
            self.assertTrue(all(set(w.split()[2]) <= set(rights + "-") for w in cells))
        self.assertEqual({c for _, c in C.noise_worlds(FOUR)}, {0})
        with self.assertRaisesRegex(ValueError, "NO_RIGHT"):
            C.noise_worlds(C.world(FOUR, ""))

    def test_band_ignores_inexact_and_foreign_moves(self):
        row = lambda cp, best="a2a3", exact=True: {"cp": cp, "best": best, "exact": exact}
        good = (row(30), {"a2a3": row(23)})
        self.assertEqual(C.band([good] * 8), {"band_cp": 7, "worlds_measured": 8})
        self.assertIsNone(C.band([good] * 7 + [(row(90, exact=False), {"a2a3": row(0)}), (row(90, "h2h3"), {})])["band_cp"])

    def test_inputs(self):
        for pair, message in ((["e1g1", "a2a3"], "IS_CASTLING"), (["a2a3", "a2a3"], "PAIR"), (["a2a5", "a2a3"], "ILLEGAL")):
            with self.assertRaisesRegex(ValueError, message):
                C.validate(FOUR, pair)


class CheckTests(unittest.TestCase):
    """A fake engine whose only castling effect is +60 for a2a3 through 'K'."""
    def run_check(self, through_move):
        calls = []

        @contextlib.contextmanager
        def make(block=""):
            calls.append(block)
            yield block, {"fake": True}

        def observe(engine, fen, moves, depth):
            names = [m.uci() for m in moves]
            active = "K" in fen.split()[2] and (not through_move or "K" not in engine)
            score = {"a2a3": 60 if active else 0, "h2h3": 5}
            best = max(names, key=lambda m: score.get(m, -99))
            return {"cp": score.get(best, -99), "best": best, "exact": True, "pv": [best]}
        old, C.observe = C.observe, observe
        try:
            return C.check(make, FOUR, ["a2a3", "h2h3"]), calls
        finally:
            C.observe = old

    def test_claim_and_its_negative_control(self):
        report, calls = self.run_check(True)
        self.assertEqual([r["status"] for r in report["rights"]], ["SUPPORTED"] + ["WITHHELD_NO_RESOLVED_EFFECT"] * 3)
        self.assertEqual(calls, ["", "K"])
        self.assertIn("백의 킹사이드 캐슬링 가능성에 달려", C.markdown(report))
        report, _ = self.run_check(False)
        self.assertEqual(report["rights"][0]["status"], "WITHHELD_SURVIVES_BLOCK")
        self.assertNotIn("달려 있습니다", C.markdown(report))


class NativeTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("C3X_STOCKFISH"), "C3X_STOCKFISH unset: HOLD")
    def test_stock_engine_is_refused(self):
        with self.assertRaisesRegex(ValueError, "CANNOT_BLOCK"):
            C.run(os.environ["C3X_STOCKFISH"], FOUR, ["a2a3", "h2h3"])

    @unittest.skipUnless(os.environ.get("C3X_CASTLING_ENGINE"), "C3X_CASTLING_ENGINE unset: HOLD")
    def test_built_engine_runs_end_to_end(self):
        report = C.run(os.environ["C3X_CASTLING_ENGINE"], FOUR, ["a2a3", "h2h3"], (6, 7, 8))
        self.assertTrue(report["capability"]["pass"])
        self.assertEqual([r["right"] for r in report["rights"]], list("KQkq"))


if __name__ == "__main__":
    unittest.main()
