import unittest
from c3x_034_r70_counterexample_selection import selectors, summarize_goal, aggregate


class CounterexampleSelectionTest(unittest.TestCase):
    def test_ranking_and_terminal(self):
        keys=["a","b","c","d"]
        caps={k:{"eligible":n,"hits":{"central":h}} for k,n,h in [("a",4,4),("b",0,0),("c",3,0),("d",4,1)]}
        selected=selectors(keys,["a","b"],caps,"central")
        self.assertEqual(selected,{"engine":["a","b"],"lexical":["a","b"],"geometry":["c","d"],"hybrid":["a","c"]})
        rows={k:{"goals":goals,"nodes":i+1} for i,(k,goals) in enumerate([("a",["central"]),("b",None),("c",[]),("d",["central"])])}
        rec=summarize_goal(keys,rows,selected,"central")
        self.assertEqual(rec["failing"],["c"])
        self.assertEqual(rec["uniform_detection"],"1/2")
        self.assertFalse(rec["methods"]["engine"]["detected"])
        self.assertFalse(rec["methods"]["engine"]["false_unanimity"])
        self.assertTrue(rec["methods"]["hybrid"]["detected"])
        self.assertEqual(aggregate([{"goals":{"central":rec}}])["all"]["methods"]["geometry"]["detected"],1)
    def test_unanimity_and_one_reply(self):
        keys=["a","b","c"]
        selected={m:["a","b"] for m in ("engine","lexical","geometry","hybrid")}
        rows={k:{"goals":["material"] if k!="c" else [],"nodes":1} for k in keys}
        rec=summarize_goal(keys,rows,selected,"material")
        self.assertTrue(rec["methods"]["engine"]["false_unanimity"])
        self.assertEqual(rec["uniform_detection"],"2/3")
        one=selectors(["a"],["a"],{"a":{"eligible":0,"hits":{"material":0}}},"material")
        self.assertTrue(all(v==["a"] for v in one.values()))
    def test_exact_fraction_and_tie(self):
        caps={"a":{"eligible":4,"hits":{"mobility":1}},"b":{"eligible":8,"hits":{"mobility":2}},"c":{"eligible":9,"hits":{"mobility":2}}}
        self.assertEqual(selectors(list(caps),["b","a"],caps,"mobility")["geometry"],["c","a"])
    def test_none_refutable(self):
        keys=["a"]
        r=summarize_goal(keys,{"a":{"goals":None,"nodes":0}},{m:keys for m in ("engine","lexical","geometry","hybrid")},"central")
        self.assertEqual(r["uniform_detection"],"0")
        self.assertFalse(r["methods"]["engine"]["missed_refutation"])


if __name__=="__main__":
    unittest.main()
