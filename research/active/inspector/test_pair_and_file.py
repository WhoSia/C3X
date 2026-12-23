import unittest

import chess
import numpy as np

import pair_and_file as P

# White: Bc1 and Bf1 or Bc1 and Nf1; rook a1 with a pawn ahead, no other a-pawn.
PAIR = "4k3/3p2pp/8/8/8/5B2/3P2PP/2B1K3 w - - 0 30"
KNIGHT = "4k3/3p2pp/8/8/8/5N2/3P2PP/2B1K3 w - - 0 30"
ROOK = "4k3/3p2pp/8/8/P7/8/6PP/R3K3 w - - 0 30"
ENEMY = "4k3/p2p2pp/8/8/8/8/6PP/R3K3 w - - 0 30"


def rows(pair=20, knight=0, own=20, enemy=20, far=0, n=220, spread=5):
    rng = np.random.default_rng(3)
    v = lambda m: float(m + rng.normal(0, spread))
    out = [{"kind": k, "place": 0, "stack": 3, "pawns": 5, "cp": {"MAIN": v(m)}} for k, m in (("PAIR", pair), ("KNIGHT", knight)) for _ in range(n)]
    return out + [{"kind": k, "place": i, "stack": 3, "pawns": 5, "cp": {"MAIN": v(m), "FAR": v(far)}} for k, m in (("OWN", own), ("ENEMY", enemy)) for i in range(3) for _ in range(n // 3)]


class PairAndFileTests(unittest.TestCase):
    def test_only_one_man_slides_and_each_step_changes_its_colour(self):
        light = lambda s: bool(chess.BB_LIGHT_SQUARES >> s & 1)
        for fen, kind in ((PAIR, "PAIR"), (KNIGHT, "KNIGHT"), (ROOK, "OWN"), (ENEMY, "ENEMY")):
            for key in map(str, range(8)):
                c = P.worlds(chess.Board(fen), key, kind)
                full, bare = ([chess.Board(f) for f in c[k]] for k in ("full", "bare"))
                x = chess.parse_square(c["x"])
                kept = set.intersection(*(set(b.piece_map()) for b in full))
                moved = [next(iter(set(b.piece_map()) - kept)) for b in full]
                self.assertEqual(full[c["place"]].board_fen(), chess.Board(fen).board_fen())
                self.assertEqual((len(full), len({chess.square_rank(s) for s in moved})), (P.PLACES[kind], 1))
                for a, b in zip(full, bare):
                    a.remove_piece_at(x)
                    self.assertEqual(a.board_fen(), b.board_fen())
                if kind == "PAIR":
                    self.assertEqual([light(s) != light(x) for s in moved], [True, False, True, False])
                if kind in ("OWN", "ENEMY"):
                    self.assertEqual([chess.square_file(s) == chess.square_file(x) for s in moved], [True, False, False])

    def test_refusals(self):
        self.assertIsNone(P.worlds(chess.Board(KNIGHT), "k", "PAIR"))
        self.assertIsNone(P.worlds(chess.Board(PAIR), "k", "KNIGHT"))
        self.assertIsNone(P.worlds(chess.Board(ROOK), "k", "ENEMY"))
        # a second a-pawn, and a pawn behind the rook
        self.assertIsNone(P.worlds(chess.Board("4k3/p1p3pp/8/8/P7/8/6PP/R3K3 w - - 0 30"), "k", "OWN"))
        self.assertIsNone(P.worlds(chess.Board("4k3/3p2pp/8/R7/P7/8/6PP/4K3 w - - 0 30"), "k", "OWN"))

    def verdict(self, first, second=None, gate=True):
        return tuple(P.analyze({"1": first, "2": second or first}, {"parity": {"pass": gate}}, 400)["verdict"].values())

    def test_verdicts(self):
        self.assertEqual(self.verdict(rows()), ("SHOWN",) * 3)
        self.assertEqual(self.verdict(rows(0, 0, 0, 0)), ("NEGLIGIBLE",) * 3)
        self.assertEqual(self.verdict(rows(knight=20, far=20)), ("NOT_SHOWN",) * 3)
        self.assertEqual(self.verdict(rows(), rows(pair=-20)), ("NOT_SHOWN", "SHOWN", "SHOWN"))
        self.assertEqual(self.verdict(rows(n=199)), ("HOLD",) * 3)
        self.assertEqual(self.verdict(rows(), gate=False), ("HOLD",) * 3)


if __name__ == "__main__":
    unittest.main()
