import copy
import unittest
import numpy as np
from kernel_controls import kernel, matched, predict


class KernelControlsTests(unittest.TestCase):
    def test_known_match(self):
        g=np.array([[2.,1.],[1.,2.]]);c=np.array([[3.,4.]])
        (gg,cc),p=matched((g,c),(.3*g+.2*np.eye(2),.3*c))
        np.testing.assert_allclose(gg,.3*g+.2*np.eye(2));np.testing.assert_allclose(cc,.3*c)
        self.assertAlmostEqual(p['gamma'],.3);self.assertAlmostEqual(p['h'],.2)

    def test_odd_and_train_isolation(self):
        rng=np.random.default_rng(19)
        def rows(n,f):
            return [dict(family=f,target=float(rng.normal()),**{k:rng.normal(size=8) for k in ('move','churn','opp','mover')}) for _ in range(n)]
        t,q=rows(30,'train'),rows(8,'test');r,a=predict(t,q);v=copy.deepcopy(q)
        for x in v:
            x['target']+=999
            for k in ('move','churn','opp','mover'):x[k]=-x[k]
        s,b=predict(t,v);self.assertEqual(a,b)
        for k in r:np.testing.assert_allclose(r[k],-np.array(s[k]),atol=1e-10)
        with self.assertRaisesRegex(ValueError,'FAMILY'):predict(t,t)

if __name__=='__main__':unittest.main()
