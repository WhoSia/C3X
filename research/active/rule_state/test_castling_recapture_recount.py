import unittest
from unittest import mock

import recapture_recount as W


class RecountTests(unittest.TestCase):
    # 1.Bxc6 dxc6: the reply takes back; ...a6 on the other line does not.
    FEN = "r1bqkbnr/pppp1ppp/2n5/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 2 3"
    LINES = [["b5a4", "g8f6", "e1g1"], ["b5c6", "d7c6", "f3e5"]]

    def run_with(self, verdict):
        options = W.R.proposals(W.chess.Board(self.FEN), *self.LINES)
        item = {"fen": self.FEN, "lines": self.LINES, "option": options["REPLY"]}
        with mock.patch.object(W.Q, "silence", return_value={"status": "NAMED", "item": item}), \
             mock.patch.object(W.Q, "ban", side_effect=lambda mk, it, moves: {"status": verdict}):
            return W.recount(None, {"group": "ERROR"})

    def test_a_recapture_alone_is_no_reason(self):
        got = self.run_with("NO")
        self.assertEqual((got["old"], got["new"]), ("NAMED", "SILENT"))

    def test_another_reason_keeps_the_pair(self):
        got = self.run_with("EXPLAINS")
        self.assertEqual((got["new"], got["other"]["san"]), ("NAMED", "O-O"))

    def test_counts_must_be_reproduced(self):
        rows = [{"group": "ERROR", "old": "NAMED", "new": n} for n in ("NAMED", "SILENT")]
        self.assertTrue(W.analyze(rows, {"NAMED": 2, "SILENT": 0})["reproduced"])
        self.assertFalse(W.analyze(rows, {"NAMED": 1, "SILENT": 1})["reproduced"])
        self.assertEqual(W.analyze(rows, {})["rested_on_recapture"], 1)

    def test_selection_is_that_of_the_batches(self):
        roots = [{"group": g, "i": i} for i, g in enumerate(["ERROR"] * 5 + ["CLOSE"] * 3 + ["ERROR"])]
        self.assertEqual([r["i"] for r in W.select(iter(roots), 4)], [0, 1, 5, 6])


if __name__ == "__main__":
    unittest.main()
