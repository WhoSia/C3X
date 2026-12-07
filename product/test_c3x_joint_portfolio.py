import unittest
from c3x_joint_portfolio import affordability,portfolios,aggregate,relation

def s(x,b="none"):return {"cp":x,"mate":None,"bound":b}
class JointPortfolioTests(unittest.TestCase):
    def test_same_action_required(self):
        masks={"a":1,"b":2,"c":3}
        p=portfolios(masks,[{"a":s(100),"b":s(100),"c":s(70)},{"a":s(100),"b":s(100),"c":s(100)}])
        self.assertEqual(p["1"]["certain"],["a"])
        self.assertEqual(p["2"]["certain"],["b"])
        self.assertEqual(p["3"]["possible"],[])
        self.assertEqual(p["3"]["legal"],["c"])
    def test_bound_and_single_action(self):
        self.assertEqual(affordability({"a":s(100),"b":s(40,"upper")},20),({"a"},{"a"}))
        self.assertEqual(affordability({"a":s(100),"b":None},20),(set(),{"a","b"}))
        self.assertEqual(affordability({"a":None},20),({"a"},{"a"}))
    def test_unknown_policy_mass_and_terminal(self):
        observed=portfolios({"a":3},[{"a":s(10)},{"a":s(12)}])
        unknown=portfolios({"b":1})
        x=aggregate({"r":.4,"s":.5,"t":.1},{"r":observed,"s":unknown,"t":None})
        self.assertAlmostEqual(x["1"]["lower"],.4);self.assertAlmostEqual(x["1"]["upper"],.9)
        self.assertAlmostEqual(x["3"]["lower"],.4);self.assertAlmostEqual(x["3"]["upper"],.4)
        self.assertEqual(relation(x["3"],{"lower":0,"upper":.2}),"A_HIGHER")
        with self.assertRaises(ValueError):aggregate({"r":1},{"r":observed,"t":None})
if __name__=="__main__":unittest.main()
