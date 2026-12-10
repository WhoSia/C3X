import copy
import unittest
import numpy as np
from locality_control import kernels,predict


class LocalityTests(unittest.TestCase):
    def test_odd_kernel(self):
        rng=np.random.default_rng(4);x=rng.normal(size=(20,8));q=rng.normal(size=(5,8))
        for mode in (False,True):
            g,c=kernels(x,q,mode);gg,cc=kernels(x,-q,mode)
            np.testing.assert_allclose(g,gg);np.testing.assert_allclose(c,-cc,atol=1e-12)
            self.assertGreater(np.linalg.eigvalsh(g).min(),-1e-10)
        g,c=kernels(np.zeros((4,2)),np.ones((3,2)),True)
        self.assertFalse(g.any());self.assertFalse(c.any())

    def test_prediction_antisymmetry_and_target_isolation(self):
        rng=np.random.default_rng(8)
        def rows(n,f):
            return [dict(family=f,target=float(rng.normal()),**{k:rng.normal(size=5).tolist() for k in ('move','churn','context','opponent','mover','ac1')}) for _ in range(n)]
        t=rows(30,'train');q=rows(12,'test');r=predict(t,q);v=copy.deepcopy(q)
        for a in v:
            a['target']+=1000
            for k in ('move','churn','opponent','mover','ac1'):a[k]=[-x for x in a[k]]
        s=predict(t,v)
        for k in r:np.testing.assert_allclose(r[k],-np.array(s[k]),atol=1e-10)
        with self.assertRaisesRegex(ValueError,'FAMILY'):predict(t,t)

if __name__=='__main__':unittest.main()
