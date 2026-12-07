import unittest
from c3x_action_acquisition import acquire_actions

def score(u,x,b="none"):return {"uci":u,"cp":x,"mate":None,"bound":b}
class ActionAcquisitionTests(unittest.TestCase):
    def test_unknown_competitor_preserved(self):
        m={"r":{"a":3,"b":0}}
        x=acquire_actions({"r":1},m,"adaptive",1,lambda r,u:[score(u,100),score(u,100)])
        self.assertEqual(x["trace"][0]["action"],"a")
        self.assertEqual(x["portfolio"]["3"]["lower"],0)
        self.assertEqual(x["portfolio"]["3"]["upper"],1)
        y=acquire_actions({"r":1},m,"adaptive",2,lambda r,u:[score(u,100 if u=="a" else 0)]*2)
        self.assertEqual(y["portfolio"]["3"]["lower"],1)
    def test_adaptation_after_elimination(self):
        m={"a":{"x":3,"y":0},"b":{"x":3,"y":0}}
        def query(r,u):return [score(u,0 if u=="x" else 100)]*2
        x=acquire_actions({"a":.6,"b":.4},m,"adaptive",3,query,checkpoints=(1,2,3))
        self.assertEqual([(t["reply"],t["action"]) for t in x["trace"]],[("a","x"),("a","y"),("b","x")])
        self.assertEqual(x["checkpoints"]["2"]["portfolio"]["3"]["upper"],.4)
    def test_equal_cost_and_terminal(self):
        m={"r":{"a":0,"b":3},"t":None}
        for method in ("mass_lex","static_goal","adaptive"):
            x=acquire_actions({"r":.8,"t":.2},m,method,2,lambda r,u:[score(u,0)]*2)
            self.assertEqual(x["spent"],2)
            self.assertAlmostEqual(x["portfolio"]["3"]["lower"],.8)
            self.assertAlmostEqual(x["portfolio"]["3"]["terminal_mass"],.2)
if __name__=="__main__":unittest.main()
