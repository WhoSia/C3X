import unittest
from c3x_policy_claims import verify_claim

EVENT={"metric":"own.center_attacks","direction":1,"final_two_observed":True}
def path(hit):
    return {"complete":True,"effects":[EVENT] if hit else []}
def branch(uci,p,obs):
    return {"uci":uci,"policies":{"human":p},"observations":obs}
def claim(**kw):
    return {"policy":"human","metric":"own.center_attacks","effect_direction":1,
            "relation":"A_HIGHER","min_gap":.3,**kw}

class PolicyClaimTests(unittest.TestCase):
    def setUp(self):
        self.a=branch("e2e4",{"a":.8,"x":.2},{"a":path(True)})
        self.b=branch("d2d4",{"b":.9,"y":.1},{"b":path(False)})
    def test_support_and_fingerprint(self):
        r=verify_claim(self.a,self.b,claim())
        self.assertEqual(r["status"],"SUPPORTED")
        self.assertTrue(r["evidence_id"].startswith("sha256:"))
        self.assertEqual(r,verify_claim(self.a,self.b,claim()))
        self.assertNotEqual(r["evidence_id"],verify_claim(self.a,self.b,claim(min_gap=.2))["evidence_id"])
    def test_contradiction_and_abstention(self):
        self.assertEqual(verify_claim(self.a,self.b,claim(relation="B_HIGHER"))["status"],"CONTRADICTED_BY_INTERVAL")
        self.assertEqual(verify_claim(self.a,self.b,claim(min_gap=.9))["status"],"UNRESOLVED")
        self.assertEqual(verify_claim(self.a,self.b,claim(metric="fiction"))["status"],"NO_OBSERVED_EVENT")
        self.assertEqual(verify_claim(self.a,self.b,claim(policy="other"))["status"],"UNAVAILABLE_POLICY")
    def test_reject_invalid_claim(self):
        for kw in ({"min_gap":float("nan")},{"effect_direction":True},{"relation":"GOOD_MOVE"},{"min_gap":2}):
            with self.assertRaises(ValueError):verify_claim(self.a,self.b,claim(**kw))
    def test_short_observation_not_absence(self):
        b=branch("d2d4",{"b":.9,"y":.1},{"b":{"complete":False,"effects":[]}})
        self.assertEqual(verify_claim(self.a,b,claim())["status"],"UNRESOLVED")

if __name__=="__main__":unittest.main()
