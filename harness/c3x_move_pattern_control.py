"""Archived recurrence audit: oriented observed deltas, matched move controls."""
import argparse, json, zipfile, hashlib
from collections import Counter
import numpy as np
from c3x_label_free_recurrence import pairs, unit, HASHES

def descriptor(fen,u,coarse=False):
    board={}; rows=fen.split()[0].split('/')
    for y,row in enumerate(rows):
        x=0
        for p in row:
            if p.isdigit(): x+=int(p)
            else: board[chr(97+x)+str(8-y)]=p;x+=1
    p=board[u[:2]].lower(); captured=board.get(u[2:4],'.').lower()
    dx=ord(u[2])-ord(u[0]);dy=(int(u[3])-int(u[1]))*(1 if fen.split()[1]=='w' else -1)
    if p=='p' and dx and captured=='.': captured='p'  # legal candidate EP
    if coarse: dx,dy=int(np.sign(dx)),int(np.sign(dy))
    return p,dx,dy,captured,u[4:]

def load(path,letter,digest):
    if hashlib.sha256(open(path,'rb').read()).hexdigest()!=digest:raise ValueError('archive hash')
    with zipfile.ZipFile(path) as z:
        a=json.loads(z.read(f'R82{letter}_ACTIVATIONS.json')); lock=json.loads(z.read(f'R82{letter}_CANDIDATE_LOCK.json'))
    m={r['game_sha256']:r for r in lock['rows']};raw={r['case']:r for r in a['records']}
    assert len(m)==len(raw)==len(lock['rows'])==len(a['records'])
    assert m.keys()==raw.keys()
    assert all(m[i]['pair']==raw[i]['pair']==[c['uci'] for c in raw[i]['children']] for i in m)
    rows,ex=pairs(a)
    for r in rows:
        k=m[r['id']];assert k['group']==r['family'] and k['split']==r['split']
        for coarse in (False,True):r['coarse' if coarse else 'exact']=tuple(descriptor(k['root_fen'],u,coarse) for u in k['pair'])
    return rows,ex

def run(train,test):
    out=[]
    for q in test:
        pool=sorted((r for r in train if r['bucket']==q['bucket'] and r['family']!=q['family']),key=lambda r:r['id'])
        if not pool:continue
        # All comparisons use actually observed ordered B-A, no sign flip.
        x=unit(np.stack([r['x'] for r in pool]))@unit(q['x']); y=unit(np.stack([r['y'] for r in pool]))@unit(q['y'])
        pos=np.flatnonzero(x>0)
        if not len(pos):continue
        nearest=pos[np.argmax(x[pos])];norms=np.linalg.norm(np.stack([r['x'] for r in pool]),axis=1)
        norm=np.argmin(abs(np.log(norms/np.linalg.norm(q['x']))))
        row=dict(id=q['id'],family=q['family'],bucket=q['bucket'],cosine=float(y[nearest]),norm=float(y[norm]),uniform=float(y.mean()),input_cos=float(x[nearest]),matches={})
        for level in ('exact','coarse'):
            # Strict matching on ordered move pair; no representation access in null.
            match=np.array([i for i,r in enumerate(pool) if r[level]==q[level]],dtype=int)
            if len(match):
                matchpos=match[x[match]>0]
                row['matches'][level]=dict(n=len(match),uniform=float(y[match].mean()),global_cosine=float(y[nearest]),within_cosine=float(y[matchpos[np.argmax(x[matchpos])]]) if len(matchpos) else None)
        out.append(row)
    return out

def summary(rows):
    def agg(r,keys):
        if not r:return {}
        fam=sorted({x['family'] for x in r})
        return dict(n=len(r),families=len(fam),mean={k:float(np.mean([x[k] for x in r])) for k in keys},family_equal={k:float(np.mean([np.mean([x[k] for x in r if x['family']==f]) for f in fam])) for k in keys})
    result={'unrestricted':agg(rows,('cosine','norm','uniform','input_cos'))}
    for level in ('exact','coarse'):
        r=[dict(family=x['family'],**x['matches'][level]) for x in rows if level in x['matches']]
        result[level]=agg(r,('uniform','global_cosine'));r=[x for x in r if x['within_cosine'] is not None];result[level+'_positive_within']=agg(r,('uniform','within_cosine','global_cosine'))
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument('internal');p.add_argument('external');args=p.parse_args()
    b,eb=load(args.internal,'B',HASHES[0]);c,ec=load(args.external,'C',HASHES[1]);train=[r for r in b if r['split']=='train'];test=[r for r in b if r['split']=='test']
    assert not ({r['family'] for r in train}&{r['family'] for r in test})
    result={}
    for name,cohort in [('internal',test),('external',c)]:
        rows=run(train,cohort);result[name]=dict(summary=summary(rows),eligible=len(cohort),rows=rows)
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
