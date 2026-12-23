import unittest
import chess
import pin_microstructure as P


class Microstructure(unittest.TestCase):
    def test_triple_preserves_attack_and_range(self):
        b=chess.Board("k3r3/8/8/8/4N3/8/8/4K3 w - - 0 1")
        r=P.variants(b,"fixture")
        self.assertIsNotNone(r)
        target=chess.parse_square(r["victim_square"])
        boards=[chess.Board(f) for f in r["fens"]]
        self.assertEqual([w.is_pinned(w.turn,target) for w in boards],[True,False,False])
        for w,s in zip(boards,r["attacker_squares"]):
            sq=chess.parse_square(s)
            self.assertTrue(P.safe(w))
            self.assertIn(target,w.attacks(sq))
            self.assertEqual(chess.square_distance(sq,target),r["distance"])
        self.assertEqual(r["mobility"][0],0)
        self.assertGreater(r["mobility"][1],0)

    def test_no_slider_no_case(self):
        self.assertIsNone(P.variants(chess.Board("k7/8/8/8/4N3/8/8/4K3 w - - 0 1"),"x"))

    def test_deterministic(self):
        b=chess.Board("k3r3/8/8/8/4N3/8/8/4K3 w - - 0 1")
        self.assertEqual(P.variants(b,"fixture"),P.variants(b,"fixture"))
