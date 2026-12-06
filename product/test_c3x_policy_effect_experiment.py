import unittest
from c3x_policy_effect_cohort import select_fresh
from native_c3x_policy_effect_experiment import compare

def row(i,event,fen=None):
    return {"game_hash":str(i),"fen4":str(i) if fen is None else fen,"event":event,"ordinal":i}

def path(hit,complete=True):
    return {"complete":complete,"effects":[{"metric":"own.center_attacks","direction":1,"final_two_observed":True}] if hit else []}

class PolicyEffectExperimentTests(unittest.TestCase):
    def test_disjoint_split(self):
        prior=[row(0,"Old")]
        records=[row(0,"new"),row(1," OLD "),row(2,"new",fen="0"),row(3,"new"),row(4,"new"),row(5,"new"),row(6,"other")]
        out=select_fresh(records,prior,3)
        self.assertEqual(out,select_fresh(list(reversed(records)),prior,3))
        self.assertNotIn("0",{r["game_hash"] for r in out})
        self.assertNotIn("0",{r["fen4"] for r in out})
        self.assertEqual(sum(r["event"]=="new" for r in out),2)
        self.assertEqual(sum(r["event"]=="other" for r in out),1)
    def test_distinct_reply_support(self):
        a={"policies":{"full":{"a":.8,"x":.2}},"observations":{"a":path(True)}}
        b={"policies":{"full":{"b":.9,"y":.1}},"observations":{"b":path(False)}}
        r=compare(a,b)["full"]
        self.assertEqual(r["events"][0]["difference"]["direction"],"A_HIGHER")
        self.assertAlmostEqual(r["events"][0]["difference"]["lower"],.7)
    def test_unobserved_mass_forces_abstention(self):
        a={"policies":{"full":{"a":.2,"x":.8}},"observations":{"a":path(True)}}
        b={"policies":{"full":{"b":.2,"y":.8}},"observations":{"b":path(False)}}
        r=compare(a,b)["full"]
        self.assertEqual(r["events"][0]["difference"]["direction"],"UNRESOLVED")

if __name__=="__main__":unittest.main()
