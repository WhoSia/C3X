"""Compare pair-interaction transfer against exact marginal magnitude baselines.
Archived, exposed R82B/C cohorts. Not a causal circuit identification.
"""
import argparse, hashlib, json, zipfile
from pathlib import Path
import numpy as np

LOCKS = (
    ('05bb93675b63d167ccbb8e78ba6e92f93bfe34380579e8fa300608fa62502473', 'structure.json', 'cb154fe1eecce394f2fa87e964f663a0130ea62a4fe3bc69ba593cbbfea989ae'),
    ('98fb2b519a8dd270c0bbab8c2f3b06bd5397e2971993ef7c3a00e7a1aea39af5','exact.json','a6fe5246dd92b9ef61b8f7f91a24169851cd7c5886af4498944c6c0cd3fa1424'),
)
EDGES = [(i,j) for i in range(15) for j in range(i+1,15)]

def load(path,lock):
    sha,member,inner=lock
    if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=sha:raise ValueError('archive digest')
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:raise ValueError('crc')
        raw=z.read(member)
    if hashlib.sha256(raw).hexdigest()!=inner:raise ValueError('member digest')
    return json.loads(raw)

def join(structure,exact):
    refs={r['case']:r for r in exact['rows']}
    if len(refs)!=len(exact['rows']) or len(refs)!=len(structure['rows']):raise ValueError('coverage')
    seen=set();rows=[]
    for r in structure['rows']:
        key=r['case']; e=refs[key]; x=e['exact']
        if key in seen or r['split']!=e['split'] or r['coalitions']!=x['coalitions']:raise ValueError('join')
        seen.add(key)
        if [g['group'] for g in x['groups']]!=list(range(15)) or x['denominator']<=0:raise ValueError('groups')
        if sum(g['numerator'] for g in x['groups'])!=x['denominator']*x['fc2_delta']:raise ValueError('efficiency')
        marginal=np.abs(np.array([g['numerator']/x['denominator'] for g in x['groups']]))
        pairs={(p['i'],p['j']):p['abs_sum']/p['n'] for p in r['pairs']}
        if len(pairs)!=len(r['pairs']) or not set(pairs)<=set(EDGES):raise ValueError('edges')
        y=np.array([pairs.get(k,0.) for k in EDGES]);m=np.array([marginal[i]*marginal[j] for i,j in EDGES])
        rows.append(dict(case=key,split=r['split'],family=r['family'],bucket=r['bucket'],y=y,m=m,marginal=marginal))
    return rows

def fit(rows):
    # Fit log1p absolute interaction on log1p product of individual absolute
    # Shapley contributions. Single slope, intercept across all train edges.
    x=np.log1p(np.stack([r['m'] for r in rows]));y=np.log1p(np.stack([r['y'] for r in rows]))
    a=x-x.mean();b=y-y.mean();beta=float((a*b).sum()/(a*a).sum()) if (a*a).sum() else 0.
    return float(y.mean()-beta*x.mean()),beta

def means(rows,coef):
    y=np.stack([r['y'] for r in rows]);m=np.stack([r['m'] for r in rows]);alpha,beta=coef
    res=np.log1p(y)-alpha-beta*np.log1p(m)
    return {'raw':y.mean(axis=0),'marginal':m.mean(axis=0),'residual':res.mean(axis=0)}

def top(x):return sorted(range(len(EDGES)),key=lambda i:(-float(x[i]),i))[:5]

def compare(train,test):
    if {r['family'] for r in train}&{r['family'] for r in test}:raise ValueError('family leakage')
    c=fit(train);a,b=means(train,c),means(test,c)
    out={}
    for name in a:
        ids=top(a[name]);target=b['residual'] if name=='residual' else b['raw']
        out[name]=dict(edges=[EDGES[i] for i in ids],overlap=len(set(ids)&set(top(target))),selected_mean=float(target[ids].mean()),all_mean=float(target.mean()))
    # Shared residual outcome makes these three selectors directly comparable.
    out['residual_target']={name:dict(overlap=len(set(top(a[name]))&set(top(b['residual']))),selected_mean=float(b['residual'][top(a[name])].mean())) for name in a}
    return dict(train=len(train),test=len(test),alpha=c[0],beta=c[1],metrics=out)

def run(a,b):
    rows=join(load(a,LOCKS[0]),load(b,LOCKS[1]));res={}
    for k in sorted({r['bucket'] for r in rows}):
        t=[r for r in rows if r['bucket']==k and r['split']=='train']
        if len(t)<20:continue
        for split in ('test','external_test'):
            q=[r for r in rows if r['bucket']==k and r['split']==split]
            if q:res.setdefault(split,{})[str(k)]=compare(t,q)
    return dict(schema='c3x-edge-residual-v1',scope='train-only log1p magnitude regression; exposed archive, descriptive residual rank transfer; exact Shapley is not an independent causal control',results=res)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('structure');p.add_argument('exact');p.add_argument('--output',required=True);a=p.parse_args()
    r=run(a.structure,a.exact)
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(r,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
if __name__=='__main__':main()
