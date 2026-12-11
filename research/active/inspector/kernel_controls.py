"""Train-only matched kernel shrinkage controls on pinned archived cases."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile
import numpy as np
from inspector import load, require

LOCKS = {
    'contrast': ('3816062d4199cea17ea0611eb4094aee60b051d11c37918bb9356b11d5f080fd','result.json','59948dc7d27cd42ec21ae4d6054c76f9735c5c6cf1aa2be857b4ca80582d3877'),
    'indices': ('ced9cfd2d7e05463f7d0e804d2506de502511f44dbbe0cad2c4e0da790fb624b','indices.json','9e415ce48af470f5f9f32a78dd82e05c832f4d239325cdbf90584dfbf9230537'),
}


def receipt(path,kind):
    digest,member,inner=LOCKS[kind]
    raw=Path(path).read_bytes();require(hashlib.sha256(raw).hexdigest()==digest,'RECEIPT_SHA')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:blob=z.read(member)
    require(hashlib.sha256(blob).hexdigest()==inner,'MEMBER_SHA')
    rows=json.loads(blob)['rows'];by={r['case']:r for r in rows}
    require(len(by)==len(rows)==576,'RECEIPT_COVERAGE');return by


def movement(row):
    def one(f):
        u=f['uci'];dx=ord(u[2])-ord(u[0]);dy=int(u[3])-int(u[1])
        return [int(f['actor'].lower()==p) for p in 'pnbrqk']+[int(f['victim'].lower()==p) for p in '.pnbrqk']+[abs(dx),abs(dy),dx,dy,int(len(u)==5)]
    return np.subtract(*map(one,row['facts']))


def kernel(t,q):
    s=np.sqrt(np.mean(t*t,axis=0));v=s>0;t=t[:,v]/s[v];q=q[:,v]/s[v];d=max(1,t.shape[1])
    g=t@t.T/d;c=q@t.T/d;tt=np.diag(g);qq=np.sum(q*q,axis=1)/d
    def odd(dot,x,y):
        z=x[:,None]+y[None,:]
        return (np.exp(-np.maximum(0,z-2*dot)/2)-np.exp(-np.maximum(0,z+2*dot)/2))/2
    return (g,c),(odd(g,tt,tt),odd(c,qq,tt))


def matched(linear,odd):
    g,c=linear;o,_=odd;mask=~np.eye(len(g),dtype=bool);x,y=g[mask],o[mask]
    gamma=max(0.,float(x@y/(x@x))) if x@x else 0.
    h=max(0.,float(np.mean(np.diag(o-gamma*g))))
    return (gamma*g+h*np.eye(len(g)),gamma*c),dict(gamma=gamma,h=h)


def predict(t,q):
    require(not {r['family'] for r in t}&{r['family'] for r in q},'FAMILY')
    def k(key):return kernel(np.array([r[key] for r in t],float),np.array([r[key] for r in q],float))
    move,mo=k('move');churn,co=k('churn');opp,op=k('opp');mover,mp=k('mover')
    om,a=matched(opp,op);mm,b=matched(mover,mp)
    y=np.array([r['target'] for r in t],float)
    def solve(*ks):
        g,c=tuple(sum(v) for v in zip(*ks));return (c@np.linalg.solve(g+.1*np.eye(len(t)),y)).tolist()
    return dict(zero=[0.]*len(q),architecture=solve(move,churn),both_linear=solve(move,churn,opp,mover),both_odd=solve(move,churn,op,mp),matched_linear=solve(move,churn,om,mm),nonlinear_architecture=solve(mo,co)),dict(opponent=a,mover=b)


def run(b,c,contrast,indices):
    obs=receipt(contrast,'contrast');idx=receipt(indices,'indices');rows=[];seen=set()
    eligible={k for k,v in obs.items() if 'paths' in v}
    for path,kind in ((b,'b'),(c,'c')):
        data,_=load(path,kind)
        for r in data['records']:
            key=r['case']
            if key not in eligible:continue
            o,i=obs[key],idx[key];require(key not in seen and r['pair']==o['pair']==i['pair'] and r['split']==o['split']==i['split'] and r['family']==o['family'] and i['root_fen']==o['fen'],'JOIN');seen.add(key)
            a,b=[v['activation'] for v in r['children']];k=a['meta'][0];require(k==b['meta'][0] and i['trace_available']==2,'TRACE')
            # indices receipt uses white,black; child transform uses opponent,mover.
            order=(1,0) if i['root_fen'].split()[1]=='w' else (0,1)
            z=np.subtract(*i['root_to_child'])[list(order)].ravel()
            v=np.subtract(a['transform'],b['transform'])
            rows.append(dict(case=key,family=r['family'],split=r['split'],bucket=k,target=o['facts'][0]['reply_count']-o['facts'][1]['reply_count'],move=movement(o),churn=z,opp=v[:768],mover=v[768:]))
    require(seen==eligible,'COVERAGE');out=[];fit={}
    for k in range(8):
        t=[r for r in rows if r['bucket']==k and r['split']=='train']
        if len(t)<20:continue
        for split in ('test','external_test'):
            q=[r for r in rows if r['bucket']==k and r['split']==split]
            if not q:continue
            pred,coef=predict(t,q);fit[str(k)]=coef
            for i,r in enumerate(q):out.append(dict(case=r['case'],family=r['family'],split=split,bucket=k,target=r['target'],pred={name:v[i] for name,v in pred.items()}))
    return dict(schema='c3x-kernel-shrinkage-control-v1',scope='train-only matched linear kernel and nonlinear architecture control; fixed penalty, exposed cohorts, no confirmatory claim',fit=fit,rows=out)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('b','c','contrast','indices'):p.add_argument(k)
    p.add_argument('--output',required=True);a=p.parse_args()
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(run(a.b,a.c,a.contrast,a.indices),f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
