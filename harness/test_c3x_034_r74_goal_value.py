import unittest
from c3x_034_r74_goal_value import costs,agreement
def r(u,goals,cp,kind="CP"):
    return {"uci":u,"goals":goals,"sf":{"kind":kind,"cp":cp}}
class Cost(unittest.TestCase):
    def test_cost_and_witness(self):
        x=costs([r("a",[],100),r("b",["central"],80),r("c",["central"],50)],"sf")
        self.assertEqual(x["central"]["cost"],20)
        self.assertEqual(x["central"]["goal_best_actions"],["b"])
        self.assertEqual(x["material"]["status"],"IMPOSSIBLE")
    def test_terminal_and_bound_not_zero(self):
        x=costs([r("a",None,None,"TERMINAL"),r("b",["central"],80)],"sf")
        self.assertEqual(x["central"]["status"],"UNDEFINED_VALUE")
        self.assertEqual(x["material"]["status"],"UNDEFINED_TERMINAL")
        self.assertIsNone(agreement(x["central"],x["central"]))
    def test_threshold_boundary(self):
        self.assertEqual(agreement({"status":"FINITE","cost":20},{"status":"FINITE","cost":21})["20"],False)
if __name__=="__main__":unittest.main()
