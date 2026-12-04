import copy,unittest
import chess
from c3x_relational_contrast import Relation,relations,RelationalContrast
class RelationalTests(unittest.TestCase):
    def test_stationary_ray_opened(self):
        b=chess.Board("4k3/8/8/8/r2N3R/8/8/4K3 w - - 0 1")
        g=RelationalContrast();p=g.build(b,"d4f5","h4h5")
        self.assertTrue(g.verify(b,p))
        # second candidate relocates the target, so not a stationary relation
        e=next(e for e in p["edges"] if e["kind"]=="attack" and e["squares"]==["a4","h4"])
        self.assertEqual(e["present"],[True,False]);self.assertFalse(e["stationary"])
        # both candidate moves keep rook and victim fixed, one opens the ray
        q=g.build(b,"d4f5","e1e2")
        e=next(e for e in q["edges"] if e["kind"]=="attack" and e["squares"]==["a4","h4"])
        self.assertTrue(e["stationary"])
        self.assertEqual(e["present"],[True,False])
        rev=g.build(b,"e1e2","d4f5")
        self.assertEqual(next(x for x in rev["edges"] if x["id"]==e["id"])["present"],[False,True])
        bad=copy.deepcopy(q);bad["edges"][0]["present"].reverse()
        with self.assertRaises(ValueError):g.verify(b,bad)
    def test_shield_stops_at_two_occupants(self):
        b=chess.Board("4k3/8/8/8/r2N3R/8/8/4K3 w - - 0 1")
        self.assertIn(Relation("shield",("a4","d4","h4"),("r","N","R")),relations(b))
        self.assertNotIn(Relation("attack",("a4","h4"),("r","R")),relations(b))
    def test_pinned_attack_is_geometry_not_legal_capture(self):
        b=chess.Board("4r1k1/8/8/3p4/4N3/8/8/4K3 w - - 0 1")
        self.assertIn(Relation("attack",("e4","d6"),("N","p")),relations(chess.Board("4r1k1/8/3p4/8/4N3/8/8/4K3 w - - 0 1")))
        self.assertNotIn(chess.Move.from_uci("e4d6"),chess.Board("4r1k1/8/3p4/8/4N3/8/8/4K3 w - - 0 1").legal_moves)
    def test_initial_pair_and_replay_identity(self):
        b=chess.Board();g=RelationalContrast();p=g.build(b,"e2e4","d2d4")
        self.assertTrue(g.verify(b,p));self.assertFalse(p["receipt"]["causal_preference_proven"])
        self.assertEqual(len({e["id"] for e in p["edges"]}),len(p["edges"]))
if __name__=="__main__":unittest.main()
