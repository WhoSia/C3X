import random
import unittest

import chess

import bishop_colour_search as D
import bishop_colour_swap as S
from test_bishop_colour_swap import UNIT, network

OK = {"G1": {"pass": True}, "G2": {"pass": True}}


def rows(static, deep, n=120, cost_few=None):
    """Exact synthetic rows: y = coefficient * SAME, other covariates random."""
    rng, out = random.Random(3), []
    for i in range(n):
        name = f"{rng.randrange(16):x}{i}"
        for _ in range(4):
            x = {k: rng.choice((-1, 0, 1)) for k in S.NAMES[1:]}
            x["SAME"] = rng.choice((-1, 1))
            group = D.GROUPS[i % 2]
            s = cost_few if group == "FEW" and cost_few is not None else static
            out.append({"position": name, "group": group, "x": x,
                        "y": {"STATIC": s * x["SAME"] + rng.gauss(0, 1), "DEPTH_6": 0.0, "DEPTH_12": deep * x["SAME"] + rng.gauss(0, 1)}})
    return out


class BishopSearchTests(unittest.TestCase):
    def setUp(self):
        self.least, D.LEAST = D.LEAST, 50

    def tearDown(self):
        D.LEAST = self.least

    def test_verdicts(self):
        self.assertEqual(D.analyze(rows(-5, 0, cost_few=0), OK, 200)["verdicts"], {"A": "NEGLIGIBLE", "B": "NEGLIGIBLE", "D": "NEGLIGIBLE", "T": "FADES_WITH_PIECES"})
        out = D.analyze(rows(-5, -5, cost_few=-9), OK, 200)["verdicts"]
        self.assertEqual(out, {"A": "COST", "B": "COST", "D": "COST", "T": "GROWS"})

    def test_holds(self):
        self.assertEqual(set(D.analyze(rows(-5, 0), {**OK, "G2": {"pass": False}}, 50)["verdicts"].values()), {"HOLD"})
        self.assertEqual(set(D.analyze(rows(-5, 0, n=40), OK, 50)["verdicts"].values()), {"HOLD"})

    def test_label_margins(self):
        e = lambda low, cp, high: D.label({"low": low, "cp": cp, "high": high})
        self.assertEqual([e(-3, -2, -1), e(-1.5, 0, 1.5), e(1, 2, 3), e(-3, 0, 1), e(-1.2, -.6, -.1)],
                         ["COST", "NEGLIGIBLE", "BONUS", "INCONCLUSIVE", "NEGLIGIBLE"])

    def test_measure_matches_the_injected_interaction_for_either_side_to_move(self):
        value = network(colour=-3)
        score = lambda x: {"STATIC": value(x)[1] / UNIT}
        for turn in "wb":
            board = chess.Board(f"4k3/8/8/8/8/2P5/1B6/4K3 {turn} - - 0 1")
            out = D.measure(("k", "FEW", board, chess.B2), score)
            # c3 is the bishop's colour, c4 is not: the step saves the cost.
            self.assertEqual([r["x"]["SAME"] for r in out], [-1])
            self.assertAlmostEqual(out[0]["y"]["STATIC"], 3)

    def test_groups_respect_piece_count(self):
        rng, seen = random.Random(5), set()
        for _ in range(60):
            board, moves = chess.Board(), []
            while len(moves) < 160 and not board.is_game_over():
                m = rng.choice(list(board.legal_moves)); moves.append(m.uci()); board.push(m)
            found = D.position(moves)
            if found:
                _, group, b, square = found
                seen.add(group)
                self.assertEqual(chess.popcount(b.occupied) <= 16, group == "FEW")
                self.assertEqual(b.piece_type_at(square), chess.BISHOP)
            last = {}
            for h, (game, group, b, square) in D.positions2(moves):
                self.assertEqual(chess.popcount(b.occupied) <= 16, group == "FEW")
                self.assertEqual(b.piece_type_at(square), chess.BISHOP)
                self.assertGreaterEqual(b.ply() - last.get(group, -8), D.SPACING)
                last[group] = b.ply()
        self.assertEqual(seen, set(D.GROUPS))


if __name__ == "__main__":
    unittest.main()
