import unittest
import chess
from c3x_strategy_reconstruction import partial_strategy,play,principal_subset

def rank(b,k):
    return sorted(m.uci() for m in b.legal_moves)[:k]
def solve(b,p):
    return rank(b,1)[0],"BASELINE"
def evaluate(b):
    return {"score":.5}

class ReconstructionTests(unittest.TestCase):
    def test_partial_strategy_and_principal_subset(self):
        b=chess.Board()
        g=partial_strategy(b,"e2e4",rank,horizon=5,k=2)
        self.assertEqual(len(g),6)
        p=principal_subset(g,b,"e2e4",rank,horizon=5)
        self.assertEqual(len(p),2)
        self.assertTrue(set(p.items())<=set(g.items()))
        self.assertEqual(b.fen(),chess.STARTING_FEN)
    def test_play_records_all_options(self):
        r=play(chess.Board(),"e2e4",rank,solve,evaluate,horizon=5,k=2)
        self.assertEqual(len(r["line"]),5)
        self.assertEqual(len(r["steps"]),2)
        for s in r["steps"]:self.assertEqual(len(s["options"]),2)
    def test_reject_illegal_and_nonfinite(self):
        with self.assertRaises(ValueError):play(chess.Board(),"e2e4",rank,lambda b,p:("0000","BAD"),evaluate)
        with self.assertRaises(ValueError):play(chess.Board(),"e2e4",rank,solve,lambda b:{"score":float("nan")})
    def test_terminal_candidate(self):
        b=chess.Board()
        for u in ["f2f3","e7e5","g2g4"]:b.push_uci(u)
        self.assertEqual(partial_strategy(b,"d8h4",rank),{})
        r=play(b,"d8h4",rank,solve,evaluate)
        self.assertEqual(r["line"],["d8h4"])
        self.assertEqual(r["steps"],[])
if __name__=="__main__":unittest.main()
