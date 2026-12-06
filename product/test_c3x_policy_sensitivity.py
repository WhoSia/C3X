import unittest
from c3x_policy_sensitivity import sensitivity,compare_family

def i(lo,hi):return {"lower":lo,"upper":hi}
def report(lo,hi):
    return {"events":[{"metric":"own.center_attacks","direction":1,"difference":i(lo,hi)}]}

class PolicySensitivityTests(unittest.TestCase):
    def test_robust_and_conflict(self):
        r=sensitivity({"a":i(.1,.5),"b":i(.2,.9)})
        self.assertEqual(r["status"],"ROBUST_A")
        self.assertEqual(r["envelope"],i(.1,.9))
        self.assertEqual(sensitivity({"a":i(-.9,-.1),"b":i(-.5,-.2)})["status"],"ROBUST_B")
        self.assertEqual(sensitivity({"a":i(.1,.5),"b":i(-.9,-.2)})["status"],"POLICY_CONFLICT")
    def test_partial_and_missing(self):
        self.assertEqual(sensitivity({"a":i(.1,.5),"b":i(-.1,.2)})["status"],"PARTIAL_DIRECTION")
        self.assertEqual(sensitivity({"a":i(-.2,.4),"b":i(0,0)})["status"],"UNRESOLVED")
        self.assertEqual(compare_family({"a":report(.1,.5),"b":report(-.5,-.1)},["a","b"])[0]["status"],"POLICY_CONFLICT")
        with self.assertRaises(ValueError):compare_family({"a":report(.1,.5)},["a","b"])
    def test_invalid_bounds(self):
        for x in [i(2,3),i(.5,.1),i(float("nan"),.5)]:
            with self.assertRaises(ValueError):sensitivity({"a":x})

if __name__=="__main__":unittest.main()
