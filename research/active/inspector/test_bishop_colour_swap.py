import random
import unittest

import chess
import numpy as np

import bishop_colour_swap as S

UNIT = 1 / S.CP / 1048  # positional raw units per nominal cp


def cohort(n=60):
    """Random legal play; enough variety for the regression."""
    rng, out = random.Random(1), []
    while len(out) < n:
        board, moves = chess.Board(), []
        while len(moves) < 44 and not board.is_game_over():
            m = rng.choice(list(board.legal_moves)); moves.append(m.uci()); board.push(m)
        found = S.position(moves) if len(moves) == 44 else None
        if found:
            out.append(found)
    return out


def network(colour=0, mobility=0, rook_too=False):
    """Fake evaluation: material and squares (linear) plus bishop pawn terms."""
    def value(x):
        v = 0
        for s, p in x.piece_map().items():
            v += (1 if p.color else -1) * (p.piece_type * 1000 + s)
            if p.piece_type == chess.BISHOP or rook_too and p.piece_type == chess.ROOK:
                same = sum(S.geometry(x, s, q)["SAME"] for q in x.pieces(chess.PAWN, p.color)) if colour else 0
                mob = len(x.attacks(s) - chess.SquareSet(x.occupied_co[p.color])) if mobility else 0
                v += (1 if p.color else -1) * (colour * same + mobility * mob) * UNIT
        return 0, (1 if x.turn else -1) * v
    return value


class BishopSwapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cohort = cohort()

    def verdicts(self, **k):
        value = network(**k)
        rows = [r for c in self.cohort for r in S.rows_of(*c, value)]
        return S.analyze(rows, 200), rows

    def test_a_linear_network_has_no_interaction(self):
        out, rows = self.verdicts()
        self.assertGreater(len(rows), 80)
        self.assertTrue(np.allclose(S.outcome(rows, "B", "R"), 0))
        self.assertEqual((out["verdicts"]["C"], out["verdicts"]["M"]), ("NEGLIGIBLE", "NEGLIGIBLE"))

    def test_pure_colour_cost_is_not_read_as_obstruction(self):
        # The swapped bishop dominates; other bishops add the same in both arms.
        out, _ = self.verdicts(colour=-3)
        self.assertAlmostEqual(out["fits"]["B-R"]["SAME"]["cp"], -3, 5)
        self.assertAlmostEqual(out["fits"]["B-R"]["MOB_B"]["cp"], 0, 5)
        self.assertEqual((out["verdicts"]["C"], out["verdicts"]["S"]), ("COLOUR_COST", "SPECIFIC"))

    def test_pure_obstruction_is_not_read_as_colour(self):
        out, _ = self.verdicts(mobility=2)
        self.assertAlmostEqual(out["fits"]["B-R"]["MOB_B"]["cp"], 2, 5)
        self.assertEqual((out["verdicts"]["C"], out["verdicts"]["M"]), ("NEGLIGIBLE", "OBSTRUCTION_COSTS"))

    def test_a_cost_shared_with_rooks_is_not_a_bishop_effect(self):
        out, _ = self.verdicts(colour=-3, rook_too=True)
        self.assertNotEqual(out["verdicts"]["C"], "COLOUR_COST")
        fits = {"B-R": {"SAME": dict(cp=-3, low=-4, high=-2), "MOB_B": dict(cp=0, low=-1, high=1)},
                "N-R": {"SAME": dict(cp=-2, low=-3, high=-1)}, "B-N": {"SAME": dict(cp=-1, low=-2, high=-.1)}}
        self.assertEqual(S.judge(fits)["S"], "NOT_SPECIFIC")

    def test_boards_differ_only_as_claimed(self):
        board = chess.Board("4k3/8/8/8/8/2P5/1B6/4K3 w - - 0 1")
        self.assertEqual(list(S.steps(board, chess.B2)), [(chess.C3, chess.C4)])
        a, b = S.edited(board, chess.B2, "N"), S.edited(board, chess.B2, "N", (chess.C3, chess.C4))
        self.assertEqual((a.piece_at(chess.B2).symbol(), b.piece_at(chess.C4).symbol(), b.piece_at(chess.C3)), ("N", "P", None))
        g0, g1 = S.geometry(board, chess.B2, chess.C3), S.geometry(S.edited(board, chess.B2, "B", (chess.C3, chess.C4)), chess.B2, chess.C4)
        self.assertEqual((g0["SAME"], g1["SAME"], g0["DEF_B"], g1["DEF_B"], g0["MOB_B"], g1["MOB_B"]), (1, 0, 1, 0, 3, 9))

    def test_checks_are_excluded(self):
        board = chess.Board("4k3/8/8/8/8/8/4B3/4K3 w - - 0 1")
        self.assertIsNotNone(S.edited(board, chess.E2, "B"))
        self.assertIsNone(S.edited(board, chess.E2, "R"))

    def test_failed_gate_holds(self):
        _, rows = self.verdicts()
        rows[0]["delta"]["B"][0] += 50
        self.assertEqual(set(S.analyze(rows, 50)["verdicts"].values()), {"HOLD"})


if __name__ == "__main__":
    unittest.main()
