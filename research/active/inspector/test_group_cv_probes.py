import copy
import unittest
import numpy as np
from group_cv_probes import blocks, components, folds, tune, fit_predict


class GroupCVTests(unittest.TestCase):
    def test_envelope_and_reversal(self):
        rng=np.random.default_rng(17);t=rng.normal(size=(10,6));q=rng.normal(size=(4,6))
        s=np.sqrt(np.mean(t*t,axis=0));x=t/s/np.sqrt(6);z=q/s/np.sqrt(6)
        a=np.sum(z*z,axis=1);b=np.sum(x*x,axis=1);dot=z@x.T
        expected=np.exp(-(a[:,None]+b[None,:])/2)*dot
        k=blocks(t,q);reverse=blocks(t,-q)
        np.testing.assert_allclose(k['env'][1],expected)
        for name,(g,c) in k.items():
            np.testing.assert_allclose(c,-reverse[name][1],atol=1e-12)
            self.assertGreater(np.linalg.eigvalsh(g).min(),-1e-10)

    def test_family_folds_and_target_isolation(self):
        rng=np.random.default_rng(33)
        def rows(n,prefix):
            return [dict(family=prefix+str(i//3),target=float(rng.normal()),**{k:rng.normal(size=6) for k in ('move','churn','opp','mover')}) for i in range(n)]
        t,q=rows(30,'t'),rows(9,'q');seen=[]
        for a,b in folds(t):
            self.assertFalse({x['family'] for x in a}&{x['family'] for x in b});seen.extend(id(x) for x in b)
        self.assertEqual(sorted(seen),sorted(map(id,t)))
        chosen=tune(t);altered=copy.deepcopy(q)
        for x in altered:x['target']+=1000
        for m,v in chosen.items():
            a=fit_predict(components(t,q)[m],np.array([x['target'] for x in t]),-v[1],v[2])
            b=fit_predict(components(t,altered)[m],np.array([x['target'] for x in t]),-v[1],v[2]);np.testing.assert_equal(a,b)
        with self.assertRaisesRegex(ValueError,'FAMILY'):components(t,t)

if __name__=='__main__':unittest.main()
