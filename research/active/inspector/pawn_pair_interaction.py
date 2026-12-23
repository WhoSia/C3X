"""Exploratory concept breadth: doubled pawn versus neighbouring pawn.

Target: Mechanistic features. Learner sentence at stake: doubled pawn cost may
come from a pair interaction rather than a generic pawn value. R82B/C exposed
roots, one case per game. Two own pawns on different ranks; relocate Y between
the file of X and an adjacent file at the same rank, with X present/absent.
Did not change king, turn, stack, number of pawns (except X removal), EP/rights
cleared. Require all four boards valid, no check, no other pawn on X file or
the two Y squares' files (aside from X,Y); Y rank fixed, no promotions.
This isolates additive file-placement effects, NOT structure, passer status,
or diagonal relation. Synthetic worlds, no claim of reachability. Select by
hash before values. Controls: same two adjacent files not X file, both worlds
have no doubling. Mean I, median, sign and 99% bootstrap CI per archive
(>=20 only exploratory), accumulator exactly zero and PSQT <=2; no search.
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

SEED="C3X-pawn-pair-v1"


def cases(root,key):
    pool={"doubled":[],"control":[]}
    for owner in (chess.WHITE,chess.BLACK):
        for x in root.pieces(chess.PAWN,owner):
            for y in root.pieces(chess.PAWN,owner):
                if x==y or chess.square_rank(x)==chess.square_rank(y):
                    continue
                b=P.clean(root,owner)
                p=b.remove_piece_at(y)
                fx=chess.square_file(x)
                other=b.pieces(chess.PAWN,owner)-chess.SquareSet(chess.BB_SQUARES[x])
                if other & chess.BB_FILES[fx]:continue
                r=chess.square_rank(y)
                open_files=[f for f in range(8) if not (other & chess.BB_FILES[f]) and not b.piece_at(chess.square(f,r))]
                for f in open_files:
                    for g in open_files:
                        if abs(f-g)!=1:continue
                        if g==fx:
                            kind="doubled"
                        elif f!=fx and g!=fx and abs(f-fx)==1:
                            kind="control"
                        else:continue
                        pair=[]
                        for z in (f,g):
                            w=b.copy(stack=False);w.set_piece_at(chess.square(z,r),p);pair.append(w)
                        bare=[w.copy(stack=False) for w in pair]
                        for w in bare:w.remove_piece_at(x)
                        if all(P.safe(w) for w in pair+bare):
                            pool[kind].append({"game":key,"stack":(len(root.piece_map())-1)//4,
                                               "owner_moves":True,"real_first":True,"x":chess.square_name(x),
                                               "placements":[chess.square_name(chess.square(z,r)) for z in (f,g)],
                                               "fens":[w.fen() for w in pair+bare]})
    return {k:min(v,key=lambda r:P.digest(SEED,key,k,*r["fens"])) for k,v in pool.items() if v}


def run(net,path,kind):
    data={"doubled":[],"control":[]};n=0
    for key,b in P.roots(path,kind):
        n+=1
        for label,row in cases(b,key).items():
            c=L.Case(net,row)
            require(c.acc==0 and abs(c.psqt)<=2,"LINEAR")
            for i,fen in enumerate(row["fens"][:2]):
                t=T.transform(Board.parse(fen),net.bias,net.w,net.psqt)
                require(t["bucket"]==c.stack and forward(net.stacks[c.stack],t["transform"])["scalar"][2]==int(c.base[i]),"PARITY")
            row["cp"]=c.full;data[label].append(row)
    out={}
    for label,rs in data.items():
        x=np.array([r["cp"] for r in rs]);r={"n":len(rs),"rows":rs,"state":"HOLD" if len(rs)<20 else "EXPLORATORY"}
        if len(rs):
            rng=np.random.default_rng(20261223)
            means=np.array([rng.choice(x,len(x)).mean() for _ in range(5000)])
            r.update(mean_cp=float(x.mean()),median_cp=float(np.median(x)),positive=float(np.mean(x>0)),ci99=np.percentile(means,[.5,99.5]).tolist())
        out[label]=r
    return {"roots":n,"results":out}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("net",type=Path);p.add_argument("b",type=Path);p.add_argument("c",type=Path);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    raw=a.net.read_bytes();require(hashlib.sha256(raw).hexdigest()==NETWORK,"NETWORK_SHA");net=L.Net(raw)
    out={k:run(net,path,k) for k,path in (("b",a.b),("c",a.c))}
    with a.output.open("x") as f:json.dump(out,f)
    print(json.dumps({k:{"roots":v["roots"],"results":{i:{j:w for j,w in r.items() if j!="rows"} for i,r in v["results"].items()}} for k,v in out.items()},indent=2))


if __name__=="__main__":main()
