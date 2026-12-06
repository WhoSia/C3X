import unittest
from c3x_policy_effect_bounds import effect_bounds,difference,coverage,uniform,rank_policy,validate_policy,event_set

E=("own.center_attacks",1)
def path(hit=False,complete=True):
    return {"complete":complete,"effects":[{"metric":E[0],"direction":E[1],"final_two_observed":True}] if hit else []}

class PolicyBoundsTests(unittest.TestCase):
    def test_missing_mass_not_renormalized(self):
        p={"a":.4,"b":.2,"c":.1,"d":.3}
        x=effect_bounds(p,{"a":path(True),"b":path(),"c":path(True,False)},E)
        self.assertAlmostEqual(x["lower"],.4)
        self.assertAlmostEqual(x["upper"],.8)
        self.assertAlmostEqual(x["conditional_observed_rate"],2/3)
        self.assertAlmostEqual(x["short_mass"],.1)
        self.assertAlmostEqual(x["unsearched_mass"],.3)
    def test_contrast_sign_requires_disjoint_intervals(self):
        self.assertEqual(difference({"lower":.6,"upper":.9},{"lower":.1,"upper":.5})["direction"],"A_HIGHER")
        self.assertEqual(difference({"lower":.3,"upper":.7},{"lower":.4,"upper":.5})["direction"],"UNRESOLVED")
        self.assertEqual(difference({"lower":.1,"upper":.2},{"lower":.3,"upper":.4})["direction"],"B_HIGHER")
    def test_exact_and_conditional_rank_scope(self):
        p=uniform(["a","b"])
        self.assertEqual(effect_bounds(p,{"a":path(True),"b":path()},E)["upper"],.5)
        self.assertAlmostEqual(rank_policy(["a","b"])["a"],2/3)
        self.assertEqual(event_set({"a":path(True,False)}),set())
        self.assertAlmostEqual(coverage(p,{"a":path(True,False)})["short_mass"],.5)
    def test_near_unit_roundoff_does_not_escape_domain(self):
        p={"a":.5000002,"b":.5000002}
        result=effect_bounds(p,{"a":path(True),"b":path(True)},E)
        self.assertEqual(result["lower"],1)
        self.assertEqual(result["upper"],1)
    def test_bad_policy(self):
        for p in ({},{"a":float("nan")},{"a":.5},{"a":True},{"a":-1}):
            with self.assertRaises(ValueError):validate_policy(p)
        with self.assertRaises(ValueError):uniform(["a","a"])

if __name__=="__main__":unittest.main()
