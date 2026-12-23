import unittest

import chess
import numpy as np

import concept_units as C
from test_loose_units import fake_net, make


def named(found):
    return {(chess.square_name(d), chess.square_name(t), chess.square_name(x), good) for d, t, x, good in found}


class PlacementTests(unittest.TestCase):
    def test_knight_attacked_by_a_pawn_step(self):
        out = C.placements(chess.Board("4k3/8/2p5/8/3N4/8/8/4K3 w - - 0 1"))
        self.assertEqual(named(out["KNIGHT"]), {("c6", "c5", "d4", True)})
        out = C.placements(chess.Board("4k3/8/8/2p5/3N4/8/8/4K3 w - - 0 1"))
        self.assertEqual(named(out["KNIGHT"]), {("c5", "c6", "d4", False), ("c5", "c4", "d4", False)})

    def test_shield_and_wing(self):
        out = C.placements(chess.Board("3qk3/8/8/8/8/6P1/P6P/6K1 w - - 0 1"))
        self.assertEqual(named(out["SHIELD"]), {("g3", "g2", "d8", False), ("h2", "h3", "d8", True)})
        self.assertEqual(named(out["WING"]), {("a2", "a3", "d8", True)})
        self.assertEqual(C.placements(chess.Board("4k3/8/8/8/8/8/7P/6K1 w - - 0 1"))["SHIELD"], [])

    def test_block_by_an_own_piece(self):
        out = C.placements(chess.Board("4k3/8/8/8/8/3N4/3P4/4K3 w - - 0 1"))
        self.assertIn(("d3", "c5", "d2", False), named(out["BLOCK"]))
        self.assertTrue(all(not good for *_, good in named(out["BLOCK"])))
        self.assertEqual({t for _, t, _, _ in named(C.placements(chess.Board("4k3/8/8/2N5/8/8/3P4/4K3 w - - 0 1"))["BLOCK"])}, {"d3"})

    def test_owner_suffers_from_the_queen(self):
        case = C.cases(chess.Board("3qk3/8/8/8/8/8/7P/6K1 w - - 0 1"), "00")["SHIELD"]
        self.assertTrue(case["owner_moves"])
        self.assertIn("P", case["fens"][0].split("/")[6])
        self.assertNotIn("q", case["fens"][2])


class VerdictTests(unittest.TestCase):
    def price(self, **k):
        return {b: {"status": k.get(b, "SHOWN")} for b in C.PANEL}

    def table(self, d):
        cell = lambda v: {"removed": v, "matched_95": .1}
        return {"DEFENCE": {b: cell(d.get(b, 0)) for b in C.PANEL}, **{b: {b: cell(.6)} for b in C.PANEL[1:]}}

    def test_labels(self):
        self.assertEqual(C.verdict(self.price(), self.table({}))[1], "OWN_PART")
        self.assertEqual(C.verdict(self.price(), self.table({"KNIGHT": .4, "BLOCK": .4, "SHIELD": .2})), ({"KNIGHT": "GENERAL", "SHIELD": "PARTLY", "BLOCK": "GENERAL"}, "GENERAL_PART"))
        self.assertEqual(C.verdict(self.price(), self.table({"SHIELD": .2}))[1], "MIXED")
        self.assertEqual(C.verdict(self.price(KNIGHT="NOT_SHOWN", SHIELD="HOLD", BLOCK="NOT_SHOWN"), self.table({}))[1], "HOLD")

    def test_sets_do_not_carry_what_other_units_carry(self):
        def group(units, seed):
            net, out = fake_net(1, carriers=(*range(10, 20), *range(700, 710))), []
            for i in range(30):
                x = np.random.default_rng(seed + i).integers(0, 60, (4, 2, 768)); x[0, 0, units] += 60
                out.append(make(net, x, True, i % 2 == 0))
            if C.L.balanced([c.full for c in out], C.firsts(out)) < 0:
                for c in out:
                    c.view, c.full = -c.view, -c.full
            return out
        a, b = group(range(10, 20), 0), group(range(700, 710), 500)
        t = C.matrix({"A": C.top(a, 10), "B": C.top(b, 10)}, {"A": a, "B": b}, 20)
        self.assertGreater(t["A"]["A"]["removed"], t["B"]["A"]["removed"] + .3)
        self.assertGreater(t["B"]["B"]["removed"], t["A"]["B"]["removed"] + .3)


if __name__ == "__main__":
    unittest.main()
