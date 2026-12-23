import os
import unittest

import chess

import c3x_aims as A


class AimTests(unittest.TestCase):
    B = chess.Board("r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3")

    def test_families_from_two_lines(self):
        out = A.aims(self.B, ["g8f6", "e1g1", "f6e4", "d2d4"], ["f7f6", "d2d4", "e5d4", "f3d4"])
        self.assertEqual({k: (chess.square_name(v["square"]), v["piece"], v["ply"], v["side"]) for k, v in out.items()},
                         {"OPP_UNIT": ("d2", chess.PAWN, 1, chess.WHITE), "OPP_TAKES": ("d4", chess.PAWN, 3, chess.WHITE),
                          "OWN_UNIT": ("f6", chess.KNIGHT, 2, chess.BLACK), "OWN_TAKES": ("e4", chess.PAWN, 2, chess.BLACK)})
        with self.assertRaisesRegex(ValueError, "ILLEGAL"):
            A.aims(self.B, ["e2e4"], [])

    def test_a_king_is_no_unit(self):
        self.assertNotIn("OPP_UNIT", A.aims(self.B, ["g8f6"], ["f7f6", "e1g1"]))

    def test_bans_cover_substitutes_but_not_quiet_moves_or_the_other_side(self):
        b = chess.Board("4k3/8/8/3p4/8/2N1Q3/8/4K3 w - - 0 1")
        no = A.takes(chess.WHITE, chess.D5)
        ban = lambda uci, codes: A.forbidden(b, chess.Move.from_uci(uci), codes)
        b.push_uci("e3d3"); b.push_uci("e8f8")
        self.assertEqual([ban(m, no) for m in ("c3d5", "d3d5", "d3d4", "c3b5")], [True, True, False, False])
        self.assertEqual([ban(m, A.stays(chess.WHITE, chess.KNIGHT, chess.C3)) for m in ("c3d5", "c3b1", "d3d5")], [True, True, False])
        self.assertFalse(ban("c3d5", A.takes(chess.BLACK, chess.D5)))

    def test_a_side_in_check_is_exempt(self):
        b = chess.Board("4k3/8/8/8/8/8/4r3/4K1N1 w - - 0 1")
        self.assertFalse(A.forbidden(b, chess.Move.from_uci("e1e2"), A.takes(chess.WHITE, chess.E2)))

    def test_control_is_another_target_of_the_same_kind(self):
        out = A.aims(self.B, ["g8f6", "e1g1", "f6e4"], ["f7f6", "d2d4", "e5d4", "f3d4"])
        for family, aim in out.items():
            for n in range(20):
                other = A.control(family, aim, n)
                self.assertEqual(len(other), len(aim["codes"]))
                self.assertFalse(set(other) & set(aim["codes"]))
                self.assertEqual({c[0] for c in other}, {c[0] for c in aim["codes"]})
        lone = {"side": chess.WHITE, "square": chess.A2, "fen": "4k3/8/8/8/8/8/P7/4K3 w - - 0 1"}
        self.assertIsNone(A.control("OPP_UNIT", lone, 0))
        self.assertIsNone(A.control("OPP_TAKES", {**lone, "square": chess.A7}, 0))


class NativeTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("C3X_STOCKFISH"), "C3X_STOCKFISH unset: HOLD")
    def test_stock_engine_is_refused(self):
        self.assertFalse(A.capability(os.environ["C3X_STOCKFISH"])["pass"])

    @unittest.skipUnless(os.environ.get("C3X_CASTLING_ENGINE"), "C3X_CASTLING_ENGINE unset: HOLD")
    def test_built_engine_counts_match(self):
        self.assertTrue(A.capability(os.environ["C3X_CASTLING_ENGINE"])["pass"])


if __name__ == "__main__":
    unittest.main()
