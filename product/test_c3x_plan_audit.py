import unittest
from c3x_plan_audit import audit, uniform_detection_probability

def fixture(reply, cp, length, hit=False, bound="none"):
    return {"fen":"fixture", "candidate":"b7b5", "nodes_requested":40000,
            "scope":{"score_pov":"root_side_to_move"}, "reply":reply, "reply_san":reply,
            "forced_reply_score":{"cp":cp,"mate":None,"bound":bound},
            "line":{"uci":["fixture"]*length,"targets":[{"actor":"own","ply":3,"uci":"b5b4",
                 "targets":[{"square":"c3","piece":"knight"}]}] if hit else []}}

class PlanAuditTests(unittest.TestCase):
    def test_censoring_and_competitive_filter(self):
        p = [fixture("a",100,8,True),fixture("b",120,8),fixture("c",90,3,False,"upper")]
        r = audit(p,["a","b","c"],action="b5b4",square="c3",piece="knight")
        self.assertEqual((r["observed"],r["not_observed_full"],r["not_observed_short"]),(1,1,1))
        self.assertEqual(r["minimum_unbounded_cp"],100)
        self.assertEqual([x["reply"] for x in r["competitive_full_nonwitness"]],["b"])
    def test_reject_missing_duplicate_or_mixed_budget(self):
        a,b=fixture("a",100,8),fixture("b",100,8)
        kwargs=dict(action="b5b4",square="c3",piece="knight")
        for ps in ([a],[a,a]):
            with self.assertRaises(ValueError): audit(ps,["a","b"],**kwargs)
        b["nodes_requested"]=120000
        with self.assertRaises(ValueError): audit([a,b],["a","b"],**kwargs)
    def test_action_independent_excludes_root(self):
        p=fixture("a",100,8,True)
        p["line"]["targets"][0]["uci"]="a7a5"
        self.assertEqual(audit([p],["a"],action=None,square="c3",piece="knight")["observed"],1)
        self.assertEqual(audit([p],["a"],action="b5b4",square="c3",piece="knight")["observed"],0)
        p["line"]["targets"][0]["ply"]=1
        self.assertEqual(audit([p],["a"],action=None,square="c3",piece="knight")["observed"],0)
    def test_uniform_probability(self):
        self.assertAlmostEqual(uniform_detection_probability(4,2,2),5/6)
        self.assertEqual(uniform_detection_probability(4,0,2),0)
        self.assertEqual(uniform_detection_probability(4,2,0),0)
        with self.assertRaises(ValueError): uniform_detection_probability(3,4,1)
if __name__=="__main__":
    unittest.main()
