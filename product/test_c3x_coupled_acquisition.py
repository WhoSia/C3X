import unittest
from c3x_coupled_acquisition import goal_weights,acquire_comparison
from c3x_joint_portfolio import portfolios,aggregate

def s(u,x):return {"uci":u,"cp":x,"mate":None,"bound":"none"}
class CoupledTests(unittest.TestCase):
    def test_resolved_goal_zero_weight(self):
        a=aggregate({"r":1},{"r":portfolios({"u":3},[{"u":s("u",0)}]*2)})
        b=aggregate({"r":1},{"r":portfolios({"u":0})})
        self.assertEqual(goal_weights(a,b)["3"],0)
    def test_shared_budget_and_strict_evidence(self):
        ps=[{"r":1},{"s":1}];ms=[{"r":{"a":3,"b":0}},{"s":{"x":0,"y":0}}]
        def query(i,r,u):return [s(u,100 if u=="a" else 0)]*2
        x=acquire_comparison(ps,ms,2,query,(1,2))
        self.assertEqual(x["spent"],[2,0])
        self.assertEqual(x["final"]["resolved"],1)
        self.assertEqual(x["checkpoints"]["1"]["resolved"],0)
if __name__=="__main__":unittest.main()
