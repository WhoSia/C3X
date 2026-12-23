"""Exploratory relative-pin interaction, preregistered 2026-12-23.

Target: Circuits. Learner sentence at stake: a pinned piece shielding a queen
may have a distinct neural interaction from an absolute king pin. Compare a
slider attacking a non-king, non-queen victim with and without a queen behind
it, against the same attack distance off the queen's ray, using four valid
boards. Keep king coordinates fixed, bucket of the full board fixed. The
four-world difference cancels additive queen/slider terms, not arbitrary
nonlinear geometry. One case per distinct exposed R82B/C game, outcome-blind
SHA ranking; >=20 per archive for descriptive comparisons. No causal pin unit
claim; compare held-out-in-code B-ranked top 32 with C (both historically
exposed). Require exact pinned hashes, zero accumulator interaction, PSQT <=2,
tail parity against independent forward; report signed effects and sum of
absolute single-unit effects (not an additive decomposition). No search.
"""
import argparse
import hashlib
import json
from pathlib import Path

import chess
import numpy as np

import loose_units as L
import pin_microstructure as P
import nnue_transformer as T
from harness.c3x_rule_oracle import Board
from inspector import NETWORK, require
from nnue_stacks import forward

SEED="C3X-relative-pin-v1"


def between(a,b,c):
    return bool(chess.between(a,c) & chess.BB_SQUARES[b])


def cases(root,key):
    tasks=[]
    for victim,p in root.piece_map().items():
        if p.piece_type not in (chess.PAWN,chess.KNIGHT,chess.BISHOP,chess.ROOK):
            continue
        for queen in root.pieces(chess.QUEEN,p.color):
            if chess.between(victim,queen) & root.occupied:
                continue  # another blocker would make the alleged pin false
            for origin,a in root.piece_map().items():
                if a.color!=p.color and a.piece_type in (chess.ROOK,chess.BISHOP,chess.QUEEN):
                    tasks.append((victim,queen,origin))
    for victim,queen,origin in sorted(tasks,key=lambda x:P.digest(SEED,key,*x)):
        owner=root.color_at(victim)
        b=P.clean(root,owner)
        attacker=b.remove_piece_at(origin)
        pool={}
        for to in chess.SQUARES:
            if b.piece_at(to):
                continue
            b.set_piece_at(to,attacker)
            if P.safe(b) and victim in b.attacks(to) and not b.is_pinned(owner,victim):
                aligned=between(to,victim,queen)
                bare=b.copy(stack=False)
                bare.remove_piece_at(queen)
                if P.safe(bare):
                    dist=chess.square_distance(to,victim)
                    pool.setdefault(dist,[[],[]])[int(aligned)].append(to)
            b.remove_piece_at(to)
        for dist,(free,pins) in sorted(pool.items(),key=lambda x:P.digest(SEED,key,x[0])):
            if not free or not pins:
                continue
            u=min(free,key=lambda x:P.digest(SEED,key,"free",x))
            v=min(pins,key=lambda x:P.digest(SEED,key,"pin",x))
            pair=[]
            for to in (u,v):
                w=b.copy(stack=False);w.set_piece_at(to,attacker);pair.append(w)
            bare=[w.copy(stack=False) for w in pair]
            for w in bare:w.remove_piece_at(queen)
            return {"game":key,"owner_moves":True,"real_first":True,
                    "stack":(len(root.piece_map())-1)//4,"victim":chess.piece_name(root.piece_type_at(victim)),
                    "attacker":chess.piece_name(attacker.piece_type),"victim_square":chess.square_name(victim),
                    "queen_square":chess.square_name(queen),"attacker_squares":[chess.square_name(u),chess.square_name(v)],
                    "fens":[w.fen() for w in pair+bare]}
    return None


def run(net,path,kind):
    n=0;rows=[]; effects=[]; all_cases=[]
    for key,root in P.roots(path,kind):
        n+=1
        row=cases(root,key)
        if row is None:continue
        c=L.Case(net,row)
        require(c.acc==0 and abs(c.psqt)<=2,"LINEAR_INTERACTION")
        # Full-board stack parity; bare worlds deliberately keep that stack.
        for i,fen in enumerate(row["fens"][:2]):
            t=T.transform(Board.parse(fen),net.bias,net.w,net.psqt)
            require(t["bucket"]==c.stack and forward(net.stacks[c.stack],t["transform"])["scalar"][2]==int(c.base[i]),"PARITY")
        e=c.alone()
        row.update(cp=c.full,psqt=c.psqt,abs_single_sum=float(np.abs(e).sum()))
        rows.append(row); effects.append(e); all_cases.append(c)
    return n,rows,np.array(effects),all_cases


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("net",type=Path);p.add_argument("b",type=Path);p.add_argument("c",type=Path)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    raw=a.net.read_bytes();require(hashlib.sha256(raw).hexdigest()==NETWORK,"NETWORK_SHA")
    net=L.Net(raw);data={k:run(net,path,k) for k,path in (("b",a.b),("c",a.c))}
    out={}
    for k,(n,rows,e,_) in data.items():
        cp=np.array([r["cp"] for r in rows])
        out[k]={"roots":n,"n":len(rows),"status":"EXPLORATORY" if len(rows)>=20 else "HOLD_SUPPORT",
                "mean_cp":float(cp.mean()) if len(cp) else None,"median_cp":float(np.median(cp)) if len(cp) else None,
                "mean_abs_cp":float(np.abs(cp).mean()) if len(cp) else None,"rows":rows}
    if all(v["n"]>=20 for v in out.values()):
        top=np.argsort(-data["b"][2].mean(0),kind="stable")[:32]
        cs=data["c"][3];dose=np.mean([np.abs(c.inter) for c in cs],axis=0)
        rng=np.random.default_rng(20261223)
        groups=[top]+[L.matched(top,dose,rng) for _ in range(200)]
        removed=np.mean([c.full-c.without(groups) for c in cs],axis=0)
        out["transfer"]={"top32":top.tolist(),"removed_cp":float(removed[0]),
                         "matched_95_cp":float(np.percentile(removed[1:],95)),"matched_mean_cp":float(removed[1:].mean())}
    with a.output.open("x") as f:json.dump(out,f)
    print(json.dumps({k:{i:v for i,v in x.items() if i!="rows"} for k,x in out.items()},indent=2))


if __name__=="__main__":main()
