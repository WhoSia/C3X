"""Optional exact attribution receipt extension for the offline evidence CLI."""
import io
import json
from pathlib import Path
import zipfile
from c3x_evidence_archive import require, sha

CATALOG = {
    'exact': ('98fb2b519a8dd270c0bbab8c2f3b06bd5397e2971993ef7c3a00e7a1aea39af5', 'exact.json', 'a6fe5246dd92b9ef61b8f7f91a24169851cd7c5886af4498944c6c0cd3fa1424', 'c3x-exact-group-allocation-v1'),
    'st': ('f0befed9929d8c61fdb995edb1c4bdf34cbe3759f8c92fe603da6186dcf9c4ce', 'results/st.json', 'ea0fad19471b0b7624c144dc7c6fd9ab093bef4a08950f2728e2901dfec9c15a', 'c3x-shapley-taylor-order2-v1'),
}


def load(path, kind):
    digest, member, inner, schema = CATALOG[kind]
    with Path(path).open('rb') as f:
        raw = f.read(8*1024*1024+1)
    require(len(raw)<=8*1024*1024 and sha(raw)==digest, 'ATTRIBUTION_ARCHIVE_SHA')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(z.getinfo(member).file_size<=32*1024*1024, 'ATTRIBUTION_SIZE')
        blob=z.read(member)
    require(sha(blob)==inner, 'ATTRIBUTION_MEMBER_SHA')
    data=json.loads(blob)
    require(data['schema']==schema, 'ATTRIBUTION_SCHEMA')
    rows=data['rows']; index={r['case']:r for r in rows}
    require(len(index)==len(rows)==472, 'ATTRIBUTION_COVERAGE')
    return index


def detail(base, exact, st):
    x=exact['exact']; p=base['paths']
    require(base['case']==exact['case']==st['case'] and base['split']==exact['split']==st['split'], 'ATTRIBUTION_JOIN')
    require(base['static']['buckets']==[st['bucket']]*2, 'ATTRIBUTION_BUCKET')
    require(x['fc2_delta']==st['fc2_delta']==p['fc2_delta'] and x['coalitions']==st['coalitions'], 'ATTRIBUTION_ENDPOINT')
    d=x['denominator']; t=st['denominator']; groups=x['groups']; pairs=st['pairs']
    require(type(d) is int and d>0 and type(t) is int and t>0, 'ATTRIBUTION_DENOMINATOR')
    require([g['group'] for g in groups]==list(range(15)) and len(st['single'])==15, 'ATTRIBUTION_GROUPS')
    keys=[(r['i'],r['j']) for r in pairs]
    require(len(keys)==len(set(keys)) and all(0<=i<j<15 for i,j in keys), 'ATTRIBUTION_PAIRS')
    require(sum(g['numerator'] for g in groups)==d*x['fc2_delta'], 'ATTRIBUTION_SHAPLEY_SUM')
    require(sum(st['single'])+sum(r['numerator'] for r in pairs)==t*x['fc2_delta'], 'ATTRIBUTION_ST_SUM')
    require(all(g['min_raw']*d<=g['numerator']<=g['max_raw']*d for g in groups), 'ATTRIBUTION_RANGE')
    return dict(status='ARCHIVED_EXACT_ARITHMETIC', unit='raw fc2, root mover A minus B, not cp',
        fc2_delta=-x['fc2_delta'], coalitions=x['coalitions'],
        shapley=dict(denominator=d,groups=[dict(group=g['group'],numerator=-g['numerator'],min_raw=-g['max_raw'],max_raw=-g['min_raw']) for g in groups]),
        shapley_taylor=dict(denominator=t,single=[-v for v in st['single']],pairs=[dict(i=r['i'],j=r['j'],numerator=-r['numerator']) for r in pairs],omitted_dummy_pairs_are_zero=True),
        scope='fixed-head algebraic hybrids; not chess concepts or causal search explanations')


def extend(report, rows, exact, st):
    require(report['schema']=='c3x-archived-evidence-brief-v1', 'ATTRIBUTION_CASE_REQUIRED')
    eligible={r['case']:r for r in rows if 'paths' in r}
    require(set(eligible)==set(exact)==set(st), 'ATTRIBUTION_COVERAGE_JOIN')
    # Validate every joined row; report only the requested case.
    selected=None
    for key,base in eligible.items():
        value=detail(base,exact[key],st[key])
        if key==report['case']:selected=value
    result=dict(report)
    result['exact_attribution']=selected or dict(status='HOLD_NO_FIXED_HEAD_RECEIPT')
    result['attribution_receipts']={k:dict(archive_sha256=v[0],member_sha256=v[2]) for k,v in CATALOG.items()}
    return result
