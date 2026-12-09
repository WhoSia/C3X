"""Outcome-blind synthetic relocation support scan; no readout or game causal effect."""
import argparse, hashlib, json, zipfile
from collections import Counter
from dataclasses import replace
from c3x_rule_oracle import Board, KN, step, color, king, checks, pins, attackers, sq
SHA='7e3ddf13a51fcbc064a1536c8d0b648c85e55276c0a8180d0c9d7571ec401103'

def distance(a,b):return max(abs(a%8-b%8),abs(a//8-b//8))
def mobility(b,f):return {s for dx,dy in KN if (s:=step(f,dx,dy)) is not None and color(b.b[s])!=b.turn}
def edit(b,s,t):
    a=list(b.b);a[t]=a[s];a[s]='.';return replace(b,b=''.join(a))
def scan(b):
    if b.ep is not None or checks(b,1) or checks(b,-1):return [],0,0
    c=b.turn; kings=[b.b.index(king(i)) for i in (1,-1)];out=[];targets=0;unmatched=0
    p0=pins(b)
    for f,p in enumerate(b.b):
        if p!=('N' if c==1 else 'n') or f in p0:continue
        targets+=1;before=mobility(b,f);empty={s for s in before if b.b[s]=='.'};edits=[]
        for s,piece in enumerate(b.b):
            if s==f or color(piece)!=c or piece.lower() not in ('b','n') or any(distance(s,k)<=1 for k in kings):continue
            # Donor outside all knight destinations (not merely legal ones).
            if any(step(f,dx,dy)==s for dx,dy in KN):continue
            for t,v in enumerate(b.b):
                if v!='.' or any(distance(t,k)<=1 for k in kings):continue
                if piece.lower()=='b' and ((s%8+s//8)-(t%8+t//8))%2:continue
                child=edit(b,s,t)
                if checks(child,1) or checks(child,-1) or f in pins(child):continue
                treatment=t in empty;want=before-{t} if treatment else before
                if mobility(child,f)!=want:continue
                def attack_signature(board):return tuple(len(attackers(board.b,t,col)) for col in (1,-1))
                key=(s,tuple(distance(t,k) for k in kings),tuple(bool(n) for n in attack_signature(b)),tuple(bool(n) for n in attack_signature(child)))
                edits.append(dict(s=s,t=t,child=child,treated=treatment,key=key,counts=(attack_signature(b),attack_signature(child))))
        controls={}
        for e in edits:
            if not e['treated']:controls.setdefault(e['key'],[]).append(e)
        rows=[]
        for t in edits:
            if not t['treated']:continue
            ps=controls.get(t['key'],[])
            if not ps:unmatched+=1;continue
            for p in ps:
                rows.append(dict(knight=sq(f),donor=sq(t['s']),treatment=sq(t['t']),placebo=sq(p['t']),mobility_before=len(before),mobility_t=len(before)-1,mobility_p=len(before),t_fen=t['child'].fen(),p_fen=p['child'].fen(),exact_attack_counts=t['counts']==p['counts']))
        out+=rows
    return out,targets,unmatched

def main():
    p=argparse.ArgumentParser();p.add_argument('archive');a=p.parse_args()
    assert hashlib.sha256(open(a.archive,'rb').read()).hexdigest()==SHA
    with zipfile.ZipFile(a.archive) as z:d=json.loads(z.read('R82C_SOURCE_LOCK.json'))
    counts=Counter(); examples=[];roots=[]
    for r in d['positions']:
        b=Board.parse(r['root_fen']);rows,targets,unmatched=scan(b)
        counts.update(roots=1,eligible_knights=targets,unmatched_treatment_edits=unmatched,matched_pairs=len(rows),supported_roots=bool(rows),supported_knights=len({x['knight'] for x in rows}),exact_count_pairs=sum(x['exact_attack_counts'] for x in rows),exact_count_roots=any(x['exact_attack_counts'] for x in rows))
        if rows:
            roots.append(dict(id=r['game_sha256'],pairs=len(rows),exact=sum(x['exact_attack_counts'] for x in rows)))
            if len(examples)<4:examples.append(dict(fen=r['root_fen'],**next((x for x in rows if x['exact_attack_counts']),rows[0])))
    print(json.dumps(dict(counts=dict(counts),roots=roots,examples=examples),indent=2))
if __name__=='__main__':main()
