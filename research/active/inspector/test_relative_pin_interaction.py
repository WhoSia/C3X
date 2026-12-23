import unittest
import chess
import relative_pin_interaction as R


class RelativePin(unittest.TestCase):
    def test_relative_not_absolute(self):
        b=chess.Board("k3r3/8/8/8/4N3/8/4Q3/7K w - - 0 1")
        r=R.cases(b,"fixture")
        self.assertIsNotNone(r)
        t=chess.parse_square(r["victim_square"]); q=chess.parse_square(r["queen_square"])
        u,v=map(chess.parse_square,r["attacker_squares"])
        self.assertFalse(R.between(u,t,q));self.assertTrue(R.between(v,t,q))
        self.assertEqual(chess.square_distance(u,t),chess.square_distance(v,t))
        for i,f in enumerate(r["fens"]):
            w=chess.Board(f)
            self.assertTrue(R.P.safe(w))
            self.assertFalse(w.is_pinned(w.turn,t))
            self.assertEqual(w.piece_at(q) is not None,i<2)

    def test_no_rear_queen(self):
        self.assertIsNone(R.cases(chess.Board("k3r3/8/8/8/4N3/8/8/4K3 w - - 0 1"),"x"))

    def test_second_blocker_invalidates_ray(self):
        b=chess.Board("k3r3/8/8/8/4N3/4P3/4Q3/7K w - - 0 1")
        r=R.cases(b,"fixture")
        if r:
            t=chess.parse_square(r["victim_square"]); q=chess.parse_square(r["queen_square"])
            w=chess.Board(r["fens"][1])
            self.assertFalse(chess.between(t,q)&w.occupied)
