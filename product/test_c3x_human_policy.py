import unittest
from c3x_human_policy import candidate_portfolio,continuation,metrics,mixture,posterior,prior

class HumanPolicyTests(unittest.TestCase):
    def test_residual_budget(self):
        p={"a":.4,"b":.3,"c":.2,"d":.1};r=candidate_portfolio(p,["a","b"])
        self.assertEqual(r["additional"],["c","d"]);self.assertAlmostEqual(r["old_mass"],.7);self.assertAlmostEqual(r["new_mass"],1)
        self.assertEqual(r["old_extra_count"],0)
        self.assertEqual(candidate_portfolio(p,list(p))["additional"],[])
    def test_posterior_and_mixture(self):
        ps={1200:{"a":.9,"b":.1},1800:{"a":.5,"b":.5},2400:{"a":.1,"b":.9}}
        w=posterior(prior(1800),[(ps,"b")]*4)
        self.assertGreater(w[2400],w[1200])
        self.assertAlmostEqual(sum(w.values()),1)
        q=mixture(ps,w);self.assertGreater(q["b"],.5)
        self.assertAlmostEqual(posterior(prior(1800),[])[1800],prior(1800)[1800])
    def test_invalid_and_metrics(self):
        for p in ({"a":.2},{"a":float("nan")},{"a":-1,"b":2}):
            with self.assertRaises(ValueError):candidate_portfolio(p,[])
        with self.assertRaises(ValueError):mixture({1:{"a":1},2:{"b":1}},{1:.5,2:.5})
        p={"a":.4,"b":.6};self.assertAlmostEqual(metrics(p,"b")["brier"],.32)
        self.assertEqual(continuation(p,"a")["engine_rank"],2)
        self.assertEqual(continuation(p,"a")["human_top_move"],"b")
if __name__=="__main__":unittest.main()
