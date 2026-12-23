import random
import unittest

import chess
import numpy as np

import concept_prices as C


def facts(fen, square):
    return C.concepts(chess.Board(fen), chess.parse_square(square))[1]


class ConceptTests(unittest.TestCase):
    def test_outpost_and_its_near_misses(self):
        yes = facts("4k3/8/8/3N4/4P3/8/8/4K3 w - - 0 1", "d5")
        self.assertTrue(yes["OUTPOST"])
        self.assertFalse(facts("4k3/2p5/8/3N4/4P3/8/8/4K3 w - - 0 1", "d5")["OUTPOST"])   # c6 can come
        self.assertTrue(facts("4k3/8/8/3N4/2p1P3/8/8/4K3 w - - 0 1", "d5")["OUTPOST"])    # already past
        self.assertFalse(facts("4k3/8/8/3N4/8/8/8/4K3 w - - 0 1", "d5")["OUTPOST"])       # no support
        self.assertTrue(facts("4k3/8/8/4p3/3n4/8/8/4K3 w - - 0 1", "d4")["OUTPOST"])      # Black's view

    def test_pawns(self):
        fen = "6k1/8/8/3p4/P2P4/8/5PPP/3Q2K1 w - - 0 1"
        a, d, g = (facts(fen, s) for s in ("a4", "d4", "g2"))
        self.assertEqual((a["PASSED"], a["ISOLATED"], d["PASSED"], d["BLOCKED"], g["SHIELD"], a["SHIELD"]), (True, True, False, True, True, False))
        self.assertFalse(facts(fen.replace("3Q2K1", "6K1"), "g2")["SHIELD"])
        rear = "4k3/8/8/8/3P4/3P4/8/4K3 w - - 0 1"
        self.assertEqual((facts(rear, "d3")["DOUBLED"], facts(rear, "d4")["DOUBLED"], facts(rear, "d3")["PASSED"]), (True, False, False))

    def test_rooks_and_bishops(self):
        fen = "4k3/R4p2/8/8/8/4P3/8/R3K1B1 w - - 0 1"
        self.assertEqual([facts(fen, "a7")[k] for k in ("OPEN_FILE", "SEVENTH", "CONNECTED")], [True, True, True])
        self.assertEqual(facts(fen, "g1")["SAME_COLOUR"], 1)
        half = facts("4k3/4p3/8/8/8/8/8/3KR3 w - - 0 1", "e1")
        self.assertEqual((half["OPEN_FILE"], half["HALF_OPEN"]), (False, True))

    def test_loose(self):
        self.assertTrue(facts("4k3/8/8/3n4/8/8/8/3RK3 w - - 0 1", "d5")["LOOSE"])
        self.assertFalse(facts("4k3/8/4p3/3n4/8/8/8/3RK3 w - - 0 1", "d5")["LOOSE"])


def cohort(price, seed, n=500):
    """Rows whose value is square + stack + price * concept + noise."""
    rng, rows = random.Random(seed), []
    for g in range(n):
        for t, signs in C.SIGNS.items():
            for _ in range(2):
                f = {k: rng.randrange(6) if k in C.COUNTS else rng.randrange(2) for k in signs}
                s, k = rng.randrange(12), rng.randrange(3)
                rows.append({"game": f"{seed}-{g}", "kind": t, "square": s, "stack": k, "psqt": 0.0, "facts": f, "fake": rng.randrange(2),
                             "value": 300 + 7 * s - 20 * k + sum(price.get(f"{t}:{c}", 0) * v for c, v in f.items()) + rng.gauss(0, 5)})
    return rows


class ScreenTests(unittest.TestCase):
    GATES = {"G1": {"pass": True}, "G2": {"pass": True}}

    def test_statuses(self):
        price = {"N:OUTPOST": 20, "R:OPEN_FILE": -15, "P:PASSED": 1, "B:PAIR": 12}
        out = C.analyze({"A": cohort(price, 1), "B": cohort({**price, "B:PAIR": 0}, 2)}, self.GATES, 200)["concepts"]
        self.assertEqual([out[k]["status"] for k in ("N:OUTPOST", "R:OPEN_FILE", "P:PASSED", "B:PAIR", "Q:LOOSE")],
                         ["PRICED", "AGAINST", "NOT_SHOWN", "NOT_SHOWN", "NOT_SHOWN"])
        self.assertAlmostEqual(out["N:OUTPOST"]["A"]["cp"], 20, delta=1.5)

    def test_gate_and_support_hold(self):
        data = {"A": cohort({}, 1, 150), "B": cohort({}, 2, 150)}
        self.assertEqual({v["status"] for v in C.analyze(data, {**self.GATES, "G2": {"pass": False}}, 50)["concepts"].values()}, {"HOLD"})
        for r in data["A"]:
            if r["kind"] == "R":
                r["facts"]["SEVENTH"] = 0
        self.assertEqual(C.analyze(data, self.GATES, 50)["concepts"]["R:SEVENTH"]["status"], "HOLD")

    def test_fake_concept_gate_of_the_second_pair(self):
        good = {"C": cohort({}, 5, 200), "D": cohort({}, 6, 200)}
        self.assertTrue(C.analyze(good, self.GATES, 100, 2)["gates"]["G3"]["pass"])
        for r in good["D"]:
            r["value"] += 15 * r["fake"]
        out = C.analyze(good, self.GATES, 100, 2)
        self.assertFalse(out["gates"]["G3"]["pass"])
        self.assertEqual({v["status"] for v in out["concepts"].values()}, {"HOLD"})

    def test_there_are_24_hypotheses(self):
        self.assertEqual(sum(map(len, C.SIGNS.values())), 24)


if __name__ == "__main__":
    unittest.main()
