"""Family-held-out tuning of odd NNUE probes and exact first-order envelope controls."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from inspector import load, require
from kernel_controls import receipt, movement

MODES = ('arch_linear', 'arch_odd', 'neural_linear', 'neural_cosine', 'neural_env', 'neural_odd')
RIDGES = (.1, 1., 10.)
WEIGHTS = (.25, 1., 4.)


def rows_from_archives(b, c, contrast, indices):
    obs, idx = receipt(contrast, 'contrast'), receipt(indices, 'indices')
    eligible = {k for k, v in obs.items() if 'paths' in v}
    rows, seen = [], set()
    for path, kind in ((b, 'b'), (c, 'c')):
        data, _ = load(path, kind)
        for r in data['records']:
            key = r['case']
            if key not in eligible:
                continue
            o, i = obs[key], idx[key]
            require(key not in seen and r['pair'] == o['pair'] == i['pair'] and r['split'] == o['split'] == i['split'] and r['family'] == o['family'] and i['root_fen'] == o['fen'], 'JOIN')
            seen.add(key)
            x, y = [v['activation'] for v in r['children']]
            k = x['meta'][0]
            require(k == y['meta'][0] and i['trace_available'] == 2, 'TRACE')
            order = (1, 0) if i['root_fen'].split()[1] == 'w' else (0, 1)
            z = np.subtract(*i['root_to_child'])[list(order)].ravel()
            v = np.subtract(x['transform'], y['transform'])
            rows.append(dict(case=key, family=r['family'], split=r['split'], bucket=k, target=o['facts'][0]['reply_count']-o['facts'][1]['reply_count'], move=movement(o), churn=z, opp=v[:768], mover=v[768:]))
    require(seen == eligible, 'COVERAGE')
    return rows


def blocks(t, q):
    s = np.sqrt(np.mean(t*t, axis=0)); valid = s > 0
    t, q = t[:, valid]/s[valid], q[:, valid]/s[valid]
    d = max(1, t.shape[1]); t, q = t/np.sqrt(d), q/np.sqrt(d)
    def calc(x, z):
        dot = x @ z.T
        a, b = np.sum(x*x, axis=1), np.sum(z*z, axis=1)
        norms = np.sqrt(a[:, None]*b[None, :])
        env = np.exp(-(a[:, None]+b[None, :])/2)*dot
        odd = (np.exp(-np.maximum(0, a[:, None]+b[None, :]-2*dot)/2)-np.exp(-np.maximum(0, a[:, None]+b[None, :]+2*dot)/2))/2
        return dict(linear=dot, cosine=np.divide(dot, norms, out=np.zeros_like(dot), where=norms>0), env=env, odd=odd)
    g, c = calc(t, t), calc(q, t)
    return {k: (g[k], c[k]) for k in g}


def components(t, q):
    require(not {r['family'] for r in t} & {r['family'] for r in q}, 'FAMILY')
    def get(k): return blocks(np.array([r[k] for r in t], float), np.array([r[k] for r in q], float))
    m, c, o, p = map(get, ('move', 'churn', 'opp', 'mover'))
    def add(*v): return tuple(sum(a) for a in zip(*v))
    base = add(m['linear'], c['linear'])
    return dict(arch_linear=(base, None), arch_odd=(add(m['odd'], c['odd']), None), **{'neural_'+k: (base, add(o[k], p[k])) for k in ('linear', 'cosine', 'env', 'odd')})


def fit_predict(comp, y, ridge, weight):
    (g, c), neural = comp
    if neural is not None:
        g, c = g+weight*neural[0], c+weight*neural[1]
    return c @ np.linalg.solve(g+ridge*np.eye(len(y)), y)


def folds(rows):
    families = sorted({r['family'] for r in rows}, key=lambda x: hashlib.sha256(x.encode()).digest())
    require(len(families) >= 3, 'CV_FAMILIES')
    for i in range(3):
        val = set(families[i::3]); yield [r for r in rows if r['family'] not in val], [r for r in rows if r['family'] in val]


def family_mae(rows, pred):
    groups = {}
    for r, p in zip(rows, pred): groups.setdefault(r['family'], []).append(abs(r['target']-p))
    return float(np.mean([np.mean(x) for x in groups.values()]))


def tune(train):
    losses = {m: {(r,w): [] for r in RIDGES for w in (WEIGHTS if m.startswith('neural_') else (0.,))} for m in MODES}
    for t, v in folds(train):
        comp = components(t, v); y = np.array([r['target'] for r in t], float)
        for m in MODES:
            for (ridge, weight), l in losses[m].items():
                pred = fit_predict(comp[m], y, ridge, weight)
                l.append(family_mae(v, pred))
    return {m: min((float(np.mean(l)), -r, w) for (r,w), l in candidates.items()) for m, candidates in losses.items()}


def run(b, c, contrast, indices):
    rows = rows_from_archives(b, c, contrast, indices); out, selected = [], {}
    for k in range(8):
        t = [r for r in rows if r['bucket']==k and r['split']=='train']
        if len(t)<20: continue
        best = tune(t); selected[str(k)] = {m: dict(cv_mae=v[0], ridge=-v[1], weight=v[2]) for m,v in best.items()}
        y = np.array([r['target'] for r in t], float)
        for split in ('test','external_test'):
            q = [r for r in rows if r['bucket']==k and r['split']==split]
            if not q: continue
            comp = components(t,q); pred = {'zero': np.zeros(len(q))}
            for m,v in best.items(): pred[m] = fit_predict(comp[m],y,-v[1],v[2])
            for i,r in enumerate(q): out.append(dict(case=r['case'],family=r['family'],split=split,bucket=k,target=r['target'],pred={m:float(p[i]) for m,p in pred.items()}))
    return dict(schema='c3x-group-cv-probes-v1',scope='exposed archive; 3-fold family-disjoint train-only tuning, fixed bandwidth; not fresh confirmation',selected=selected,rows=out)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('b','c','contrast','indices'): p.add_argument(k)
    p.add_argument('--output',required=True); a=p.parse_args()
    result=run(a.b,a.c,a.contrast,a.indices)
    with Path(a.output).open('x',encoding='utf-8') as f: json.dump(result,f,sort_keys=True,indent=2,allow_nan=False); f.write('\n')

if __name__=='__main__': main()
