import unittest
from c3x_qualified_effects import qualified_effects

def pair(reply,d=1,short=False):
    effects=[] if short else [{"metric":"own.center_attacks","direction":d,"same_material_balance":True}]
    return {"reply":reply,"contrast":{"status":"SHORT" if short else "COMPLETE","effects":effects}}

def status(reply,value):
    return {"reply":reply,"joint_status":value}

class QualifiedEffectsTests(unittest.TestCase):
    def test_strata_keep_opposite_unavailable_and_short(self):
        ps=[pair("a"),pair("b"),pair("c",-1),pair("d",short=True),pair("e")]
        joint=[status("a","BOTH_WITHIN"),status("b","BOTH_WITHIN"),
               status("c","AT_LEAST_ONE_OUTSIDE"),status("d","UNRESOLVED")]
        r=qualified_effects(ps,joint)
        self.assertEqual(r["relevant_complete_pairs"],2)
        self.assertEqual(r["repeated_relevant_effects"][0]["support"],["a","b"])
        self.assertEqual(r["strata"]["AT_LEAST_ONE_OUTSIDE"]["complete"],1)
        self.assertEqual(r["strata"]["UNRESOLVED"]["complete"],0)
        self.assertEqual(r["strata"]["UNAVAILABLE"]["complete"],1)
    def test_missing_is_not_relevant(self):
        r=qualified_effects([pair("a"),pair("b")],[])
        self.assertEqual(r["repeated_relevant_effects"],[])
        self.assertEqual(r["strata"]["UNAVAILABLE"]["sampled"],2)
    def test_reject_extra_duplicate_and_invalid_status(self):
        for joint in ([status("z","BOTH_WITHIN")],[status("a","BOTH_WITHIN")]*2,[status("a","UNAVAILABLE")]):
            with self.assertRaises(ValueError):qualified_effects([pair("a")],joint)

if __name__=="__main__":unittest.main()
