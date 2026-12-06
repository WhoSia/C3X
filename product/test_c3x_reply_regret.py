import unittest
from c3x_reply_regret import regret_profile,cp_interval

def s(cp,bound="none",mate=None):
    return {"cp":cp,"bound":bound,"mate":mate}

class ReplyRegretTests(unittest.TestCase):
    def test_exact_and_self(self):
        r=regret_profile({"a":s(20),"b":s(60),"c":s(40)})
        self.assertEqual([(x["lower_cp"],x["upper_cp"],x["status"]) for x in r["rows"]],
                         [(0,0,"WITHIN_MARGIN"),(40,40,"OUTSIDE_MARGIN"),(20,20,"WITHIN_MARGIN")])
        self.assertEqual(regret_profile({"a":s(20,"lower")})["rows"][0]["upper_cp"],0)
    def test_bounds_not_exact(self):
        r=regret_profile({"a":s(20,"upper"),"b":s(60,"lower")})
        self.assertEqual(r["rows"][0]["status"],"WITHIN_MARGIN")
        self.assertEqual(r["rows"][1]["lower_cp"],40)
        self.assertIsNone(r["rows"][1]["upper_cp"])
        self.assertEqual(r["rows"][1]["status"],"OUTSIDE_MARGIN")
    def test_ambiguous_mate_and_empty(self):
        self.assertEqual(regret_profile({"a":s(None,mate=2),"b":s(20)})["status"],"NON_CP_OR_AMBIGUOUS")
        self.assertEqual(regret_profile({"a":s(20,"both")})["rows"],[])
        with self.assertRaises(ValueError):regret_profile({})
        with self.assertRaises(ValueError):cp_interval(s(1.5))

if __name__=="__main__":unittest.main()
