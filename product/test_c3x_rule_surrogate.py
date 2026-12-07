import unittest
import numpy as np
from c3x_rule_surrogate import fit_level,fit_pair,predict,NUISANCE
class SurrogateTests(unittest.TestCase):
    def test_linear_and_antisymmetric(self):
        rng=np.random.default_rng(42);x=rng.normal(size=(100,6));y=x@np.array([1,2,3,4,5,6])
        for c in (fit_level(x,y+100),fit_pair(x,y)):
            self.assertLess(np.max(np.abs(np.array(c)-np.arange(1,7))),.15)
            self.assertAlmostEqual(predict(c,x[0]),-predict(c,-x[0]))
        c=fit_pair(x,y,NUISANCE)
        self.assertEqual(c[2:4],[0.,0.])
    def test_no_support(self):
        with self.assertRaises(ValueError):fit_pair([[0]*6],[0])
if __name__=="__main__":unittest.main()
