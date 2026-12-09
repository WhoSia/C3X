"""Compare conditional legal action spaces, with root-relative piece identities.
No engine search, draw adjudication, or claim of strategic value.
"""
import argparse, hashlib, json, zipfile
from collections import Counter
from statistics import mean
from harness.c3x_rule_oracle import Board, legal, pseudo, push, parse_move, uci, is_ep, color, sq

HASHES = {'B': '3c412699f4e3b92b834f52a09c3d6e3ffa95253d7e2a4384ad5c966e887ded4d',
          'C': 'bdeaa14c37b9a1ea5f825843c2f1f18890ceebe4d8b26c22d1cd24005bd024a8'}

def identities(b):
    return {i:i for i,p in enumerate(b.b) if p!='.'}

def effect(b, ids, m):
    f,t,p=m
    cap=t-8*b.turn if is_ep(b,m) else t
    victim=ids.get(cap)
    rook=(f+3 if t>f else f-4) if b.b[f].lower()=='k' and abs(t-f)==2 else None
    return (ids[f], b.b[f], t, p, victim, b.b[cap], cap if victim is not None else None,
            ids[rook] if rook is not None else None)

def advance(b, ids, m):
    f,t,p=m; e=effect(b,ids,m); out=ids.copy()
    token=out.pop(f)
    if e[4] is not None:out.pop(e[6])
    out[t]=token
    if e[7] is not None:
        r=f+3 if t>f else f-4; dest=f+1 if t>f else f-1
        out[dest]=out.pop(r)
    child=push(b,m)
    if set(out)!=set(identities(child)) or len(set(out.values()))!=len(out):raise ValueError('identity transport')
    return child,out

def jaccard_distance(a,b):
    return len(a^b)/len(a|b) if a or b else 0.0

def compare(root, pair):
    moves=list(map(parse_move,pair)); legal_root=set(legal(root))
    if len(set(moves))!=2 or not set(moves)<=legal_root:raise ValueError('candidate lock')
    ids=identities(root); a,ia=advance(root,ids,moves[0]); b,ib=advance(root,ids,moves[1])
    ra,rb=set(legal(a)),set(legal(b)); common=sorted(ra&rb)
    # Exclude both first-move actors, including the castling rook, from stationary view.
    changed={i for i in ids if ia.get(i)!=i or ib.get(i)!=i}
    rows=[]; unequal_reply_effect=0
    for m in common:
        if effect(a,ia,m)!=effect(b,ib,m):unequal_reply_effect+=1;continue
        aa,ja=advance(a,ia,m); bb,jb=advance(b,ib,m)
        la,lb=set(legal(aa)),set(legal(bb))
        ea={effect(aa,ja,x) for x in la}; eb={effect(bb,jb,x) for x in lb}
        sa={x for x in ea if x[0] not in changed and x[7] not in changed}
        sb={x for x in eb if x[0] not in changed and x[7] not in changed}
        # Separate occupancy/movement differences from king-safety differences on
        # common ordinary nonking pseudo-legal effects (exclude en passant).
        pa={effect(aa,ja,x) for x in pseudo(aa) if ja[x[0]] not in changed and aa.b[x[0]].lower()!='k' and not is_ep(aa,x)}
        pb={effect(bb,jb,x) for x in pseudo(bb) if jb[x[0]] not in changed and bb.b[x[0]].lower()!='k' and not is_ep(bb,x)}
        safety=(sa^sb)&pa&pb
        # Stationary actor's identity and source square are equal in the two branches.
        # Captures and castling effects retain identity rather than only UCI spelling.
        rows.append(dict(reply=uci(m),uci_distance=jaccard_distance(la,lb),identity_distance=jaccard_distance(ea,eb),stationary_distance=jaccard_distance(sa,sb),stationary_a_only=len(sa-sb),stationary_b_only=len(sb-sa),safety_count=len(safety),safety_a_only=[list(x) for x in sorted(safety&sa,key=repr)],safety_b_only=[list(x) for x in sorted(safety&sb,key=repr)],a_only=[list(x) for x in sorted(sa-sb,key=repr)],b_only=[list(x) for x in sorted(sb-sa,key=repr)]))
    return dict(immediate_equal=ra==rb,immediate_distance=jaccard_distance(ra,rb),common=len(common),unequal_reply_effect=unequal_reply_effect,matched=len(rows),rows=rows)

def load(path,letter):
    if hashlib.sha256(open(path,'rb').read()).hexdigest()!=HASHES[letter]:raise ValueError('archive hash')
    with zipfile.ZipFile(path) as z:
        lock=json.loads(z.read(f'R82{letter}_CANDIDATE_LOCK.json'))['rows']
        act=json.loads(z.read(f'R82{letter}_ACTIVATIONS.json'))['records']
    raw={r['case']:r for r in act}
    if len(raw)!=len(lock) or set(raw)!={r['game_sha256'] for r in lock}:raise ValueError('join')
    out=[]
    for r in lock:
        n=raw[r['game_sha256']]; children=n['children']
        if r['pair']!=n['pair'] or r['pair']!=[c['uci'] for c in children] or r['group']!=n['family'] or r['split']!=n['split']:raise ValueError('lock mismatch')
        a,b=[c.get('activation') for c in children]
        same=a is not None and b is not None and a['meta'][0]==b['meta'][0]
        if same:
            same=any(x!=y for x,y in zip(a['transform'],b['transform'])) and any(x!=y for x,y in zip(a['ac1'],b['ac1']))
        out.append(dict(id=r['game_sha256'],family=r['group'],split=r['split'],fen=r['root_fen'],pair=r['pair'],neural_support=bool(same),**compare(Board.parse(r['root_fen']),r['pair'])))
    return out

def summary(rows):
    matched=[r for r in rows if r['matched']]; replies=[s for r in matched for s in r['rows']]
    def any_nonzero(r,key):return any(x[key]>0 for x in r['rows'])
    return dict(roots=len(rows),families=len({r['family'] for r in rows}),common=sum(r['common'] for r in rows),unequal_reply_effect=sum(r['unequal_reply_effect'] for r in rows),matched=len(replies),no_matched_roots=len(rows)-len(matched),roots_any={k:sum(any_nonzero(r,k) for r in matched) for k in ('uci_distance','identity_distance','stationary_distance')},replies_any={k:sum(s[k]>0 for s in replies) for k in ('uci_distance','identity_distance','stationary_distance')},root_equal_mean={k:mean(mean(s[k] for s in r['rows']) for r in matched) if matched else None for k in ('uci_distance','identity_distance','stationary_distance')},safety_roots=sum(any(s['safety_count'] for s in r['rows']) for r in matched),safety_replies=sum(s['safety_count']>0 for s in replies),safety_actions=sum(s['safety_count'] for s in replies),roots_both_directions=sum(any(s['stationary_a_only'] for s in r['rows']) and any(s['stationary_b_only'] for s in r['rows']) for r in matched))

def self_test():
    for fen,u in [('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1','e1g1'),('k7/8/8/3pP3/4K3/8/8/8 w - d6 0 2','e5d6'),('7k/P7/8/8/8/8/8/7K w - - 0 1','a7a8q')]:
        b=Board.parse(fen);m=parse_move(u);assert m in legal(b);c,ids=advance(b,identities(b),m);assert ids[m[1]]==m[0]
        if u=='e1g1':assert ids[5]==7
        if u=='e5d6':assert 35 not in ids.values()
        if u=='a7a8q':assert c.b[56]=='Q'
    b=Board.parse('4k3/8/8/8/8/8/8/1N2K3 w - - 0 1');a=compare(b,['b1a3','b1c3']);z=compare(b,['b1c3','b1a3']);assert a['matched']==z['matched'];assert all(x['stationary_distance']==y['stationary_distance'] and x['stationary_a_only']==y['stationary_b_only'] for x,y in zip(a['rows'],z['rows']))

def main():
    p=argparse.ArgumentParser();p.add_argument('internal');p.add_argument('external');a=p.parse_args();self_test()
    rows=load(a.internal,'B')+load(a.external,'C');out={}
    for split in ('train','test','external_test'):
        rs=[r for r in rows if r['split']==split];eq=[r for r in rs if r['immediate_equal']];ne=[r for r in eq if r['neural_support']]
        out[split]=dict(all=summary(rs),equal=summary(eq),equal_neural=summary(ne))
    print(json.dumps(dict(summary=out,rows=rows),separators=(',',':')))
if __name__=='__main__':main()
