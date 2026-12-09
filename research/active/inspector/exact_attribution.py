"""Exact Shapley allocation for the recovered SF16 fixed-head positional tail.

Groups are the two mixed0 inputs from one FC0 channel; the 16th channel
(skip) is separate. Coalitions are algebraic hybrids, not chess positions.
Run from repository root, with NumPy and the four explicit locked archives.
"""
import argparse
from math import comb, lcm
import json
from pathlib import Path
import numpy as np
from inspector import load, require
from recover_fc1 import run as recover, infer_tail
from product.c3x_evidence_archive import load_archive


def exact_groups(a, b, coef, head):
    # A minus B, in child-side raw units. Remove exact dummy groups only.
    delta = np.asarray(a['mixed0'], dtype=np.int64)-b['mixed0']
    w1 = np.asarray(coef[1:], dtype=np.int64)
    updates = w1[:15]*delta[:15,None] + w1[15:]*delta[15:,None]
    active = np.flatnonzero(np.any(updates != 0, axis=1)).tolist()
    n = len(active)
    states = np.asarray([b['fc1']], dtype=np.int64)
    for i in active:
        states = np.concatenate((states, states+updates[i]),axis=0)
    require(np.array_equal(states[-1],a['fc1']), 'COALITION_FC1')
    values = np.clip(states >> 6,0,127) @ np.asarray(head['weights'],dtype=np.int64) + head['bias']
    require(int(values[0])==b['scalar'][0] and int(values[-1])==a['scalar'][0], 'COALITION_ENDPOINT')
    d = lcm(*(n*comb(n-1,k) for k in range(n))) if n else 1
    # Bound every weighted marginal sum by d times the full readout range.
    require(d*127*sum(abs(w) for w in head['weights']) < 2**63,'COALITION_OVERFLOW')
    masks = np.arange(1<<n,dtype=np.int64)
    sizes = np.asarray([i.bit_count() for i in range(1<<n)],dtype=np.int64)
    weights = np.asarray([d//(n*comb(n-1,k)) for k in range(n)],dtype=np.int64)
    groups = [dict(group=i,numerator=0,min_raw=0,max_raw=0) for i in range(15)]
    for j,i in enumerate(active):
        s = masks[(masks & (1<<j))==0]
        m = values[s+(1<<j)]-values[s]
        groups[i] = dict(group=i,numerator=int(m @ weights[sizes[s]]),min_raw=int(m.min()),max_raw=int(m.max()))
    gap = int(values[-1]-values[0])
    require(sum(g['numerator'] for g in groups)==d*gap,'SHAPLEY_EFFICIENCY')
    return dict(denominator=d,groups=groups,coalitions=1<<n,active_groups=n,fc2_delta=gap)


def compare_sample(exact, sampled):
    d=exact['denominator']; p=sampled['paths']; e=exact['groups']; s=sampled['groups']
    require(exact['fc2_delta']==sampled['fc2_delta'] and len(e)==len(s)==15,'SAMPLE_GAP')
    for x,y in zip(e,s):
        require(x['group']==y['group'] and x['min_raw']<=y['min_raw']<=y['max_raw']<=x['max_raw'],'SAMPLE_RANGE')
    ev=[g['numerator'] for g in e]; sv=[g['sum_raw'] for g in s]
    errs=[abs(a*p-b*d) for a,b in zip(ev,sv)]
    exact_sign_cross=[g['min_raw']<0<g['max_raw'] for g in e]
    sample_sign_cross=[g['sign_varies'] for g in s]
    top=lambda v: sorted(range(15),key=lambda i:(-abs(v[i]),i))[:3]
    return dict(exact_sign_cross=sum(exact_sign_cross),sample_sign_cross=sum(sample_sign_cross),
                missed_cross=sum(a and not b for a,b in zip(exact_sign_cross,sample_sign_cross)),
                mean_sign_disagreements=sum((a>0)-(a<0)!=(b>0)-(b<0) for a,b in zip(ev,sv)),
                top3_overlap=len(set(top(ev))&set(top(sv))),
                max_abs_error_raw=max(errs)/(d*p),
                relative_l1=sum(errs)/(p*sum(map(abs,ev))) if any(ev) else None)


def run(native_b,native_c,readout,receipt):
    archived=load_archive(receipt); observed={r['case']:r for r in archived if 'paths' in r}
    h,_=load(readout,'readout'); recovered=recover(native_b,native_c,readout)
    rows=[]; seen=set()
    for path,kind in ((native_b,'b'),(native_c,'c')):
        data,_=load(path,kind)
        for r in data['records']:
            case=r['case']
            if case not in observed:continue
            prev=observed[case]
            require(case not in seen and r['pair']==prev['pair'] and r['split']==prev['split'],'CASE_JOIN')
            seen.add(case)
            a,b=[c['activation'] for c in r['children']]; bucket=a['meta'][0]
            require(bucket==b['meta'][0],'FIXED_HEAD')
            coef=recovered['buckets'][str(bucket)]['coefficients'];head=h['groups'][str(bucket)]
            for t in (a,b):require(all(t[k]==v for k,v in infer_tail(t['fc0'],coef,head).items()),'TAIL_PARITY')
            e=exact_groups(a,b,coef,head)
            rows.append(dict(case=case,split=r['split'],pawn_rook=prev['pawn_rook'],same_capture=prev['same_capture'],exact=e,comparison=compare_sample(e,prev['paths'])))
    require(seen==set(observed),'COVERAGE')
    return dict(schema='c3x-exact-group-allocation-v1',rows=rows,scope='exact Shapley of fixed-head raw fc2 on algebraic coalition hybrids; not causal board or search explanation')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('native_b','native_c','readout','receipt'):p.add_argument(k)
    p.add_argument('--output',required=True);a=p.parse_args()
    result=run(a.native_b,a.native_c,a.readout,a.receipt)
    with Path(a.output).open('x',encoding='utf-8',newline='\n') as f:
        json.dump(result,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps(dict(rows=len(result['rows']),coalitions=sum(r['exact']['coalitions'] for r in result['rows']))))

if __name__=='__main__':main()
