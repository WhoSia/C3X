"""Recover SF16 FC1 integer coefficients from frozen train-only trace rows.
Full rank modulo a prime certifies rational full column rank. A deficient
modular rank is only HOLD. No native weight dump or new engine query.
"""
import argparse
import json
from pathlib import Path
from inspector import audit, clip, load, require, square, trunc, vector

P = 2**61 - 1  # prime, larger than the signed int32 parameter range
N = 31        # intercept + 30 inputs
OUT = 32


def matrices(rows):
    x, y = [], []
    for a in rows:
        x.append([1] + vector(a['mixed0'], 30, 0, 127))
        y.append(vector(a['fc1'], OUT, -2**31, 2**31-1))
    return x,y


def solve(x, y):
    require(len(x) == len(y), 'ROW_COUNT')
    aug = [[v % P for v in a+b] for a,b in zip(x,y)]
    rank = 0
    for j in range(N):
        pivot = next((i for i in range(rank,len(aug)) if aug[i][j]), None)
        if pivot is None:
            continue
        aug[rank],aug[pivot] = aug[pivot],aug[rank]
        r = aug[rank]
        inv = pow(r[j], -1, P)
        r[:] = [(v*inv) % P for v in r]
        for i,s in enumerate(aug):
            if i != rank and s[j]:
                factor = s[j]
                s[:] = [(v-factor*w) % P for v,w in zip(s,r)]
        rank += 1
    if any(not any(r[:N]) and any(r[N:]) for r in aug):
        raise ValueError('INCONSISTENT_TRAIN')
    if rank != N:
        return dict(status='HOLD_MODULAR_RANK', rank_mod_p=rank, train_rows=len(x))
    coef = [[v if v <= P//2 else v-P for v in r[N:]] for r in aug[:N]]
    vector(coef[0], OUT, -2**31, 2**31-1)
    for w in coef[1:]:
        vector(w, OUT, -128, 127)
    require(parity(x,y,coef) == len(x), 'INTEGER_TRAIN_PARITY')
    return dict(status='IDENTIFIED_ON_TRAIN', rank_mod_p=rank, train_rows=len(x), coefficients=coef)


def predict(x, coef):
    return [sum(a*b for a,b in zip(x,col)) for col in zip(*coef)]


def parity(x,y,coef):
    return sum(predict(a,coef) == b for a,b in zip(x,y))


def infer_tail(fc0, coef, head):
    """Reconstruct the positional network tail, with FC0 as the boundary."""
    vector(fc0, 16, -2**31, 2**31-1)
    mixed = [square(v) for v in fc0[:15]] + [clip(v) for v in fc0[:15]]
    fc1 = predict([1]+mixed, coef)
    ac1 = [clip(v) for v in fc1]
    fc2 = head['bias'] + sum(w*v for w,v in zip(head['weights'], ac1))
    skip = trunc(fc0[15]*9600, 8128)
    return dict(mixed0=mixed, fc1=fc1, ac1=ac1, scalar=[fc2,skip,fc2+skip])


def tail_parity(rows, coef, head):
    return sum(all(a[k] == v for k,v in infer_tail(a['fc0'],coef,head).items()) for a in rows)


def collect(data, bucket, split):
    return [c['activation'] for r in data['records'] if r['split']==split
            for c in r['children'] if c['activation'] is not None and c['activation']['meta'][0]==bucket]


def run(native_b, native_c, readout):
    b,bsha = load(native_b,'b'); c,csha = load(native_c,'c'); h,hsha = load(readout,'readout')
    require(h['native_sha']==bsha and h['candidate_sha']==b['candidate_sha'], 'READOUT_LINEAGE')
    require(b['original_sha']==c['original_sha'] and b['patched_sha']==c['patched_sha'], 'INSTRUMENT_LINEAGE')
    audit(b,h['groups']); audit(c,h['groups'])
    require({r['split'] for r in b['records']}=={'train','test'} and {r['split'] for r in c['records']}=={'external_test'}, 'SPLITS')
    train_groups = {r['family'] for r in b['records'] if r['split']=='train'}
    require(not train_groups & {r['family'] for r in b['records'] if r['split']=='test'}, 'INTERNAL_GROUP_OVERLAP')
    require(not train_groups & {r['family'] for r in c['records']}, 'EXTERNAL_GROUP_OVERLAP')
    require(not {r['case'] for r in b['records']} & {r['case'] for r in c['records']}, 'CASE_OVERLAP')
    results = {}
    for bucket in range(8):
        x,y = matrices(collect(b,bucket,'train'))
        r = solve(x,y)
        for label,data,split in [('train',b,'train'),('internal',b,'test'),('external',c,'external_test')]:
            rows = collect(data,bucket,split)
            xx,yy = matrices(rows)
            coef = r.get('coefficients')
            r[label] = dict(rows=len(xx),exact=parity(xx,yy,coef) if coef is not None else None,
                            tail_exact=tail_parity(rows,coef,h['groups'][str(bucket)]) if coef is not None else None)
        results[str(bucket)] = r
    return dict(schema='c3x-sf16-fc1-recovery-v1',prime=P,inputs_sha256={'b':bsha,'c':csha,'readout':hsha},buckets=results,scope='integer FC1 affine reconstruction in identified buckets from frozen B train traces; not a native weight dump, new engine run, full-network recovery, semantic or search validation')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('native_b');p.add_argument('native_c');p.add_argument('readout');p.add_argument('--output',required=True)
    a=p.parse_args();r=run(a.native_b,a.native_c,a.readout)
    with Path(a.output).open('x',encoding='utf-8',newline='\n') as f:
        json.dump(r,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps({k:{n:v for n,v in x.items() if n!='coefficients'} for k,x in r['buckets'].items()},sort_keys=True))

if __name__=='__main__':
    main()
