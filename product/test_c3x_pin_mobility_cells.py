import unittest
import chess
from c3x_pin_mobility_cells import classify,candidate_pairs
class PinMobilityTests(unittest.TestCase):
    def test_four_cells(self):
        for fen,cell in (
            ("4k3/3n4/8/1B6/8/8/8/4K3 b - - 0 1","absolute_immobile"),
            ("k3q3/3n4/8/1B6/8/8/8/6K1 b - - 0 1","relative_mobile"),
            ("n3k3/2p5/1p6/8/8/8/8/4K3 b - - 0 1","unpinned_blocked"),
            ("4k3/3n4/8/8/8/3B4/8/4K3 b - - 0 1","unpinned_mobile")):
            b=chess.Board(fen);t=next(iter(b.pieces(chess.KNIGHT,b.turn)))
            self.assertEqual(classify(b,t)["cell"],cell)
    def test_queen_pin_is_not_forced_loss(self):
        b=chess.Board("k3q3/3n4/8/1B6/8/8/8/6K1 b - - 0 1")
        c=classify(b,chess.D7)
        self.assertTrue(c["exposes_queen"])
        self.assertTrue(c["legal"])
    def test_initial_support(self):
        self.assertEqual(candidate_pairs(chess.Board()),[])
if __name__=="__main__":unittest.main()
