import unittest

import chess
import numpy as np

import pawn_neighbours as P

# White pawns b2, c4 and h2; black pawns b7, g7. X and Y are b2 and c4 in some order.
FEN = "4k3/1p4p1/8/8/2P5/8/1P5P/4K3 w - - 0 40"


def rows(doubled=20, neighbour=20, far=0, n=60, spread=5):
    rng = np.random.default_rng(3)
    return [{"place": k, "stack": 3, "ranks": 1, "other_ahead": True, "cp": {"DOUBLED": doubled + rng.normal(0, spread), "NEIGHBOUR": neighbour + rng.normal(0, spread), "FAR": far + rng.normal(0, spread)}} for k in P.PLACES for _ in range(n)]


class NeighbourTests(unittest.TestCase):
    def test_only_the_file_of_one_pawn_changes(self):
        for key in map(str, range(12)):
            c = P.worlds(chess.Board(FEN), key)
            full, bare = ([chess.Board(f) for f in c[k]] for k in ("full", "bare"))
            x = chess.parse_square(c["x"])
            spots = [set(b.pieces(chess.PAWN, chess.WHITE)) for b in full]
            kept = set.intersection(*spots)
            moved = [next(iter(s - kept)) for s in spots]
            self.assertIn(x, kept)
            self.assertEqual(len({chess.square_rank(s) for s in moved}), 1)
            self.assertEqual([abs(chess.square_file(s) - chess.square_file(x)) for s in moved], [0, 1, 2, 3])
            self.assertEqual(full[c["place"]].board_fen(), chess.Board(FEN).board_fen())
            for a, b in zip(full, bare):
                a.remove_piece_at(x)
                self.assertEqual(a.board_fen(), b.board_fen())

    def test_refuses_other_pawns_near_and_same_rank(self):
        self.assertIsNone(P.worlds(chess.Board("4k3/1p4p1/8/8/2P5/8/PP2P3/4K3 w - - 0 40"), "k"))
        self.assertIsNone(P.worlds(chess.Board("4k3/8/8/8/8/8/1PP5/4K3 w - - 0 40"), "k"))

    def verdict(self, first, second=None, gate=True):
        return P.analyze({"1": first, "2": second or first}, {"parity": {"pass": gate}}, 400)["verdict"]

    def test_verdicts(self):
        self.assertEqual(self.verdict(rows()), {"DOUBLED": "SHOWN", "NEIGHBOUR": "SHOWN"})
        self.assertEqual(self.verdict(rows(20, 0)), {"DOUBLED": "SHOWN", "NEIGHBOUR": "NEGLIGIBLE"})
        self.assertEqual(self.verdict(rows(), rows(20, -20))["NEIGHBOUR"], "NOT_SHOWN")
        self.assertEqual(self.verdict(rows(far=20)), {"DOUBLED": "NOT_SHOWN", "NEIGHBOUR": "NOT_SHOWN"})
        self.assertEqual(self.verdict(rows(n=49))["DOUBLED"], "HOLD")
        self.assertEqual(self.verdict(rows(), gate=False)["DOUBLED"], "HOLD")


if __name__ == "__main__":
    unittest.main()
