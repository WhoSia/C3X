"""Independent geometry/identity audit for archived microstructure receipts.

Does not import selectors or NNUE code; no scientific promotion. Run against
both original and corrected data, retaining invalid rows and error categories.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

import chess


def board(fen):
    b=chess.Board(fen)
    if not b.is_valid() or b.is_check() or b.castling_rights or b.ep_square is not None:
        raise ValueError("invalid-world")
    return b


def ray(a,m,z,b):
    return bool(chess.between(a,z)&chess.BB_SQUARES[m]) and (chess.between(a,z)&b.occupied)==chess.BB_SQUARES[m]


def moves_only(boards,from_squares):
    maps=[]
    for b,s in zip(boards,from_squares):
        m=b.piece_map();p=m.pop(s)
        maps.append((m,p,b.turn))
    return all(m==maps[0] for m in maps)


def pin(row):
    bs=list(map(board,row["fens"]));t=chess.parse_square(row["victim_square"]);a=list(map(chess.parse_square,row["attacker_squares"]))
    if not moves_only(bs,a):raise ValueError("unmatched-board")
    if len({chess.square_distance(s,t) for s in a})!=1:raise ValueError("range")
    for i,(b,s) in enumerate(zip(bs,a)):
        if t not in b.attacks(s):raise ValueError("not-attacked")
        if b.is_pinned(b.turn,t)!=(i==0):raise ValueError("pin-state")
        if i==0 and not ray(s,t,b.king(b.turn),b):raise ValueError("not-sole-blocker")
        if row["mobility"][i]!=sum(m.from_square==t for m in b.legal_moves):raise ValueError("mobility")


def four(row,kind):
    bs=list(map(board,row["fens"]))
    target=chess.parse_square(row["queen_square"] if kind=="relative" else row["x"])
    a=list(map(chess.parse_square,row["attacker_squares"] if kind=="relative" else row["placements"]))
    if not moves_only(bs[:2],a) or not moves_only(bs[2:],a):raise ValueError("unmatched-board")
    for b,c in zip(bs[:2],bs[2:]):
        m=b.piece_map();m.pop(target)
        if m!=c.piece_map() or b.turn!=c.turn:raise ValueError("unexpected-removal")
    if kind=="relative":
        t=chess.parse_square(row["victim_square"])
        if len({chess.square_distance(s,t) for s in a})!=1:raise ValueError("range")
        if ray(a[0],t,target,bs[0]) or not ray(a[1],t,target,bs[1]):raise ValueError("relative-ray")
        for b,s in zip(bs[:2],a):
            if t not in b.attacks(s) or b.is_pinned(b.turn,t):raise ValueError("relative-attack")
    else:
        if abs(chess.square_file(a[0])-chess.square_file(a[1]))!=1 or chess.square_rank(a[0])!=chess.square_rank(a[1]):raise ValueError("pawn-relocation")
        if chess.square_file(a[0])==chess.square_file(target):raise ValueError("control-doubled")
        if (chess.square_file(a[1])==chess.square_file(target))!=(kind=="doubled"):raise ValueError("wrong-arm")


def audit(data,kind):
    out={}
    for k,v in data.items():
        if k=="transfer":continue
        groups=v["results"] if kind=="pawn" else {kind:v}
        for label,g in groups.items():
            count=Counter()
            for row in g["rows"]:
                try:
                    if kind=="absolute":pin(row)
                    else:four(row,label)
                    count["pass"]+=1
                except (ValueError,KeyError) as e:count[str(e)]+=1
            out[k+":"+label]=dict(count)
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("kind",choices=["absolute","relative","pawn"]);p.add_argument("file",type=Path)
    a=p.parse_args();print(json.dumps(audit(json.loads(a.file.read_text()),a.kind),indent=2))


if __name__=="__main__":main()
