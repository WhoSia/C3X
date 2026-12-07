import unittest
from c3x_portfolio_acquisition import acquire,FAIR_METHODS
def s(u,x):return {"uci":u,"cp":x,"mate":None,"bound":"none"}
class FairBlockTests(unittest.TestCase):
    def test_zero_goal_filter(self):
        for m in FAIR_METHODS:
            calls=[]
            def query(r):
                calls.append(r)
                return [{"x":s("x",10)}]*2
            a=acquire({"a":.9,"b":.1},{"a":{"x":1},"b":{"x":3}},m,2,query)
            self.assertEqual(calls,["b"])
            self.assertEqual(a["spent_action_pairs"],1)
            self.assertEqual(a["final_joint_width"],0)
    def test_zero_width_stops_all(self):
        for m in FAIR_METHODS:
            a=acquire({"r":1},{"r":{"a":1}},m,10,lambda _:self.fail("zero width"))
            self.assertEqual(a["spent_action_pairs"],0)
if __name__=="__main__":unittest.main()
