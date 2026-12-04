import unittest
import numpy as np
from c3x_037_r82b_model import fit_group,prediction_fit,prediction_metrics,fit_atoms
from c3x_037_r82a_dictionary import omp

class ModelTests(unittest.TestCase):
    def test_persistence_and_replay(self):
        rng=np.random.default_rng(12)
        rows=[(str(i),"g"+str(i//4),rng.normal(size=12)) for i in range(48)]
        splits={str(i):"train" if i<36 else "test" for i in range(48)}
        labels={str(i):(rng.normal(size=8),float(i%7-3)) for i in range(48)}
        r,m=fit_group(rows,splits,labels)
        self.assertEqual(r["status"],"FITTED")
        self.assertEqual(set(m["train_cases"])&set(m["test_cases"]),set())
        self.assertEqual(len(m["test_cases"]),12)
        self.assertEqual(len(m["prediction"]["test_actual_cp"]),12)
        for name,method in m["methods"].items():
            d=np.array(method["atoms"]);x=np.stack([z[2] for z in rows[36:]])
            np.testing.assert_allclose(omp(x,d,m["budget"]),method["test_coefficients"])
            self.assertLessEqual(r["methods"][name]["mean_nonzero"],m["budget"])
        self.assertEqual(r["behavior"]["RULE_CLASSICAL_SCREEN"]["n"],12)
    def test_test_set_changes_do_not_change_atoms(self):
        rng=np.random.default_rng(3)
        rows=[(str(i),"g"+str(i//4),rng.normal(size=8)) for i in range(48)]
        split={str(i):"train" if i<36 else "test" for i in range(48)}
        _,a=fit_group(rows,split,{})
        altered=[(k,g,v if split[k]=="train" else v+500) for k,g,v in rows]
        _,b=fit_group(altered,split,{})
        for name,d in a["methods"].items():np.testing.assert_array_equal(d["atoms"],b["methods"][name]["atoms"])
    def test_sign_equivariance_and_rank_hold(self):
        self.assertIsNone(fit_atoms(np.ones((10,3))))
        x=np.array([[2.,0.],[1.,3.],[-1.,2.]])
        y=np.array([7.,8.,-2.])
        s,c=prediction_fit(x,y)
        np.testing.assert_allclose(-x/s@c,-(x/s@c))
        self.assertEqual(prediction_metrics(y,y)["mae_cp"],0)
if __name__=="__main__":unittest.main()
