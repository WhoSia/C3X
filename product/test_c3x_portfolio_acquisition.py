import unittest
from c3x_portfolio_acquisition import acquire,rank_blocks

def s(x):return {"cp":x,"mate":None,"bound":"none"}
class AcquisitionTests(unittest.TestCase):
    def test_goal_aware_avoids_empty_joint(self):
        p={"a":.7,"b":.3};m={"a":{"x":1},"b":{"y":3}}
        self.assertEqual(rank_blocks(p,m,m,"joint_cost",1)[0][0],"b")
        self.assertEqual(rank_blocks(p,m,m,"mass",1)[0][0],"a")
        r=acquire(p,m,"joint_cost",1,lambda u:[{"y":s(0)},{"y":s(0)}])
        self.assertEqual(r["spent_action_pairs"],1)
        self.assertEqual(r["final_joint_width"],0)
    def test_budget_and_unknown(self):
        p={"a":.6,"b":.4};m={"a":{"x":3,"y":0},"b":{"z":3}}
        r=acquire(p,m,"mass",1,lambda u:[{"z":s(0)},{"z":s(0)}])
        self.assertEqual(r["trace"][0]["reply"],"b")
        self.assertAlmostEqual(r["portfolio"]["3"]["lower"],.4)
        self.assertAlmostEqual(r["portfolio"]["3"]["upper"],1)
    def test_no_query_when_no_joint(self):
        r=acquire({"a":1},{"a":{"x":1}},"joint_cost",10,lambda _:self.fail("unneeded"))
        self.assertEqual(r["spent_action_pairs"],0)
if __name__=="__main__":unittest.main()
