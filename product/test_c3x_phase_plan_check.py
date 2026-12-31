import os
import pathlib
import tempfile
import unittest

import c3x_phase_plan_check as check


class HoldTests(unittest.TestCase):
    def test_missing_binary_or_net_is_hold(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = pathlib.Path(tmp, "stockfish")
            self.assertEqual(check.run(str(binary))["reason"], "MISSING_BINARY_OR_NET")
            binary.write_text("not an engine")
            self.assertEqual(check.run(str(binary))["reason"], "MISSING_BINARY_OR_NET")

    def test_wrong_net_hash_is_hold_before_any_engine_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            pathlib.Path(tmp, "stockfish").write_text("not an engine")
            pathlib.Path(tmp, check.NET + ".nnue").write_bytes(b"wrong net")
            out = check.run(str(pathlib.Path(tmp, "stockfish")))
        self.assertEqual((out["status"], out["reason"]), ("HOLD", "NET_HASH_MISMATCH"))

    def test_hold_is_never_an_agreement(self):
        self.assertNotIn("cells", check.hold("C3X_STOCKFISH_UNSET"))


class PinnedEngineTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("C3X_STOCKFISH"), "C3X_STOCKFISH unset: HOLD")
    def test_plan_lines_start_with_the_fixture_move_and_are_pinned_sf(self):
        out = check.run(os.environ["C3X_STOCKFISH"])
        if out["status"] == "HOLD":
            self.skipTest("HOLD: " + out["reason"])
        self.assertEqual(out["engine_track"], "pinned_sf")
        starts = {tuple(c["cell"]): c["plies"][0] for c in out["cells"]}
        self.assertEqual(starts, {("M1", "multi_move_plan"): "c3c7", ("M2", "pawn_break_plan"): "e3e4"})
        self.assertTrue(all(len(c["plies"]) == 3 and c["verdict"] == "agree" for c in out["cells"]))


if __name__ == "__main__":
    unittest.main()
