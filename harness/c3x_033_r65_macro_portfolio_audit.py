"""Retrospective exact R64 portfolio audit: no new searches, no live inputs."""
import argparse, hashlib, json, zipfile
from pathlib import Path
from collections import Counter
ARCHIVE='00c7d90f5af507e49991d93a32ca195ad9878790b378b8a15a7870dd98c6ddc2'
RESULT='03116f7b0bb3bd18148852cd16149e3ee3568be0b47f87a83b3eada333be7208'
GOALS=('central_influence','minor_mobility','king_zone_pressure')
def sha(b):return hashlib.sha256(b).hexdigest()
def req(ok,msg):
    if not ok:raise ValueError(msg)
def sets(mask):return [g for i,g in enumerate(GOALS) if mask&(1<<i)]
def frontier(s):return sorted(m for m in s if not any(m!=n and m&n==m for n in s))
def leaf(l):
    legal=l['legal'];scores=l['scores'];req(set(scores)=={'8','10'},'depth')
    req(all(set(s)==set(legal) for s in scores.values()),'support')
    if not all(x['status']=='finite' for s in scores.values() for x in s.values()):return {'status':'HOLD_NONFINITE'}
    mx={d:max(x['cp'] for x in s.values()) for d,s in scores.items()}
    cheap=[u for u in legal if all(mx[d]-s[u]['cp']<=20 for d,s in scores.items())]
    masks={u:sum(1<<i for i,g in enumerate(GOALS) if u in l['goals'][g]) for u in cheap}
    attainable={m for m in range(8) if any(m&v==m for v in masks.values())}
    # A common near-best continuation at both depths is required even for the empty subset.
    return {'status':'OK' if cheap else 'HOLD_NO_COMMON_NEAR_BEST','legal':len(legal),'cheap_count':len(cheap),'attainable':sorted(attainable),'frontier':[sets(x) for x in frontier(attainable)],'witnesses':{str(m):[u for u,v in masks.items() if m&v==m] for m in sorted(attainable)}}
def audit(path):
    req(sha(path.read_bytes())==ARCHIVE,'archive sha')
    with zipfile.ZipFile(path) as z:
        req(z.testzip() is None,'CRC');raw=z.read('R64_RESULTS.json')
    req(sha(raw)==RESULT,'result sha');d=json.loads(raw);out=[];counts=Counter()
    for c in d['cases']:
        r={'id':c['id'],'phase':c['phase'],'pair':c['pair'],'root_preference':c['root_preference'],'near_equal':c['near_equal'],'roots':{}}
        for u in c['pair']:
            leaves={v:leaf(l) for v,l in c['roots'][u]['leaves'].items()}
            counts.update(x['status'] for x in leaves.values())
            if len(leaves)==2 and all(x['status']=='OK' for x in leaves.values()):
                a=set.intersection(*(set(x['attainable']) for x in leaves.values()))
                summary={'status':'OK','attainable':sorted(a),'frontier':[sets(x) for x in frontier(a)]}
            else:summary={'status':'HOLD'}
            r['roots'][u]={'leaves':leaves,'summary':summary}
        a,b=[r['roots'][u]['summary'] for u in c['pair']]
        if a['status']==b['status']=='OK':
            x,y=set(a['attainable']),set(b['attainable']);r['portfolio_relation']='A_DOMINATES' if x>y else 'B_DOMINATES' if y>x else 'EQUAL' if x==y else 'INCOMPARABLE'
        else:r['portfolio_relation']='HOLD'
        counts[r['portfolio_relation']]+=1;out.append(r)
    return {'scope':'retrospective R64; 3 geometric goal proxies; two sampled replies; same continuation within 20cp of both depth-specific maxima; not a long-horizon or causal claim','new_searches':0,'archive_sha256':ARCHIVE,'result_sha256':RESULT,'counts':dict(counts),'cases':out}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('output',type=Path);a=p.parse_args();x=audit(a.archive);a.output.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n');print(json.dumps({'counts':x['counts'],'cases':[{'id':r['id'],'pair':r['pair'],'preference':r['root_preference'],'relation':r['portfolio_relation'],'roots':{u:v['summary'] for u,v in r['roots'].items()}} for r in x['cases']]},indent=2))
