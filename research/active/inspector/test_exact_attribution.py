import itertools
import random
import unittest
from fractions import Fraction
from exact_attribution import exact_groups
from recover_fc1 import infer_tail


class ExactAttributionTests(unittest.TestCase):
    def test_against_independent_permutations(self):
        rng=random.Random(41)
        for _ in range(20):
            coef=[[0]*32 for _ in range(31)]
            for i in range(1,31):
                coef[i]=[rng.randrange(-128,128) for _ in range(32)]
            head=dict(bias=-11,weights=[rng.randrange(-128,128) for _ in range(32)])
            f=[rng.randrange(-2000,2000) for _ in range(16)]
            g=f.copy()
            for i in range(4):g[i]+=rng.randrange(64,4096)
            a,b=[infer_tail(x,coef,head) for x in (f,g)]
            exact=exact_groups(a,b,coef,head)
            expected=[[] for _ in range(15)]
            for order in itertools.permutations(range(4)):
                z=g.copy();prior=b['scalar'][0]
                for i in order:
                    z[i]=f[i];now=infer_tail(z,coef,head)['scalar'][0]
                    expected[i].append(now-prior);prior=now
            for row,v in zip(exact['groups'],expected):
                self.assertEqual(Fraction(row['numerator'],exact['denominator']),Fraction(sum(v),len(v)) if v else 0)
                self.assertEqual(row['min_raw'],min(v,default=0))
                self.assertEqual(row['max_raw'],max(v,default=0))
            rev=exact_groups(b,a,coef,head)
            self.assertEqual(exact['denominator'],rev['denominator'])
            for x,y in zip(exact['groups'],rev['groups']):
                self.assertEqual(x['numerator'],-y['numerator'])
                self.assertEqual(x['min_raw'],-y['max_raw'])
                self.assertEqual(x['max_raw'],-y['min_raw'])

    def test_zero_delta_and_corruption(self):
        coef=[[0]*32 for _ in range(31)];head=dict(bias=5,weights=[1]*32)
        a=infer_tail([0]*16,coef,head)
        r=exact_groups(a,a,coef,head)
        self.assertEqual(r['coalitions'],1)
        self.assertEqual(sum(g['numerator'] for g in r['groups']),0)
        b=dict(a,fc1=[1]*32)
        with self.assertRaisesRegex(ValueError,'COALITION_FC1'):exact_groups(b,a,coef,head)

if __name__=='__main__':unittest.main()
