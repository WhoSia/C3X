import unittest

import chess
import numpy as np

import loose_units as L


def fake_net(seed=0, carriers=()):
    """Small random dense stack; the transformer is not needed here."""
    rng = np.random.default_rng(seed)
    net = object.__new__(L.Net)
    w0 = rng.integers(-20, 20, (16, 1536)) * (1 if not carriers else 0)
    for u in carriers:
        w0[:, u] = 60
    net.stacks = [((np.zeros(16, np.int64), w0.astype(np.int64)), (np.zeros(32, np.int64), rng.integers(-60, 60, (32, 30))), (np.zeros(1, np.int64), rng.integers(-60, 60, (1, 32))))]
    return net


def make(net, x, owner_moves=True, real_first=True):
    net.inputs = lambda case: (x, np.zeros(4, np.int64), 0)
    return L.Case(net, {"stack": 0, "owner_moves": owner_moves, "real_first": real_first})


class WorldTests(unittest.TestCase):
    def test_only_the_defence_changes(self):
        # Black rook attacks the knight on c3; the bishop on d2 is its only defender.
        b = chess.Board("2r3k1/5ppp/8/8/8/2N5/3B1PPP/6K1 w - - 0 1")
        found = L.worlds(b, "k")
        case = found["ATTACKED"]
        with_def, without = map(chess.Board, case["fens"][:2])
        p = next(s for s, x in with_def.piece_map().items() if x == without.piece_at(s) and x.piece_type in (2, 3, 4, 5) and with_def.is_attacked_by(not x.color, s) and with_def.is_attacked_by(x.color, s) and not without.is_attacked_by(x.color, s))
        self.assertEqual(with_def.attackers(not with_def.color_at(p), p), without.attackers(not with_def.color_at(p), p))
        self.assertEqual([len(chess.Board(f).piece_map()) for f in case["fens"]], [11, 11, 10, 10])
        self.assertIn(b.board_fen(), [chess.Board(f).board_fen() for f in case["fens"][:2]])

    def test_a_second_defender_gives_no_case(self):
        b = chess.Board("2r3k1/5ppp/8/8/1P6/2N5/1P1B1PPP/6K1 w - - 0 1")
        case = L.worlds(b, "k").get("ATTACKED")
        self.assertTrue(case is None or case["piece"] != "N")


class RemovalTests(unittest.TestCase):
    def x(self, seed=3):
        return np.random.default_rng(seed).integers(0, 127, (4, 2, 768))

    def test_additive_inputs_have_no_interaction_to_remove(self):
        x = self.x()
        x[0] = x[1] + x[2] - x[3]
        c = make(fake_net(), x)
        self.assertTrue(np.allclose(c.alone(), 0))
        self.assertEqual(c.without([np.arange(1536)])[0], c.full)

    def test_removing_all_units_equals_recomputing_from_additive_inputs(self):
        for owner in (True, False):
            x, net = self.x(), fake_net()
            c = make(net, x, owner)
            y = x.copy(); y[0] = x[1] + x[2] - x[3]
            self.assertAlmostEqual(c.without([np.arange(1536)])[0], make(net, y, owner).full)
            one = x.copy(); one[0, 0, 5] = y[0, 0, 5]
            name = 5 if owner else 773  # seen from P's owner
            self.assertAlmostEqual(c.without([np.array([name])])[0], make(net, one, owner).full)
            self.assertAlmostEqual(c.full - c.alone()[name], make(net, one, owner).full)

    def test_carriers_are_found_and_a_wrong_set_is_not_credited(self):
        net, good = fake_net(1, carriers=range(10, 20)), []
        for i in range(40):
            x = np.random.default_rng(i).integers(0, 60, (4, 2, 768)); x[0, 0, 10:20] += 60
            good.append(make(net, x, True, i % 2 == 0))
        if L.balanced([c.full for c in good], [c.info["real_first"] for c in good]) < 0:
            for c in good:
                c.view, c.full = -c.view, -c.full
        r = L.units(good[:20], good[20:], good[20:], 20)
        self.assertEqual(r["status"], "CONCENTRATED")
        self.assertLess(r["sizes"]["32"]["matched_95"], .1)

    def test_matched_sets_avoid_the_set(self):
        dose, rng = np.arange(1536.), np.random.default_rng(0)
        s = np.arange(700, 732)
        m = L.matched(s, dose, rng)
        self.assertEqual((len(set(m)), len(set(m) & set(s))), (32, 0))
        self.assertLess(abs(dose[m].mean() - dose[s].mean()), 40)


class PriceTests(unittest.TestCase):
    def cases(self, attacked, unattacked, noise=1, n=300):
        class C:
            def __init__(self, v, f): self.full, self.info = v, {"real_first": f}
        rng = np.random.default_rng(0)
        mk = lambda m, bias=0: [C(m + (bias if i % 3 else -bias) + rng.normal(0, noise), bool(i % 3)) for i in range(n)]
        return {c: {"ATTACKED": mk(attacked), "UNATTACKED": mk(unattacked), "FAKE": mk(0, 9)} for c in "12"}

    def test_verdicts_and_cancelled_preference_for_the_real_position(self):
        rows, v = L.price(self.cases(30, 2), 300)
        self.assertEqual(v, "NEEDS_ATTACK")
        self.assertAlmostEqual(rows["1"]["FAKE"]["cp"], 0, delta=.5)
        self.assertEqual(L.price(self.cases(30, 30), 300)[1], "CAUSAL_PRICE")
        self.assertEqual(L.price(self.cases(-30, 0), 300)[1], "NOT_SHOWN")
        self.assertEqual(L.price(self.cases(2, 0), 300)[1], "NOT_SHOWN")


if __name__ == "__main__":
    unittest.main()
