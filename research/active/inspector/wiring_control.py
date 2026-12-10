"""Separate additive group effects and parameter-only pair wiring from contextual recurrence."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile
import numpy as np

LOCKS = {
    'structure': ('05bb93675b63d167ccbb8e78ba6e92f93bfe34380579e8fa300608fa62502473','structure.json','cb154fe1eecce394f2fa87e964f663a0130ea62a4fe3bc69ba593cbbfea989ae'),
    'exact': ('98fb2b519a8dd270c0bbab8c2f3b06bd5397e2971993ef7c3a00e7a1aea39af5','exact.json','a6fe5246dd92b9ef61b8f7f91a24169851cd7c5886af4498944c6c0cd3fa1424'),
    'recovery': ('8b3da0386066349655aa2dea98d24fbc4c27f8de31147b0c212f37f4ccaf7611','results/fc1_verified.json','8a1c36b6b71b85dde4e86a564ff4e0188e2bf40145a75ea656824db75786edd5'),
    'head': ('0750a70cce0da50297292ebfeee698a86280d900cb0d2f68d3eac141cd76b01e','R83B_READOUT.json',None),
}
EDGES = [(i,j) for i in range(15) for j in range(i+1,15)]
DESIGN = np.array([[int(i in edge) for i in range(15)] for edge in EDGES],dtype=float)


def load(path,kind):
    digest,member,inner=LOCKS[kind]
    if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=digest:raise ValueError('archive digest '+kind)
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:raise ValueError('crc')
        raw=z.read(member)
    if inner and hashlib.sha256(raw).hexdigest()!=inner:raise ValueError('member digest')
    return json.loads(raw)


def residual(v):
    additive=DESIGN@np.linalg.lstsq(DESIGN,v,rcond=None)[0]
    return v-additive,additive


def rank(v):
    # average ranks for exact ties
    order=np.argsort(v,kind='stable'); out=np.empty(len(v));i=0
    while i<len(v):
        j=i+1
        while j<len(v) and v[order[j]]==v[order[i]]:j+=1
        out[order[i:j]]=(i+j-1)/2;i=j
    return out


def rho(a,b):
    a=rank(a);b=rank(b);a-=a.mean();b-=b.mean()
    d=np.linalg.norm(a)*np.linalg.norm(b)
    return float(a@b/d) if d else None


def top(v):return sorted(range(len(v)),key=lambda i:(-float(v[i]),i))[:5]


def wiring(coef,head):
    w=np.abs(np.asarray(coef[1:],dtype=float));w=w[:15]+w[15:]
    out=np.abs(np.asarray(head['weights'],dtype=float))
    return np.array([np.sum(out*w[i]*w[j]) for i,j in EDGES])


def build_rows(structure,exact):
    by={r['case']:r for r in exact['rows']}
    if len(by)!=len(exact['rows']) or len(by)!=len(structure['rows']):raise ValueError('coverage')
    seen=set(); rows=[]
    for r in structure['rows']:
        e=by[r['case']];x=e['exact']
        if r['case'] in seen or e['split']!=r['split'] or x['coalitions']!=r['coalitions']:raise ValueError('join')
        seen.add(r['case'])
        if x['denominator']<=0 or [g['group'] for g in x['groups']]!=list(range(15)) or sum(g['numerator'] for g in x['groups'])!=x['denominator']*x['fc2_delta']:raise ValueError('exact contract')
        m=np.abs(np.array([g['numerator']/x['denominator'] for g in x['groups']]))
        edges={(p['i'],p['j']):p['abs_sum']/p['n'] for p in r['pairs']}
        if len(edges)!=len(r['pairs']) or not set(edges)<=set(EDGES):raise ValueError('edge contract')
        rows.append(dict(case=r['case'],family=r['family'],split=r['split'],bucket=r['bucket'],x=np.log1p([m[i]*m[j] for i,j in EDGES]),y=np.log1p([edges.get(k,0.) for k in EDGES])))
    return rows


def run(structure,exact,recovery,heads):
    rows=build_rows(structure,exact);out={}
    for k in range(1,8):
        t=[r for r in rows if r['bucket']==k and r['split']=='train'];rec=recovery['buckets'][str(k)]
        if len(t)<20 or 'coefficients' not in rec:raise ValueError('unsupported bucket')
        x=np.stack([r['x'] for r in t]);y=np.stack([r['y'] for r in t]);xc=x-x.mean();yc=y-y.mean();beta=float((xc*yc).sum()/(xc*xc).sum());alpha=float(y.mean()-beta*x.mean())
        def get(rs):return np.mean([r['y']-alpha-beta*r['x'] for r in rs],axis=0)
        tr=get(t);pure,add=residual(tr)
        wire=wiring(rec['coefficients'],heads['groups'][str(k)])
        wire_pure,_=residual(np.log1p(wire))
        # Fit the single wiring coefficient on train only, after projection.
        b=float(pure@wire_pure/(wire_pure@wire_pure)) if wire_pure@wire_pure else 0.
        rem=pure-b*wire_pure
        report=dict(train=len(t),additive_r2=1-float(pure@pure/((tr-tr.mean())@(tr-tr.mean()))),wiring_beta=b,train_pure_wiring_rho=rho(pure,wire_pure),locked_pure_edges=[EDGES[i] for i in top(pure)],locked_remaining_edges=[EDGES[i] for i in top(rem)])
        for split in ('test','external_test'):
            q=[r for r in rows if r['bucket']==k and r['split']==split]
            if not q:continue
            if {r['family'] for r in t}&{r['family'] for r in q}:raise ValueError('group overlap')
            target=get(q);tp,_=residual(target);rp=tp-b*wire_pure
            def score(sel,target):return dict(overlap=len(set(top(sel))&set(top(target))),rho=rho(sel,target))
            report[split]=dict(n=len(q),res=score(tr,target),add=score(add,target),pure=score(pure,tp),wire=score(wire_pure,tp),raw_wire=score(wire,tp),remaining=score(rem,rp),wire_on_remaining=score(wire_pure,rp),pure_on_remaining=score(pure,rp))
        out[str(k)]=report
    return dict(schema='c3x-wiring-control-v1',scope='exposed archive; parameter-only pair proxy, train-fit marginal and additive projection; no causal or semantic identification',buckets=out)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in LOCKS:p.add_argument(k)
    p.add_argument('--output',required=True);a=p.parse_args()
    r=run(*(load(getattr(a,k),k) for k in LOCKS))
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(r,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
if __name__=='__main__':main()
