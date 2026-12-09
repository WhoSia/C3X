"""Archive-only recurrence across generic occupancy, attack and reply-set transitions."""
import argparse, json, zipfile
import numpy as np
from c3x_rule_oracle import Board, legal, push, parse_move, attackers, color
from c3x_move_pattern_control import load, HASHES
from c3x_label_free_recurrence import unit

PIECES='PNBRQKpnbrqk'
PROMO=('', 'q','r','b','n')

def views(board, mover):
    def sq(i): return i if mover==1 else i^56
    occ=np.zeros(768,np.int8); att=np.zeros(128,np.int8); reply=np.zeros(20480,np.int8)
    for i,p in enumerate(board.b):
        if p!='.':occ[64*PIECES.index(p if mover==1 else p.swapcase())+sq(i)]=1
    for t in range(64):
        for j,c in enumerate((mover,-mover)):att[64*j+sq(t)]=len(attackers(board.b,t,c))
    for f,t,p in legal(board):reply[(sq(f)*64+sq(t))*5+PROMO.index(p)]=1
    return dict(occupancy=occ,attack=att,reply=reply)

def cohort(path, letter, digest):
    rows,excluded=load(path,letter,digest)
    with zipfile.ZipFile(path) as z:lock=json.loads(z.read(f'R82{letter}_CANDIDATE_LOCK.json'))
    source={r['game_sha256']:r for r in lock['rows']}
    for r in rows:
        k=source[r['id']];root=Board.parse(k['root_fen']);moves=list(map(parse_move,k['pair']))
        if not all(m in legal(root) for m in moves):raise ValueError('illegal candidate')
        a,b=(views(push(root,m),root.turn) for m in moves)
        for v in a:r[v]=(b[v]-a[v]).astype(np.float32)
    return rows,excluded

VIEWS=('occupancy','attack','reply','x','y')
METHODS=('movement','occupancy','attack','reply','x','x_attack_reply')

def run(train,test):
    rows=[];hold=[]
    for q in test:
        pool=sorted((r for r in train if r['bucket']==q['bucket'] and r['family']!=q['family']),key=lambda r:r['id'])
        if not pool or any(not np.any(q[v]) for v in VIEWS):hold.append(q['id']);continue
        # Same reference support for every selector; exclude zero vectors for both endpoints.
        pool=[r for r in pool if all(np.any(r[v]) for v in VIEWS)]
        if not pool:hold.append(q['id']);continue
        dots={v:unit(np.stack([r[v] for r in pool]))@unit(q[v]) for v in VIEWS}
        # Soft exact move descriptor component match, no representation input.
        dots['movement']=np.array([sum(a==b for x,y in zip(r['exact'],q['exact']) for a,b in zip(x,y))/10 for r in pool])
        dots['x_attack_reply']=(dots['x']+dots['attack']+dots['reply'])/3
        scores={};neighbors={}
        for method in METHODS:
            i=int(np.argmax(dots[method]));neighbors[method]=pool[i]['id'];scores[method]={v:float(dots[v][i]) for v in VIEWS}
        scores['uniform']={v:float(np.mean(dots[v])) for v in VIEWS}
        rows.append(dict(id=q['id'],family=q['family'],bucket=q['bucket'],pool=len(pool),neighbors=neighbors,scores=scores))
    return rows,hold

def summarize(rows):
    groups=sorted({r['family'] for r in rows}); methods=METHODS+('uniform',)
    def mean(rs,m,v):return float(np.mean([r['scores'][m][v] for r in rs]))
    return dict(n=len(rows),families=len(groups),mean={m:{v:mean(rows,m,v) for v in VIEWS} for m in methods},family_equal={m:{v:float(np.mean([mean([r for r in rows if r['family']==g],m,v) for g in groups])) for v in VIEWS} for m in methods})

def main():
    p=argparse.ArgumentParser();p.add_argument('internal');p.add_argument('external');a=p.parse_args()
    b,eb=cohort(a.internal,'B',HASHES[0]);c,ec=cohort(a.external,'C',HASHES[1]);train=[r for r in b if r['split']=='train'];test=[r for r in b if r['split']=='test']
    if {r['family'] for r in train}&{r['family'] for r in test+c}:raise ValueError('family overlap')
    out=dict(train=len(train),excluded=dict(internal=eb,external=ec),results={})
    for name,qs in [('internal',test),('external',c)]:
        rows,hold=run(train,qs);out['results'][name]=dict(summary=summarize(rows),hold=hold,rows=rows)
    print(json.dumps(out,indent=2))
if __name__=='__main__':main()
