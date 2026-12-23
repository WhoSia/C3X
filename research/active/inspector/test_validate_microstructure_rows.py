import unittest
import chess
import validate_microstructure_rows as V


class ReceiptGeometry(unittest.TestCase):
    def test_sole_blocker_and_mutant(self):
        b=chess.Board("k3r3/8/8/8/4N3/8/4P3/4K3 w - - 0 1")
        a,m,z=map(chess.parse_square,("e8","e4","e1"))
        self.assertFalse(V.ray(a,m,z,b))
        b.remove_piece_at(chess.E2)
        self.assertTrue(V.ray(a,m,z,b))

    def test_changed_nonattacker(self):
        b=chess.Board("k3r3/8/8/8/4N3/8/8/4K3 w - - 0 1")
        c=b.copy();c.remove_piece_at(chess.E8);c.set_piece_at(chess.A4,chess.Piece(chess.ROOK,False))
        self.assertTrue(V.moves_only([b,c],[chess.E8,chess.A4]))
        c.remove_piece_at(chess.E4)
        self.assertFalse(V.moves_only([b,c],[chess.E8,chess.A4]))
