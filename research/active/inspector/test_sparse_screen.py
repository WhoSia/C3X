import copy
import unittest
import numpy as np
from sparse_screen import screen, scale


class SparseScreenTests(unittest.TestCase):
    def test_scale_train_only(self):
        x,q,valid=scale(np.array([[1.,2.],[3.,2.]]),np.array([[100.,9.]]))
        np.testing.assert_equal(x,[[-1.,0.],[1.,0.]])
        np.testing.assert_equal(q,[[98.,7.]])
        np.testing.assert_equal(valid,[True,False])

    def test_training_selection_is_invariant_to_test_targets(self):
        rng=np.random.default_rng(11)
        def rows(n,family):
            result=[]
            for _ in range(n):
                z=rng.normal(size=10);m=rng.normal(size=3)
                result.append(dict(family=family,target=4*z[3]+2*z[5]+m[0],movement=m,transform=z,ac1=z.copy()))
            return result
        t=rows(120,'train');q=rows(30,'test')
        r=screen(t,q);self.assertEqual(r['selected']['transform'][0],3)
        self.assertEqual(len(set(r['selected']['transform'])),8)
        altered=copy.deepcopy(q)
        for a in altered:a['target']+=10000
        self.assertEqual(r,screen(t,altered))
        with self.assertRaisesRegex(ValueError,'FAMILY'):screen(t,t)

if __name__=='__main__':unittest.main()
