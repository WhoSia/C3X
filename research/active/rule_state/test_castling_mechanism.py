import os
import unittest
from pathlib import Path

import castling_mechanism as M


def rows(ghost, upto4=None, **bad):
    """39 edges, three per position; WITHOUT 0, WITH 50; arms keep a share."""
    out = []
    for i in range(39):
        sign = 1 if i % 2 else -1
        line = lambda share: [round(50 * share * sign)] * 5
        r = {"position": i // 3, "right": "K", "bands": [{"band_cp": 10}] * 5, "WITHOUT": [0] * 5, "WITH": line(1), "stored": [[0] * 5, line(1)],
             "BLOCK_ABSENT": [0] * 5, "GHOST": line(ghost), "pv_castles": i % 2, "moves": [10, 0]}
        for n in M.UPTO:
            r[f"UPTO_{n}"] = line(ghost if upto4 is None else upto4)
        out.append(r)
    for k, v in bad.items():
        out[5][k] = v
    return out


class MechanismTests(unittest.TestCase):
    def test_verdicts(self):
        self.assertEqual(M.analyze(rows(0), M.PERFT)["verdicts"], {"N": "CASTLING_MOVE_NECESSARY", "T": "NEAR"})
        self.assertEqual(M.analyze(rows(1), M.PERFT)["verdicts"], {"N": "NOT_THROUGH_THE_MOVE", "T": "LATER"})
        out = M.analyze(rows(0, upto4=.5), M.PERFT)
        self.assertEqual((out["verdicts"]["T"], out["ghost_edges_passing_gate"]), ("MIXED", 0))
        self.assertEqual(M.analyze(rows(1), M.PERFT)["ghost_edges_passing_gate"], 39)

    def test_overshoot_does_not_count_as_kept(self):
        self.assertEqual(M.analyze(rows(-1), M.PERFT)["kept"]["GHOST"]["kept"], -1)

    def test_each_gate_failure_holds(self):
        cases = {"G2": (rows(0, WITH=[1] * 5), M.PERFT), "G3": (rows(0, BLOCK_ABSENT=[1] * 5), M.PERFT),
                 "G4": (rows(0), {**M.PERFT, "K": M.PERFT["none"]})}
        for name, (r, perft) in cases.items():
            out = M.analyze(r, perft)
            self.assertEqual([k for k, g in out["gates"].items() if not g["pass"]], [name])
            self.assertEqual(set(out["verdicts"].values()), {"HOLD"})

    def test_missing_gaps_are_dropped_and_too_many_hold(self):
        data = rows(0)
        for r in data[:6]:
            r["GHOST"] = [None] * 5
        out = M.analyze(data, M.PERFT)
        self.assertEqual((out["kept"]["GHOST"]["dropped"], out["verdicts"]), (6, {"N": "HOLD", "T": "NEAR"}))

    def test_castling_side_and_colour_in_a_line(self):
        self.assertTrue(M.castles(["Nf3", "O-O"], True, "k"))
        self.assertFalse(M.castles(["Nf3", "O-O"], True, "K"))
        self.assertTrue(M.castles(["Nf3", "O-O+"], False, "K"))
        self.assertFalse(M.castles(["O-O"], True, "Q"))
        self.assertTrue(M.castles(["O-O-O"], True, "Q"))

    @unittest.skipUnless(os.environ.get("C3X_SF16_SRC"), "C3X_SF16_SRC unset: HOLD")
    def test_edit_anchors_are_unique(self):
        for name, edits in M.EDITS.items():
            text = (Path(os.environ["C3X_SF16_SRC"]) / name).read_text()
            for old, _ in edits:
                self.assertEqual(text.count(old), 1, (name, old))


if __name__ == "__main__":
    unittest.main()
