import itertools
import random
import unittest
from fractions import Fraction
from nnue_eval_contrast import contrast, FIELDS
from nnue_outer_eval import evaluate


def inputs(**kw):
    return dict(dict(psqt=640,positional=1600,psq=150,non_pawn_material=12000,optimism=0,rule50=0),**kw)


class ContrastTests(unittest.TestCase):
    def test_context_changes_with_fixed_network(self):
        r=contrast(inputs(optimism=100,rule50=80),inputs(),perspective='white')
        self.assertEqual(r['gap'],-36)
        self.assertEqual(r['groups']['psqt']['numerator'],0)
        self.assertEqual(r['groups']['positional']['numerator'],0)
        self.assertEqual(r['coalitions'],4)
        self.assertEqual(sum(x['increment'] for x in r['waterfall']),r['gap'])

    def test_permutation_reference(self):
        rng=random.Random(621)
        for _ in range(12):
            a=inputs(**dict(zip(FIELDS,[rng.randint(-2000,2000),rng.randint(-2000,2000),rng.randint(-2000,2000),rng.randint(0,20000),rng.randint(-150,150),rng.randint(0,100)])))
            b=inputs()
            r=contrast(a,b,perspective='black')
            active=[k for k in FIELDS if a[k]!=b[k]]
            sums=dict.fromkeys(active,0); count=0
            for order in itertools.permutations(active):
                x=dict(b); old=evaluate(use_nnue=True,**x)['final_internal_value']
                for k in order:
                    x[k]=a[k]; new=evaluate(use_nnue=True,**x)['final_internal_value']
                    sums[k]+=new-old;old=new
                count+=1
            for k in active:
                self.assertEqual(Fraction(sums[k],count),Fraction(r['groups'][k]['numerator'],r['denominator']))
            s=contrast(b,a,perspective='black')
            self.assertEqual(s['gap'],-r['gap'])
            for k in FIELDS:
                self.assertEqual(Fraction(s['groups'][k]['numerator'],s['denominator']),-Fraction(r['groups'][k]['numerator'],r['denominator']))

    def test_identity_and_hold(self):
        r=contrast(inputs(),inputs(),perspective='white')
        self.assertEqual((r['gap'],r['coalitions'],r['denominator']),(0,1,1))
        self.assertEqual(contrast(inputs(psq=2049),inputs(),perspective='white')['status'],'HOLD')
        with self.assertRaises(ValueError): contrast(inputs(),inputs(),perspective='mover')
        with self.assertRaises(ValueError): contrast({'psq':0},inputs(),perspective='white')


if __name__=='__main__': unittest.main()
