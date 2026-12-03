import unittest
import chess
from c3x_candidate_hypotheses import HypothesisComposer,liability,rook_files
class Hypotheses(unittest.TestCase):
    def test_capture_witness_and_swap(self):
        b=chess.Board("4k3/8/8/3p4/8/8/4Q3/4K3 w - - 0 1")
        p=HypothesisComposer().compose(b,"e2e4","e2f3")
        r=p["observations"][0]
        self.assertEqual(r["values"],[900,0])
        self.assertEqual(r["direction"],-1)
        self.assertEqual(r["witnesses"][0]["trace_uci"][:2],["e2e4","d5e4"])
        self.assertFalse(p["preference_explained"])
        s=HypothesisComposer().compose(b,"e2f3","e2e4")["observations"][0]
        self.assertEqual(s["values"],r["values"][::-1]);self.assertEqual(s["direction"],1)
    def test_shared_opening_and_no_fake_reason(self):
        p=HypothesisComposer().compose(chess.Board(),"g1f3","b1c3")
        self.assertEqual(p["selected"],[])
        self.assertFalse(p["preference_explained"])
    def test_legal_recapture_removes_loss(self):
        b=chess.Board("4k3/8/8/3p4/8/5P2/4Q3/4K3 w - - 0 1")
        r=liability(b,chess.Move.from_uci("e2e4"))
        self.assertEqual(r["loss_cp"],800)
        self.assertTrue(any(x["uci"]=="f3e4" for x in r["rows"][0]["own_moves"]))
    def test_probe_injection(self):
        p=HypothesisComposer([]).compose(chess.Board(),"e2e4","d2d4")
        self.assertEqual(p["observations"],[])
if __name__=="__main__":unittest.main()
