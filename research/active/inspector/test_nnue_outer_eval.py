import unittest
import math
import random
from nnue_outer_eval import evaluate, div, TB_LIMIT


class OuterTests(unittest.TestCase):
    def test_signed_truncation(self):
        self.assertEqual(div(-5,2),-2)
        self.assertEqual(div(5,2),2)

    def test_branch_and_missing(self):
        args=dict(use_nnue=True,psq=2048,non_pawn_material=0,optimism=0,rule50=0)
        self.assertEqual(evaluate(**args)['reason'],'RAW_NNUE_REQUIRED')
        args['psq']=2049
        self.assertEqual(evaluate(**args)['reason'],'CLASSICAL_VALUE_REQUIRED')
        self.assertEqual(evaluate(**args,classical=107)['final_internal_value'],100)
        args.update(psq=0,use_nnue=False)
        self.assertEqual(evaluate(**args,classical=-107)['final_internal_value'],-100)

    def test_random_reference(self):
        rng=random.Random(621)
        for _ in range(500):
            p,q=rng.randrange(-20000,20001),rng.randrange(-20000,20001)
            psq=rng.randrange(-2048,2049); material=rng.randrange(0,22000)
            optimism=rng.randrange(-300,301); half=rng.randrange(0,151)
            n=math.trunc((1000*p+1048*q)/(1024*16))
            c=math.trunc(abs(p-q)/16)
            o=optimism+math.trunc(optimism*(c+abs(psq-n))/512)
            v=math.trunc((n*(945+material//64)+o*(150+material//64))/1024)
            end=math.trunc(v*(200-half)/214)
            r=evaluate(use_nnue=True,psq=psq,non_pawn_material=material,optimism=optimism,
                       rule50=half,psqt=p,positional=q)
            self.assertEqual((r['adjusted_nnue'],r['complexity'],r['optimism_adjusted'],r['before_rule50'],r['final_internal_value']),
                             (n,c,o,v,min(TB_LIMIT,max(-TB_LIMIT,end))))

    def test_clamp_and_scope(self):
        args=dict(use_nnue=False,psq=0,non_pawn_material=0,optimism=0,rule50=0)
        self.assertEqual(evaluate(**args,classical=50000)['final_internal_value'],TB_LIMIT)
        self.assertEqual(evaluate(**args,classical=-50000)['final_internal_value'],-TB_LIMIT)
        with self.assertRaises(ValueError): evaluate(**args,classical=2**31)
        args['rule50']=-1
        with self.assertRaises(ValueError): evaluate(**args,classical=0)


if __name__=='__main__': unittest.main()
