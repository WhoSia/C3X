"""SF16 pinned NNUE dense-stack decoder and archived activation parity.
The feature transformer is indexed as compressed blocks, not decoded here.
No network download, engine execution, or arbitrary version inference.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import numpy as np
from inspector import NETWORK, load, require, square, clip, trunc

VERSION=0x7AF32F20
FT_HASH=0x7f234cb8 ^ 3072
MAGIC=b'COMPRESSED_LEB128'
DIM=64*11*32


def affine_hash(h,n):return ((0xCC03DAE4+n)^(h>>1)^((h<<31)&0xffffffff))&0xffffffff


def stack_hash():
    h=0xEC42E90D^3072
    for n in (16,32):h=(affine_hash(h,n)+0x538D24C7)&0xffffffff
    return affine_hash(h,1)


class Reader:
    def __init__(self,raw):self.raw=raw;self.pos=0
    def take(self,n):
        require(0<=n<=len(self.raw)-self.pos,'TRUNCATED');p=self.pos;self.pos+=n;return self.raw[p:self.pos]
    def u32(self):return struct.unpack('<I',self.take(4))[0]
    def compressed(self,count,width):
        require(self.take(len(MAGIC))==MAGIC,'LEB_MAGIC');n=self.u32();start=self.pos
        require(count<=n<=count*((width+6)//7),'LEB_SIZE');raw=self.take(n)
        a=np.frombuffer(raw,dtype=np.uint8);end=np.flatnonzero(a<128)
        require(len(end)==count and int(end[-1])==n-1,'LEB_COUNT')
        require(int(np.max(np.diff(end,prepend=-1)))<=(width+6)//7,'LEB_WIDTH')
        return dict(offset=start,bytes=n,values=count,bits=width)
    def affine(self,inputs,outputs):
        padded=(inputs+31)//32*32
        b=np.frombuffer(self.take(outputs*4),dtype='<i4').astype(np.int64)
        w=np.frombuffer(self.take(outputs*padded),dtype=np.int8).reshape(outputs,padded)[:,:inputs].astype(np.int64)
        return b,w


def parse(raw):
    r=Reader(raw);require(r.u32()==VERSION,'VERSION');h=stack_hash();require(r.u32()==(h^FT_HASH),'ARCHITECTURE_HASH')
    n=r.u32();require(n<=1024*1024,'DESCRIPTION_SIZE');desc=r.take(n).decode('utf-8',errors='replace')
    require(r.u32()==FT_HASH,'FEATURE_HASH')
    blocks=[r.compressed(count,width) for count,width in ((1536,16),(1536*DIM,16),(8*DIM,32))]
    stacks=[]
    for _ in range(8):
        require(r.u32()==h,'STACK_HASH');stacks.append(tuple(r.affine(i,o) for i,o in ((1536,16),(30,32),(32,1))))
    require(r.pos==len(raw),'TRAILING_BYTES')
    return desc,blocks,stacks


def forward(stack,x):
    require(len(x)==1536 and all(type(v) is int and 0<=v<=127 for v in x),'INPUT')
    (b0,w0),(b1,w1),(b2,w2)=stack
    fc0=(b0+w0@np.asarray(x,dtype=np.int64)).tolist()
    mixed=[square(v) for v in fc0[:15]]+[clip(v) for v in fc0[:15]]
    fc1=(b1+w1@np.asarray(mixed,dtype=np.int64)).tolist();ac1=[clip(v) for v in fc1]
    fc2=int((b2+w2@np.asarray(ac1,dtype=np.int64))[0]);skip=trunc(fc0[15]*9600,8128)
    return dict(fc0=fc0,mixed0=mixed,fc1=fc1,ac1=ac1,scalar=[fc2,skip,fc2+skip])


def run(net,bpath,cpath):
    with Path(net).open('rb') as f:raw=f.read(128*1024*1024+1)
    require(len(raw)<=128*1024*1024 and hashlib.sha256(raw).hexdigest()==NETWORK,'NETWORK_SHA')
    desc,blocks,stacks=parse(raw);results={}
    for path,kind in ((bpath,'b'),(cpath,'c')):
        data,_=load(path,kind);n=0;counts=[0]*8
        for r in data['records']:
            for c in r['children']:
                a=c['activation']
                if a is None:continue
                k=a['meta'][0];require(0<=k<8,'BUCKET');got=forward(stacks[k],a['transform'])
                require(all(a[key]==value for key,value in got.items()),'ARCHIVE_PARITY '+r['case']+' '+c['uci']);counts[k]+=1;n+=1
        results[kind]=dict(exact=n,by_bucket=counts)
    return dict(schema='c3x-sf16-dense-stack-v1',network_sha256=NETWORK,description=desc,compressed_blocks=blocks,results=results,scope='dense tail from archived transformed inputs; transformer weights and full scaled eval not reconstructed')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('net');p.add_argument('b');p.add_argument('c');a=p.parse_args()
    print(json.dumps(run(a.net,a.b,a.c),indent=2))
if __name__=='__main__':main()
