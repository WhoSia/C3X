"""Freeze strict relocation pairs before static engine contact; no outcome selection."""
import argparse, hashlib, json, zipfile
from collections import Counter
from c3x_relocation_support import SHA, scan
from c3x_rule_oracle import Board, legal, idx, attackers, checks

SCHEMA='c3x-relocation-lock-v1'

def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
def digest(x):return hashlib.sha256(canonical(x)).hexdigest()

def audit(b,row):
    t,p=[Board.parse(row[k]) for k in ('t_fen','p_fen')];n=idx(row['knight']);s=idx(row['donor']);u=idx(row['treatment']);v=idx(row['placebo'])
    for child,d in ((t,u),(p,v)):
        expected=list(b.b);expected[d]=expected[s];expected[s]='.'
        if (''.join(expected)!=child.b or child.turn!=b.turn or child.rights!=b.rights or child.ep is not None or any(checks(child,c) for c in (1,-1))):raise ValueError('edit contract')
    lt,lp=set(legal(t)),set(legal(p));lt_n={m for m in lt if m[0]==n};lp_n={m for m in lp if m[0]==n}
    if lt_n!=lp_n-{(n,u,'')} or len(lp_n)!=row['mobility_before']:raise ValueError('legal target set')
    # This measures residual changes, not an outcome or a selection criterion.
    other_t={m for m in lt if m[0] not in (n,u)};other_p={m for m in lp if m[0] not in (n,v)}
    attack_diff=sum(len(attackers(t.b,q,c)^attackers(p.b,q,c)) for q in range(64) for c in (1,-1))
    return dict(other_legal_symmetric_difference=len(other_t^other_p),attack_edge_symmetric_difference=attack_diff)

def build(path):
    with open(path,'rb') as f:
        if hashlib.sha256(f.read()).hexdigest()!=SHA:raise ValueError('source hash')
    with zipfile.ZipFile(path) as z:source=json.loads(z.read('R82C_SOURCE_LOCK.json'))
    roots=[];eligible=[];counts=Counter()
    for r in source['positions']:
        b=Board.parse(r['root_fen']);rows,nt,unmatched=scan(b);counts.update(roots=1,eligible_knights=nt,unmatched_treatments=unmatched,all_matched=len(rows))
        strict=[]
        for row in rows:
            if not row['exact_attack_counts']:continue
            identity=dict(game=r['game_sha256'],root_fen=r['root_fen'],**row)
            strict.append(dict(id=digest(identity),family=r['group'],**identity,collateral=audit(b,row)))
        strict.sort(key=lambda x:x['id']);eligible+=strict
        if strict:roots.append(strict[0])
    if len({r['id'] for r in eligible})!=len(eligible):raise ValueError('duplicate pair')
    roots.sort(key=lambda x:x['id']);eligible.sort(key=lambda x:x['id'])
    # One per supported root, not one per independent game family.
    return dict(schema=SCHEMA,source_sha256=SHA,selection='lexicographically smallest SHA256 per supported root; strict attack counts; outcome blind',classical_gate_cp=150,counts=dict(counts),eligible=eligible,selected=roots)

def main():
    p=argparse.ArgumentParser();p.add_argument('archive');a=p.parse_args();print(canonical(build(a.archive)).decode())
if __name__=='__main__':main()
