"""Order-two Shapley-Taylor on the SF16 fixed-head tail.
Equation 6 of Sundararajan et al. (2020), not uniform-context second differences.
Exact integer numerator with common denominator; algebraic hybrids only.
"""
import argparse,json
from math import comb,lcm
from pathlib import Path
import numpy as np
from inspector import load,require
from recover_fc1 import run as recover,infer_tail
from c3x_evidence_archive import load_archive


def allocate(values,active):
    n=len(active);require(len(values)==1<<n,'SIZE')
    single=[0]*15; pairs=[]
    d=lcm(*(comb(t,2) for t in range(2,n+1))) if n>=2 else 1
    # For order 2, Möbius coefficients on a singleton remain there;
    # every higher-order unanimity term is shared equally by its pairs.
    mu=np.asarray(values,dtype=np.int64).copy()
    for j in range(n):
        z=mu.reshape(-1,2,1<<j);z[:,1,:]-=z[:,0,:]
    for j,i in enumerate(active):single[i]=int(mu[1<<j])*d
    masks=np.arange(1<<n,dtype=np.int64)
    sizes=np.asarray([m.bit_count() for m in range(1<<n)],dtype=np.int64)
    weights=np.asarray([0,0]+[d//comb(t,2) for t in range(2,n+1)],dtype=np.int64)
    # Conservative bound for weighted int64 sum (otherwise use Python ints).
    safe=int(np.max(np.abs(mu)))*d*len(mu)<2**63
    for j,i in enumerate(active):
        for k,h in enumerate(active[j+1:],j+1):
            mask=(1<<j)|(1<<k);s=masks[(masks&mask)==mask]
            v=int(mu[s]@weights[sizes[s]]) if safe else sum(int(a)*int(b) for a,b in zip(mu[s],weights[sizes[s]]))
            pairs.append(dict(i=i,j=h,numerator=v))
    gap=int(values[-1])-int(values[0]);require(sum(single)+sum(r['numerator'] for r in pairs)==gap*d,'EFFICIENCY')
    return dict(denominator=d,single=single,pairs=pairs,fc2_delta=gap,coalitions=len(values))


def coalitions(a,b,coef,head):
    delta=np.asarray(a['mixed0'],dtype=np.int64)-b['mixed0'];w=np.asarray(coef[1:],dtype=np.int64)
    u=w[:15]*delta[:15,None]+w[15:]*delta[15:,None]
    active=np.flatnonzero(np.any(u!=0,axis=1)).tolist();states=np.asarray([b['fc1']],dtype=np.int64)
    for i in active:states=np.concatenate((states,states+u[i]),axis=0)
    require(np.array_equal(states[-1],a['fc1']),'FC1')
    v=np.clip(states>>6,0,127)@np.asarray(head['weights'],dtype=np.int64)+head['bias']
    require(int(v[0])==b['scalar'][0] and int(v[-1])==a['scalar'][0],'ENDPOINT')
    return v,active


def run(bpath,cpath,hpath,receipt):
    old={r['case']:r for r in load_archive(receipt) if 'paths' in r}
    h,_=load(hpath,'readout');rec=recover(bpath,cpath,hpath);rows=[];seen=set()
    for path,kind in ((bpath,'b'),(cpath,'c')):
        data,_=load(path,kind)
        for r in data['records']:
            case=r['case']
            if case not in old:continue
            require(case not in seen and old[case]['pair']==r['pair'] and old[case]['split']==r['split'],'JOIN');seen.add(case)
            a,b=[c['activation'] for c in r['children']];k=a['meta'][0];require(k==b['meta'][0],'BUCKET')
            coef=rec['buckets'][str(k)]['coefficients'];head=h['groups'][str(k)]
            for t in (a,b):require(all(t[key]==v for key,v in infer_tail(t['fc0'],coef,head).items()),'TAIL')
            v,active=coalitions(a,b,coef,head);rows.append(dict(case=case,bucket=k,split=r['split'],**allocate(v,active)))
    require(seen==set(old),'COVERAGE')
    return dict(schema='c3x-shapley-taylor-order2-v1',scope='fixed-head raw fc2, child perspective; B reference, algebraic hybrids, not chess causality',rows=rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('b','c','h','receipt'):p.add_argument(k)
    p.add_argument('--output',required=True);a=p.parse_args();r=run(a.b,a.c,a.h,a.receipt)
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(r,f,sort_keys=True,separators=(',',':'));f.write('\n')
if __name__=='__main__':main()
