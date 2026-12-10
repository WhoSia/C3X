import math, random, struct, unittest
from fractions import Fraction
import numpy as np
from wiring_control import DESIGN,residual,rank
from shapley_taylor import allocate
from nnue_stacks import Reader,parse,forward,stack_hash,FT_HASH,VERSION,DIM,MAGIC

class Tests(unittest.TestCase):
    def test_projection(self):
        p,a=residual(DESIGN@np.arange(15));self.assertLess(float(np.max(np.abs(p))),1e-10)
        p,a=residual(np.random.default_rng(3).normal(size=105));self.assertLess(float(np.max(np.abs(DESIGN.T@p))),1e-10)
        np.testing.assert_equal(rank(np.array([2,1,2,3])),[1.5,0,1.5,3])
    def test_st(self):
        rng=random.Random(41)
        for n in range(2,7):
            for _ in range(12):
                v=[rng.randrange(-1000,1001) for i in range(1<<n)];out=allocate(v,list(range(n)));d=out['denominator']
                for row in out['pairs']:
                    i,j=row['i'],row['j'];q=Fraction(0)
                    for mask in range(1<<n):
                        if mask&((1<<i)|(1<<j)):continue
                        q+=Fraction(2,n*math.comb(n-1,mask.bit_count()))*(v[mask|(1<<i)|(1<<j)]-v[mask|(1<<i)]-v[mask|(1<<j)]+v[mask])
                    self.assertEqual(q,Fraction(row['numerator'],d))
    def test_dense_serialization(self):
        def u32(x):return struct.pack('<I',x)
        def block(n):return MAGIC+u32(n)+bytes(n)
        def affine(i,o,b,w):return np.full(o,b,dtype='<i4').tobytes()+np.full((o,(i+31)//32*32),w,dtype=np.int8).tobytes()
        h=stack_hash();raw=u32(VERSION)+u32(h^FT_HASH)+u32(0)+u32(FT_HASH)+block(1536)+block(1536*DIM)+block(8*DIM)
        for k in range(8):raw+=u32(h)+affine(1536,16,k,1)+affine(30,32,0,2)+affine(32,1,0,3)
        _,blocks,stacks=parse(raw);self.assertEqual(len(blocks),3);self.assertEqual(len(stacks),8)
        result=forward(stacks[3],[1]*1536);self.assertEqual(result['fc0'],[1539]*16);self.assertEqual(result['mixed0'],[4]*15+[24]*15);self.assertEqual(result['fc1'],[840]*32);self.assertEqual(result['ac1'],[13]*32);self.assertEqual(result['scalar'][0],1248)
        with self.assertRaisesRegex(ValueError,'TRAILING_BYTES'):parse(raw+b'x')
    def test_bad_leb(self):
        for b in (MAGIC+struct.pack('<I',2)+b'\x80\x80',MAGIC+struct.pack('<I',3)+b'\x80\x80\x80'):
            with self.assertRaises(ValueError):Reader(b).compressed(1,16)
if __name__=='__main__':unittest.main()
