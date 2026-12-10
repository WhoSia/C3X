import random
import struct
import unittest
import numpy as np
from nnue_transformer import decode,indices,transform,parameters
from nnue_stacks import VERSION,FT_HASH,MAGIC,DIM,stack_hash,forward
from harness.c3x_rule_oracle import Board,START


def encode(v):
    b=bytearray()
    while True:
        t=v&127;v>>=7
        if (v==0 and not t&64) or (v==-1 and t&64):return bytes(b+bytes([t]))
        b.append(t|128)


class TransformerTests(unittest.TestCase):
    def test_decoder(self):
        rng=random.Random(2026)
        for width in (16,32):
            lo,hi=-(1<<(width-1)),(1<<(width-1))-1
            x=[lo,hi,-8193,-8192,-65,-64,-1,0,63,64,8191,8192]+[rng.randint(lo,hi) for _ in range(10000)]
            np.testing.assert_equal(decode(b''.join(map(encode,x)),len(x),width),x)
        raw=b'\x00'*1048575+encode(-32768)+b'\x01'
        x=decode(raw,1048577,16);self.assertEqual(x[-2:].tolist(),[-32768,1]);self.assertEqual(int(x[:-2].sum()),0)
        for raw in (b'\x80',b'\x80\x00',encode(32768),encode(-32769),b'\x00\x01'):
            with self.assertRaises(ValueError):decode(raw,1,16)
    def test_indices(self):
        b=Board.parse(START)
        self.assertEqual(len(indices(b,1)),32);self.assertEqual(indices(b,1),indices(b,-1))
        for k in range(64):
            p=['.']*64;p[k]='K';p[k^56]='k';p[k^1]='P';b=Board(''.join(p),1,'',None,0,1)
            r=Board(''.join(b.b[i^7] for i in range(64)),1,'',None,0,1)
            s=Board(''.join(b.b[i^56].swapcase() for i in range(64)),-1,'',None,0,1)
            self.assertEqual(indices(b,1),indices(r,1));self.assertEqual(indices(b,1),indices(s,-1))
        b=Board.parse('4k3/8/8/8/8/8/4P3/4K3 w - - 0 1')
        self.assertEqual(indices(b,1),[31*704+12,31*704+640+4,31*704+640+60])
    def test_full_synthetic(self):
        u=lambda x:struct.pack('<I',x)
        block=lambda raw:MAGIC+u(len(raw))+raw
        h=stack_hash();raw=u(VERSION)+u(h^FT_HASH)+u(0)+u(FT_HASH)
        raw+=block(encode(64)*1536)+block(encode(1)*(1536*DIM))+block(encode(-2)*(8*DIM))
        for _ in range(8):raw+=u(h)+bytes(16*4)+bytes([1])*(16*1536)+bytes(32*4)+bytes([1])*(32*32)+bytes(4)+bytes([1])*32
        _,bias,w,p,stacks=parameters(raw)
        b=Board.parse(START);t=transform(b,bias,w,p)
        self.assertEqual(t,dict(bucket=7,transform=[72]*1536,psqt=0))
        self.assertEqual(forward(stacks[7],t['transform'])['fc0'],[110592]*16)
        b=Board.parse('4k3/8/8/8/8/8/4P3/4K3 w - - 0 1')
        p[31*704+12,0]=1
        self.assertEqual(transform(b,bias,w,p)['psqt'],1)
        w[31*704+12,0]=32767
        self.assertEqual(transform(b,bias,w,p)['transform'][0],0)
if __name__=='__main__':unittest.main()
