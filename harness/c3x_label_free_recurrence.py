"""Exploratory archive-only, label-free cross-layer recurrence; not neural causality."""
import argparse, hashlib, json, zipfile
from collections import Counter
import numpy as np

HASHES = ('3c412699f4e3b92b834f52a09c3d6e3ffa95253d7e2a4384ad5c966e887ded4d',
          'bdeaa14c37b9a1ea5f825843c2f1f18890ceebe4d8b26c22d1cd24005bd024a8',
          '3ee56f6b59b672e667095053ca3dac6933bb20cd4e693842823df9e873cebb4f')

def read(path, digest, name):
    with open(path,'rb') as f:
        if hashlib.sha256(f.read()).hexdigest() != digest: raise ValueError('source hash')
    with zipfile.ZipFile(path) as z: return json.loads(z.read(name))

def pairs(data):
    out=[]; excluded=Counter()
    for r in data['records']:
        a,b=[c.get('activation') for c in r['children']]
        if a is None or b is None: excluded['missing']+=1;continue
        if a['meta'][0]!=b['meta'][0]: excluded['cross_bucket']+=1;continue
        x=np.subtract(b['transform'],a['transform'],dtype=float)
        y=np.subtract(b['ac1'],a['ac1'],dtype=float)
        if np.linalg.norm(x)==0 or np.linalg.norm(y)==0: excluded['zero_delta']+=1;continue
        out.append(dict(id=r['case'],family=r['family'],split=r['split'],bucket=a['meta'][0],x=x,y=y))
    return out,dict(excluded)

def unit(x):
    n=np.linalg.norm(x,axis=-1,keepdims=True)
    return np.divide(x,n,out=np.zeros_like(x),where=n>0)

def retrieve(train,test):
    records=[]; hold=[]
    for q in test:
        pool=sorted((r for r in train if r['bucket']==q['bucket'] and r['family']!=q['family']),key=lambda r:r['id'])
        if len(pool)<2: hold.append(q['id']);continue
        x=np.stack([r['x'] for r in pool]); y=unit(np.stack([r['y'] for r in pool])); qy=unit(q['y'])
        # Sign equivariance: candidate A/B exchange reverses both layer deltas.
        dot=unit(x)@unit(q['x']); signs=np.where(dot<0,-1.,1.)
        scores=(y@qy)*signs
        norms=np.linalg.norm(x,axis=1); qnorm=np.linalg.norm(q['x'])
        ix=int(np.argmax(abs(dot))); im=int(np.argmin(abs(np.log(norms/qnorm))))
        # No outcome, human label or test-vector fit in neighbor selection.
        records.append(dict(id=q['id'],family=q['family'],bucket=q['bucket'],pool=len(pool),
            nearest=pool[ix]['id'],input_abs_cos=float(abs(dot[ix])),
            scores=dict(cosine=float(scores[ix]),norm_only=float(scores[im]),uniform=float(np.mean(scores))),
            positive=dict(cosine=bool(scores[ix]>0),norm_only=bool(scores[im]>0)),
            orientation=int(signs[ix])))
    return records,hold

def aggregate(rows):
    if not rows:return {}
    families=sorted({r['family'] for r in rows})
    return dict(n=len(rows),families=len(families),mean_input_abs_cos=float(np.mean([r['input_abs_cos'] for r in rows])),
        means={k:float(np.mean([r['scores'][k] for r in rows])) for k in rows[0]['scores']},
        family_equal={k:float(np.mean([np.mean([r['scores'][k] for r in rows if r['family']==f]) for f in families])) for k in rows[0]['scores']},
        positive={k:sum(r['positive'][k] for r in rows) for k in rows[0]['positive']})

def annotation(rows,archive):
    # Separate post-hoc annotation. Not used to select or train neighbors.
    tags={r['case']:{k:v for k,v in r['features'].items() if k.startswith('H|') and not k.endswith('|xray') and v} for r in archive['forward']['records']}
    refs=[r for r in rows if r['split']=='test' and r['id'] in tags]
    queries=[r for r in rows if r['split']=='external_test' and r['id'] in tags]
    cases=[]
    for q in queries:
        pool=sorted((r for r in refs if r['bucket']==q['bucket'] and r['family']!=q['family']),key=lambda r:r['id'])
        if not pool:continue
        similarities=unit(np.stack([r['y'] for r in pool]))@unit(q['y'])
        i=int(np.argmax(abs(similarities))); ref=pool[i]; sign=-1 if similarities[i]<0 else 1
        a,b=tags[q['id']],{k:v*sign for k,v in tags[ref['id']].items()}
        x,y=q['y'],ref['y']*sign
        order=np.argsort(-abs(x*y),kind='stable')
        def drop(n):
            u,v=np.delete(x,order[:n]),np.delete(y,order[:n])
            return float(unit(u)@unit(v)) if np.linalg.norm(u)*np.linalg.norm(v)>0 else None
        # Compare exact signed coarse changes, not claimed absence of all concepts.
        eq=lambda j: tags[q['id']]=={k:v*(-1 if similarities[j]<0 else 1) for k,v in tags[pool[j]['id']].items()}
        cases.append(dict(id=q['id'],nearest=ref['id'],bucket=q['bucket'],similarity=float(abs(similarities[i])),
          drop1=drop(1),drop3=drop(3),query_tags=a,neighbor_tags=b,match=a==b,both_active=bool(a and b),disjoint=bool(a and b and not (a.keys()&b.keys())),uniform_match=float(np.mean([eq(j) for j in range(len(pool))]))))
    return cases

def main():
    p=argparse.ArgumentParser();p.add_argument('internal');p.add_argument('external');p.add_argument('annotations');args=p.parse_args()
    b,eb=pairs(read(args.internal,HASHES[0],'R82B_ACTIVATIONS.json'));c,ec=pairs(read(args.external,HASHES[1],'R82C_ACTIVATIONS.json'))
    train=[r for r in b if r['split']=='train']; test=[r for r in b if r['split']=='test']
    assert not ({r['family'] for r in train}&{r['family'] for r in test})
    output=dict(train=len(train),excluded=dict(internal=eb,external=ec),results={})
    for label,cohort in [('internal',test),('external',c)]:
        r,h=retrieve(train,cohort);output['results'][label]=dict(summary=aggregate(r),hold=h,records=r)
    a=annotation(b+c,read(args.annotations,HASHES[2],'ray-bidirectional.json'));output['annotation']=dict(n=len(a),match=sum(r['match'] for r in a),uniform_mean=float(np.mean([r['uniform_match'] for r in a])),both_active=sum(r['both_active'] for r in a),disjoint=sum(r['disjoint'] for r in a),records=a)
    print(json.dumps(output,indent=2))

if __name__=='__main__': main()
