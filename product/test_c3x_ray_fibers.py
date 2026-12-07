import unittest
import chess
from c3x_ray_fibers import ray_fibers,candidate_delta,contrast_projection

class RayFiberTests(unittest.TestCase):
    def find(self,b,squares):
        return next(r for r in ray_fibers(b) if r["squares"]==squares)
    def test_same_human_label_different_context(self):
        a=chess.Board("4k3/3n4/8/1B6/8/8/8/4K3 b - - 0 1")
        b=chess.Board("4k3/3n4/8/1B6/8/8/P7/4K3 b - - 0 1")
        x,y=[self.find(v,["b5","d7","e8"]) for v in (a,b)]
        self.assertEqual(x["geometry"]["labels"],["xray","absolute_pin"])
        self.assertEqual(x["shape_id"],y["shape_id"])
        self.assertEqual(x["legal"]["front_legal"],[])
        self.assertTrue(x["legal"]["front_pseudo"])
        # An irrelevant distant pawn can produce a collision: this is not
        # an injective map from full board positions.
        self.assertNotEqual(a.fen(),b.fen())
        self.assertEqual(x["context_id"],y["context_id"])
        c=chess.Board("4k3/3n4/2p5/1B6/8/8/8/4K3 b - - 0 1")
        # c6 blocks the original ray; verify it cannot be called this pin.
        self.assertFalse(any(r["squares"]==["b5","d7","e8"] for r in ray_fibers(c)))
    def test_queen_relative_pin_and_skewer(self):
        b=chess.Board("k3q3/3n4/8/1B6/8/8/8/6K1 b - - 0 1")
        x=self.find(b,["b5","d7","e8"])
        self.assertIn("relative_pin_geometry",x["geometry"]["labels"])
        self.assertGreater(len(x["legal"]["front_legal"]),0)
        self.assertIn("REAR_CAPTURE_LEGAL",x["legal"]["front_counts"])
        b=chess.Board("4r2k/8/8/8/8/4K3/4Q3/8 w - - 0 1")
        x=self.find(b,["e8","e3","e2"])
        self.assertIn("royal_skewer_geometry",x["geometry"]["labels"])
        self.assertTrue(x["legal"]["front_legal"])
        self.assertEqual(sum(x["legal"]["counts"].values()),b.legal_moves.count())
    def test_same_label_distinct_shape_projection(self):
        b=chess.Board("4k3/3n1n2/8/5B2/2B5/8/8/4K3 w - - 0 1")
        self.assertTrue(b.is_valid())
        a,c=(candidate_delta(b,u) for u in ("c4b5","f5g6"))
        d=contrast_projection(a,c)
        r=next(r for r in d["rows"] if r["label"]=="absolute_pin" and r["role"]=="mover_attacks")
        self.assertEqual(r["status"],"DIFFERENT_SHAPE_MULTISET")
        self.assertEqual(r["a"][0]["distances"],[2,1])
        self.assertEqual(r["b"][0]["distances"],[1,1])
    def test_nonmoving_victim_unknown_and_created(self):
        b=chess.Board("4k3/3n4/8/8/2B5/8/8/4K3 w - - 0 1")
        d=candidate_delta(b,"c4b5")
        x=next(x for x in d["created"] if x["squares"]==["b5","d7","e8"])
        self.assertIsNotNone(x["legal"])
        c=b.copy();c.push_uci("c4b5")
        c.push_uci("e8f7")
        self.assertTrue(c.is_valid())
        # On the original attacker's turn the victim reply partition is not
        # measured; no forced turn modification.
        d=ray_fibers(chess.Board("k3q3/3n4/8/1B6/8/8/8/6K1 w - - 0 1"))
        x=next(x for x in d if x["squares"]==["b5","d7","e8"])
        self.assertIsNone(x["legal"])
if __name__=="__main__":unittest.main()
