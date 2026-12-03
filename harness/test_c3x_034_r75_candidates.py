import unittest
from c3x_034_r75_candidates import decide
def r(u,cp=0,q=True):return {"uci":u,"cp":cp,"quiet":q,"bound":"none"}
class StablePair(unittest.TestCase):
    def test_swap_admitted(self):
        a=[r("a",50),r("b")]
        d=decide(a,a[::-1]);self.assertTrue(d["stable"]);self.assertFalse(d["ordered_same"])
    def test_drift_or_gap_rejected(self):
        a=[r("a"),r("b")]
        self.assertIn("PAIR_DRIFT",decide(a,[r("a"),r("c")])["reasons"])
        self.assertIn("D14_REJECT",decide(a,[r("a",51),r("b")])["reasons"])
if __name__=="__main__":unittest.main()
