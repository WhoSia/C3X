import copy
import unittest
import chess
from c3x_goal_certificate import construct,verify,prefix,measures,observed_goals

class GoalCertificateTest(unittest.TestCase):
    def fixture(self):
        b=chess.Board()
        trace=["e2e4","e7e5","g1f3","b8c6"]
        # Find a valid legal certificate in a deterministic finite set.
        for a in sorted(b.legal_moves,key=lambda m:m.uci()):
            x=b.copy();x.push(a)
            for v in list(x.legal_moves)[:3]:
                y=x.copy();y.push(v)
                for w in list(y.legal_moves)[:3]:
                    z=y.copy();z.push(w)
                    for t in list(z.legal_moves)[:3]:
                        tr=[m.uci() for m in (a,v,w,t)]
                        r=construct(b,tr)
                        if r["certificate"]:return b,tr,r["certificate"]
        self.fail("fixture has no certificate")
    def test_exact_support_and_tamper(self):
        b,tr,c=self.fixture();self.assertTrue(verify(b,c))
        for mutation in ("rows","goals","baseline","history"):
            x=copy.deepcopy(c)
            if mutation=="rows":x["rows"].pop()
            if mutation=="goals":x["goals"]=[]
            if mutation=="baseline":x["baseline"]["central"]+=1
            if mutation=="history":x["history_uci"]=["e2e4"]
            with self.assertRaises(ValueError):verify(b,x)
    def test_early_stop_matches_full_oracle(self):
        b=chess.Board()
        for tr in (["e2e4","e7e5","g1f3","b8c6"],["d2d4","d7d5","c2c4","e7e6"]):
            q,base=prefix(b,tr);goals={"central","material","mobility"};terminal=False
            for m in q.legal_moves:
                end=q.copy(stack=True);end.push(m)
                terminal|=end.is_game_over(claim_draw=False)
                goals.difference_update(observed_goals(base,measures(end,b.turn)))
            r=construct(b,tr)
            self.assertEqual(set(r["certificate"]["goals"]) if r["certificate"] else set(),set() if terminal else goals)
            self.assertLessEqual(r["examined"],r["legal_count"])
    def test_illegal_prefix_and_wrong_history(self):
        b=chess.Board()
        with self.assertRaises(ValueError):construct(b,["e2e5"]*4)
        b,tr,c=self.fixture()
        with self.assertRaises(ValueError):verify(chess.Board("8/8/8/8/8/8/K7/7k w - - 0 1"),c)
if __name__=="__main__":unittest.main()
