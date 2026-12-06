import unittest
from c3x_nnue_readout_sanity import contribution,spearman,top,ranks

class NNUEReadoutSanityTests(unittest.TestCase):
    def test_rank_ties_and_constant(self):
        self.assertEqual(ranks([2,1,2]),[1.5,0.,1.5])
        self.assertAlmostEqual(spearman([1,2,3],[3,2,1]),-1.)
        self.assertAlmostEqual(spearman([1,1,2],[2,2,3]),1.)
        self.assertIsNone(spearman([0,0],[1,2]))
    def test_exact_affine_contrast(self):
        w=[2,-3]+[0]*30;d=[5,4]+[0]*30
        c=contribution(w,d)
        self.assertEqual(sum(c),-2)
        self.assertEqual(top(c,2),[1,0])
        self.assertEqual(sum(c[i] for i in top(c,1)),-12)
        with self.assertRaises(ValueError):contribution(w[:-1],d)
        with self.assertRaises(ValueError):contribution([True]+w[1:],d)
    def test_permutation_control(self):
        w=list(range(32));d=[1]*32
        c=contribution(w,d);p=contribution(w[::-1],d)
        self.assertEqual(sum(c),sum(p))
        self.assertAlmostEqual(spearman(c,p),-1.)
        self.assertIsNone(spearman(d,d))
if __name__=="__main__":unittest.main()
