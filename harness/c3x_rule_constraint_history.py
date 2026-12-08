import json,zipfile,sys,hashlib
from collections import Counter
from c3x_rule_oracle import *
p=sys.argv[1];assert hashlib.sha256(open(p,'rb').read()).hexdigest()=='7e3ddf13a51fcbc064a1536c8d0b648c85e55276c0a8180d0c9d7571ec401103'
j=json.loads(zipfile.ZipFile(p).read('R82C_SOURCE_LOCK.json'))
n=Counter();ex={};seen=set();pawn_seen=set();games=Counter()
for r in j['positions']:
    B=Board.parse(r['initial_fen'])
    for u in r['moves_before_uci']+[None]:
        P=set(pseudo(B));L=set(legal(B));C=checks(B,B.turn);ps=pins(B);mask=evasion_mask(B)
        # Deduplicate by board, side, castling rights, legally relevant en passant.
        fid=' '.join(B.fen().split()[:4])
        if fid not in seen:
            seen.add(fid);n['positions']+=1;n['checked']+=bool(C);n['double_check']+=len(C)>1
            n['pinned_positions']+=bool(ps);n['checked_and_pinned']+=bool(C and ps)
            for m in P:
                f,t,_=m
                if B.b[f].lower()=='k':continue
                actual=m in L;pin=f not in ps or t in ps[f];pred=pin and t in mask
                if is_ep(B,m):
                    n['ep']+=1;n['ep_mismatch']+=pred!=actual
                    if pred!=actual:ex.setdefault('ep',{'fen':B.fen(),'move':uci(m),'pred':pred,'actual':actual})
                    continue
                n['ordinary']+=1;n['checked_ordinary']+=bool(C);n['pin_only_errors']+=pin!=actual;n['composition_errors']+=pred!=actual
                if pin!=actual:
                    ex.setdefault('pin_only',{'fen':B.fen(),'move':uci(m),'pred':pin,'actual':actual,'check':[sq(i) for i in C]})
                if pred!=actual:ex.setdefault('composition',{'fen':B.fen(),'move':uci(m),'pred':pred,'actual':actual})
            for f,piece in enumerate(B.b):
                if piece!=('P' if B.turn==1 else 'p') or not passed(B,f):continue
                t=step(f,0,B.turn);forward={m for m in P if m[0]==f and m[1]%8==f%8};available=bool(forward&L)
                reason='legal' if available else 'own_block' if t is not None and color(B.b[t])==B.turn else 'enemy_block' if t is not None and color(B.b[t])==-B.turn else 'king_safety'
                n['passed_total']+=1;n['passed_'+reason]+=1
                if reason=='king_safety':n['passed_safety_check']+=bool(C);n['passed_safety_pin']+=f in ps
        if u is not None:
            m=parse_move(u);assert m in L;B=push(B,m)
    assert B.fen()==r['root_fen'];assert len(L)==r['legal_count']
print(json.dumps({'counts':dict(n),'examples':ex},indent=2))
