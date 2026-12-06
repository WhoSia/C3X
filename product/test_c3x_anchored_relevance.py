import unittest
from c3x_anchored_relevance import anchored_relevance,joint_relevance

def score(cp,bound="none"):
    return {"cp":cp,"mate":None,"bound":bound}

class AnchoredRelevanceTests(unittest.TestCase):
    def test_anchor_changes_relative_relevance(self):
        r=anchored_relevance({"a":score(100),"b":score(120)},{"c":score(50)})
        self.assertEqual([t["before"]["status"] for t in r["transitions"]],["WITHIN_MARGIN","WITHIN_MARGIN"])
        self.assertEqual([t["after"]["status"] for t in r["transitions"]],["OUTSIDE_MARGIN","OUTSIDE_MARGIN"])
    def test_bounds_remain_unresolved(self):
        r=anchored_relevance({"a":score(100)},{"c":score(100,"upper")})
        self.assertIsNone(r["transitions"][0]["after"]["upper_cp"])
        self.assertEqual(r["transitions"][0]["after"]["status"],"UNRESOLVED")
    def test_joint_and_overlap(self):
        a=anchored_relevance({"a":score(100),"b":score(110)},{"c":score(90)})
        b=anchored_relevance({"a":score(100),"b":score(120)},{"d":score(60)})
        self.assertEqual([r["joint_status"] for r in joint_relevance(a,b)],["AT_LEAST_ONE_OUTSIDE"]*2)
        with self.assertRaises(ValueError):anchored_relevance({"a":score(1)},{"a":score(2)})

if __name__=="__main__":unittest.main()
