import unittest
from c3x_r75_frontier import frontier,compare_roots,compare_directions
def r(u,g,a,b,kind="CP"):return {"uci":u,"goals":g,"sf":{"kind":kind,"cp":a},"eth":{"kind":kind,"cp":b}}
class FrontierTest(unittest.TestCase):
    def test_joint_not_intersection_of_best_individual(self):
        rows=[r("a",["central"],100,70),r("b",["mobility"],100,70),r("c",["central","mobility"],90,80),r("d",[],90,80)]
        a=frontier(rows,"sf");b=frontier(rows,"eth")
        self.assertEqual((a["central"]["rank"],a["mobility"]["rank"],a["joint"]["rank"]),(1,1,3))
        self.assertEqual(b["joint"]["rank"],1)
        self.assertEqual(a["material_control"]["status"],"IMPOSSIBLE")
    def test_ties_and_terminal_undefined(self):
        x=frontier([r("a",["central"],100,100),r("b",None,None,None,"TERMINAL")],"sf")
        self.assertEqual(x["central"]["status"],"UNDEFINED")
        self.assertEqual(x["joint"]["status"],"UNDEFINED")
        self.assertEqual(compare_directions(0,0),"BOTH_TIE")
        self.assertEqual(compare_directions(0,1),"ONE_TIE")
        self.assertEqual(compare_directions(-1,1),"OPPOSITE")
    def test_missing_prefix_is_not_zero(self):
        f=frontier([r("a",[],100,100)],"sf")
        result=compare_roots([{"prefixes":[]},{"prefixes":[]}],{"sf":0,"eth":0})
        self.assertEqual(result["joint"]["3"]["agreement"],"UNDEFINED")
if __name__=="__main__":unittest.main()
