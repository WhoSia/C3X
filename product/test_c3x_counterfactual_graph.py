import copy,unittest
import chess
from c3x_counterfactual_graph import CaptureKey,CounterfactualGraph,branch
class GraphTest(unittest.TestCase):
    def test_same_capture_unavailable_and_replay(self):
        b=chess.Board("6k1/8/8/3p4/8/8/4Q3/4K3 w - - 0 1")
        g=CounterfactualGraph();p=g.build(b,"e2e4","e2f3")
        self.assertTrue(g.verify(b,p));e=p["edges"][0]
        self.assertEqual(e["capture"]["uci"],"d5e4")
        self.assertEqual(e["branches"][0]["loss_cp"],900)
        self.assertEqual(e["branches"][1]["status"],"ILLEGAL")
        self.assertIsNone(e["direction"])
        x=copy.deepcopy(p);x["edges"][0]["branches"][0]["loss_cp"]=0
        with self.assertRaises(ValueError):g.verify(b,x)
        rev=g.build(b,"e2f3","e2e4")
        self.assertEqual(rev["edges"][0]["id"],e["id"])
        self.assertEqual(rev["edges"][0]["branches"],e["branches"][::-1])
    def test_ep_capture_square(self):
        b=chess.Board("6k1/8/8/3pP3/8/8/8/4K3 w - d6 0 1")
        k=CaptureKey.read(b,chess.Move.from_uci("e5d6"))
        self.assertEqual((k.square,k.victim),("d5","p"))
    def test_same_move_different_victim(self):
        b=chess.Board("6k1/8/8/3p4/8/8/4Q3/4K3 w - - 0 1")
        k=CaptureKey("d5e4","p","R","e4")
        self.assertEqual(branch(b,"e2e4",k)["status"],"DIFFERENT_CAPTURE")
    def test_no_graph_for_equal_empty_opening(self):
        self.assertEqual(CounterfactualGraph().build(chess.Board(),"e2e4","d2d4")["edges"],[])
if __name__=="__main__":unittest.main()
