"""Actual archived SF16 castling-candidate contrasts; descriptive, not a detector."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile
from nnue_transformer import cohort, indices
from castling_lattice import required
from harness.c3x_rule_oracle import parse_move

EXACT_SHA='98fb2b519a8dd270c0bbab8c2f3b06bd5397e2971993ef7c3a00e7a1aea39af5'
MEMBER_SHA='a6fe5246dd92b9ef61b8f7f91a24169851cd7c5886af4498944c6c0cd3fa1424'


def load_exact(path):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=EXACT_SHA:raise ValueError('EXACT_SHA')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:blob=z.read('exact.json')
    if hashlib.sha256(blob).hexdigest()!=MEMBER_SHA:raise ValueError('EXACT_MEMBER')
    d=json.loads(blob);by={r['case']:r for r in d['rows']}
    if d['schema']!='c3x-exact-group-allocation-v1' or len(by)!=len(d['rows']) or len(by)!=472:raise ValueError('EXACT_COVERAGE')
    return by


def run(bpath,cpath,exact_path):
    exact=load_exact(exact_path);rows=[];seen=set()
    for path,kind in ((bpath,'b'),(cpath,'c')):
        for r,root,children in cohort(path,kind):
            if r['case'] in seen:raise ValueError('DUPLICATE_CASE')
            seen.add(r['case']);flags=[required(root,parse_move(u)) for u in r['pair']]
            if not any(flags):continue
            acts=[c['activation'] for c in r['children']];a,b=acts
            if a is None or b is None:raise ValueError('MISSING_CASTLING_TRACE')
            # Child transformed vector is opponent first, original mover second.
            churn=[len(set(indices(children[0],p))^set(indices(children[1],p))) for p in (-root.turn,root.turn)]
            d=[x-y for x,y in zip(a['transform'],b['transform'])]
            halves=[d[:768],d[768:]]
            groups=None
            if r['case'] in exact:
                e=exact[r['case']];x=e['exact'];den=x['denominator']
                if e['split']!=r['split'] or x['fc2_delta']!=a['scalar'][0]-b['scalar'][0] or sum(g['numerator'] for g in x['groups'])!=den*x['fc2_delta']:raise ValueError('EXACT_JOIN')
                groups=dict(denominator=den,top3=[dict(group=g['group'],numerator=-g['numerator']) for g in sorted(x['groups'],key=lambda g:(-abs(g['numerator']),g['group']))[:3]])
            j,k=[c['judge'] for c in r['children']];gap=j['cp']-k['cp'] if j['kind']==k['kind']=='CP' and j['depth']==k['depth'] and type(j['cp']) is int and type(k['cp']) is int else None
            rows.append(dict(case=r['case'],split=r['split'],fen=root.fen(),pair=r['pair'],castle_flags=flags,feature_churn=churn,
                nonzero=[sum(v!=0 for v in h) for h in halves],abs_sum=[sum(map(abs,h)) for h in halves],
                top_channels=[[dict(channel=i+768*s,delta=h[i]) for i in sorted(range(768),key=lambda i:(-abs(h[i]),i))[:5]] for s,h in enumerate(halves)],
                fc2_mover_delta=b['scalar'][0]-a['scalar'][0],positional_mover_delta=b['scalar'][2]-a['scalar'][2],psqt_mover_delta=b['meta'][1]-a['meta'][1],
                same_bucket=a['meta'][0]==b['meta'][0],exact_group_top=groups,search_gap_cp=gap,search_depth=j['depth'] if gap is not None else None))
    if len(seen)!=576:raise ValueError('COHORT_COVERAGE')
    return dict(schema='c3x-castling-traces-v1',scope='all archived pairs containing a castling candidate; no root activation, no pure rights intervention or new search; top channels describe A minus B child transform, raw deltas root mover',rows=rows)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('b');p.add_argument('c');p.add_argument('exact');p.add_argument('--output',required=True);a=p.parse_args()
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(run(a.b,a.c,a.exact),f,sort_keys=True,indent=2);f.write('\n')

if __name__=='__main__':main()
