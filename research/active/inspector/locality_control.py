"""Perspective-controlled antisymmetric kernel probes of archived NNUE traces."""
import argparse
import json
from pathlib import Path
import numpy as np
from inspector import require
from nnue_transformer import cohort, indices
from c3x_evidence_archive import load_archive
from sparse_screen import movement


def features(root, children, obs, a, b):
    signed=[]; context=[]
    for p in (-root.turn,root.turn):
        r=set(indices(root,p)); x,y=[set(indices(c,p)) for c in children]
        u=np.array([len(r-x),len(x-r)]);v=np.array([len(r-y),len(y-r)])
        signed.extend(u-v);context.extend(u+v);context.append(len(x^y))
    return dict(move=movement(obs),churn=signed,context=context,
                opponent=np.subtract(a['transform'][:768],b['transform'][:768]).tolist(),
                mover=np.subtract(a['transform'][768:],b['transform'][768:]).tolist(),
                ac1=np.subtract(a['ac1'],b['ac1']).tolist())


def normalized(t,q):
    # Symmetric training augmentation implies zero mean for signed features.
    scale=np.sqrt(np.mean(t*t,axis=0));valid=scale>0
    return t[:,valid]/scale[valid],q[:,valid]/scale[valid]


def kernels(t,q,nonlinear=False):
    t,q=normalized(t,q);d=max(1,t.shape[1]);cross=q@t.T/d;gram=t@t.T/d
    if not nonlinear:return gram,cross
    tt=np.diag(gram);qq=np.sum(q*q,axis=1)/d
    def odd(dot,xx,yy):
        common=xx[:,None]+yy[None,:]
        return (np.exp(-np.maximum(0,common-2*dot)/2)-np.exp(-np.maximum(0,common+2*dot)/2))/2
    return odd(gram,tt,tt),odd(cross,qq,tt)


def predict(t,q):
    require(not {r['family'] for r in t}&{r['family'] for r in q},'FAMILY')
    y=np.array([r['target'] for r in t],dtype=float)
    def m(rs,k):return np.array([r[k] for r in rs],dtype=float)
    def k(key,nonlinear=False):return kernels(m(t,key),m(q,key),nonlinear)
    def add(*ks):return tuple(sum(v) for v in zip(*ks))
    def solve(ks):
        g,c=ks;return (c@np.linalg.solve(g+0.1*np.eye(len(t)),y)).tolist()
    base=k('move');arch=add(base,k('churn'))
    # All choices fixed; no test-based model selection. Each kernel block gets equal weight.
    out={'zero':[0.]*len(q),'movement':solve(base),'architecture':solve(arch)}
    for key in ('opponent','mover','ac1'):
        out[key+'_linear']=solve(add(arch,k(key)))
        out[key+'_odd_rbf']=solve(add(arch,k(key,True)))
    out['both_linear']=solve(add(arch,k('opponent'),k('mover')))
    out['both_odd_rbf']=solve(add(arch,k('opponent',True),k('mover',True)))
    # Symmetric architecture context may gate a signed linear effect.
    c=m(t,'context');cq=m(q,'context');s=c.std(axis=0);s=np.where(s>0,s,1.)
    c=(c-c.mean(axis=0))/s;cq=(cq-m(t,'context').mean(axis=0))/s
    def gate(x,z):return np.exp(-np.maximum(0,((x*x).sum(axis=1)[:,None]+(z*z).sum(axis=1)[None,:]-2*x@z.T))/(2*x.shape[1]))
    gt,gq=gate(c,c),gate(cq,c)
    g,cross=k('mover');out['mover_gated']=solve(add(arch,(g*gt,cross*gq)))
    return out


def run(bpath,cpath,receipt):
    old={r['case']:r for r in load_archive(receipt) if 'paths' in r};rows=[];seen=set()
    for path,kind in ((bpath,'b'),(cpath,'c')):
        for r,root,children in cohort(path,kind):
            if r['case'] not in old:continue
            o=old[r['case']];require(r['case'] not in seen and o['pair']==r['pair'] and o['split']==r['split'] and o['family']==r['family'],'JOIN');seen.add(r['case'])
            a,b=[c['activation'] for c in r['children']];bucket=a['meta'][0];require(bucket==b['meta'][0],'BUCKET')
            rows.append(dict(case=r['case'],family=r['family'],split=r['split'],bucket=bucket,target=o['facts'][0]['reply_count']-o['facts'][1]['reply_count'],**features(root,children,o,a,b)))
    require(seen==set(old),'COVERAGE');out=[]
    for bucket in range(8):
        t=[r for r in rows if r['bucket']==bucket and r['split']=='train']
        if len(t)<20:continue
        for split in ('test','external_test'):
            q=[r for r in rows if r['bucket']==bucket and r['split']==split]
            if not q:continue
            p=predict(t,q)
            for i,r in enumerate(q):out.append(dict(case=r['case'],family=r['family'],split=split,bucket=bucket,target=r['target'],pred={k:v[i] for k,v in p.items()}))
    return dict(schema='c3x-locality-control-v1',scope='exposed archives; architecture controls and fixed odd kernel probes; no semantic or causal inference',rows=out)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('b');p.add_argument('c');p.add_argument('receipt');p.add_argument('--output',required=True);a=p.parse_args()
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(run(a.b,a.c,a.receipt),f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
if __name__=='__main__':main()
