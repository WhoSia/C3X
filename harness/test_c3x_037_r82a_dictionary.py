import copy
import unittest
import numpy as np
from c3x_037_r82a_dictionary import extract, split_families, omp, assess, fit_group, DIMS

def activation(bucket):
    return {"meta":[bucket,0,0],**{k:[0]*v for k,v in DIMS.items()}}

def record(case,family,buckets=(4,4)):
    a,b=map(activation,buckets)
    a["transform"][0]=3
    return {"case":case,"family":family,"pair":["a","b"],"children":[{"uci":"a","activation":a},{"uci":"b","activation":b}]}

class DictionaryTests(unittest.TestCase):
    def test_bucket_and_missing(self):
        rows=[record("1","f"),record("2","g",(4,5)),record("3","h")]
        rows[-1]["children"][1]["activation"]=None
        groups,missing,cross=extract(rows)
        self.assertEqual((missing,cross),(1,1))
        self.assertEqual(len(groups["transform"]),2)
        self.assertEqual(len(groups["fc0:bucket4"]),1)
        self.assertNotIn("fc0:bucket5",groups)
        bad=copy.deepcopy(rows[0]);bad["children"][0]["activation"]["fc0"].pop()
        with self.assertRaises(ValueError):extract([bad])
        with self.assertRaises(ValueError):extract([rows[0],rows[0]])
    def test_pair_swap_and_family_partition(self):
        r=record("1","f")
        s=copy.deepcopy(r);s["pair"].reverse();s["children"].reverse()
        a=extract([r])[0]["transform"][0][2]
        b=extract([s])[0]["transform"][0][2]
        np.testing.assert_array_equal(a,-b)
        rs=[record(str(i),str(i//2)) for i in range(20)]
        tr,te=split_families(rs)
        self.assertFalse(tr&te)
        self.assertEqual(tr|te,{r["family"] for r in rs})
        self.assertEqual((tr,te),split_families(list(reversed(rs))))
    def test_matched_budget(self):
        x=np.array([[1.,2.,3.],[0.,1.,0.]])
        a=np.eye(3)
        c=omp(x,a,2)
        self.assertTrue(np.all(np.count_nonzero(c,axis=1)<=2))
        self.assertAlmostEqual(assess(x,["a","b"],a,2)["relative_squared_error"],1/15)
        np.testing.assert_allclose(omp(-x,a,2),-c)
    def test_fitting_and_support_hold(self):
        rng=np.random.default_rng(14)
        rows=[(str(i),"f"+str(i//4),rng.normal(size=12)) for i in range(24)]
        out=fit_group(rows,{"f0","f1","f2","f3"},{"f4","f5"})
        self.assertEqual(out["status"],"EXPOSED_DIAGNOSTIC")
        self.assertEqual(out["coefficient_budget"],2)
        self.assertEqual(set(out["methods"]),{"PCA","LEARNED","RANDOM_ORTHOGONAL"})
        for r in out["methods"].values():
            if "relative_squared_error" in r:self.assertLessEqual(r["mean_nonzero"],2)
        self.assertEqual(fit_group(rows,{"f0"},{"f1","f2","f3","f4","f5"})["status"],"HOLD_SUPPORT")

if __name__=="__main__":unittest.main()
