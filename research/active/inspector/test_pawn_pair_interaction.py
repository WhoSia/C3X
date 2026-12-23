import unittest
import chess
import pawn_pair_interaction as D


class PawnPair(unittest.TestCase):
    def test_doubled_and_control(self):
        b=chess.Board("k7/8/8/8/3P4/4P3/8/7K w - - 0 1")
        cases=D.cases(b,"fixture")
        self.assertEqual(set(cases),{"doubled","control"})
        for k,r in cases.items():
            x=chess.parse_square(r["x"]); f,g=map(chess.parse_square,r["placements"])
            self.assertNotEqual(chess.square_file(x),chess.square_file(f))
            self.assertEqual(chess.square_file(x)==chess.square_file(g),k=="doubled")
            self.assertEqual(chess.square_rank(f),chess.square_rank(g))
            self.assertTrue(all(D.P.safe(chess.Board(w)) for w in r["fens"]))

    def test_no_pair(self):
        self.assertFalse(D.cases(chess.Board("k7/8/8/8/3P4/8/8/7K w - - 0 1"),"fixture"))
