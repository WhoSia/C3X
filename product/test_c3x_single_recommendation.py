import unittest
import chess
from c3x_single_recommendation import plan_scope,common_consequences,recommendation,explain

class SingleRecommendationTests(unittest.TestCase):
    def test_terminal_root(self):
        b=chess.Board()
        for u in ["f2f3","e7e5","g2g4"]:b.push_uci(u)
        t=["d8h4"]
        tree={"root_uci":t[0],"tree":[{"terminal":True,"trace_uci":t}],"leaf_paths":[{"trace_uci":t}]}
        paths,cov=plan_scope(b,tree)
        self.assertTrue(paths[0]["terminal"])
        self.assertEqual(cov,[])
        self.assertEqual(common_consequences(b,paths)["common_plies"],1)
    def test_two_responses_and_scope(self):
        b=chess.Board()
        a=["e2e4","d7d5","e4d5"];c=["e2e4","e7e5","g1f3"]
        def row(t):
            return {"terminal":False,"opponent_move":{"action_uci":t[1]},"own_best_move_or_null":{"action_uci":t[2]},"trace_uci":t,"next_opponent_replies":[]}
        tree={"root_uci":"e2e4","tree":[row(a),row(c)],"leaf_paths":[{"trace_uci":a},{"trace_uci":c}]}
        p,v=plan_scope(b,tree)
        self.assertEqual(v[0]["legal"],20)
        self.assertEqual(v[0]["sampled"],2)
        s=common_consequences(b,p)["concepts"]["material"]
        self.assertEqual(s["common_horizon_values"],[100,0])
        self.assertFalse(s["all_sampled_equal"])
        self.assertEqual(s["counterexample_indices"],[1])
        tree["leaf_paths"].pop()
        with self.assertRaisesRegex(ValueError,"R88_LEAF_SCOPE"):plan_scope(b,tree)
    def test_invalid_before_search(self):
        b=chess.Board("8/8/8/8/8/8/4k3/4K3 w - - 0 1")
        with self.assertRaisesRegex(ValueError,"R88_INVALID_ROOT"):recommendation(b,None)

if __name__=="__main__":unittest.main()
