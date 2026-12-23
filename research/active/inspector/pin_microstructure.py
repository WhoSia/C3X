"""Exploratory SF16 pin microstructure screen, preregistered 2026-12-23.

Target: Mechanistic features. Learner sentence at stake: two geometrically
absolute pins need not suppress the same legal options or have the same NNUE
response. No position-specific advice, causal pin price or fresh confirmation.

Inputs: exact NETWORK, sealed R82B/C roots (exposed), one distinct game per
root. Keep the victim, king, all other pieces and side-to-move fixed; relocate
one opposing slider to three equal-distance squares that geometrically attack
the victim. One pins it to its king, two do not. Select without values by
stable SHA; all three boards valid, neither side in check, no EP/rights.
Synthetic valid boards are not claimed reachable. Victim side to move; measure
legal victim mobility and owner-view raw PSQT and positional separately.
Compare pin minus unpinned mean and unpinned-minus-unpinned placebo; report
by victim type, ray, and legal moves lost, per archive, no pooling across
cohorts. This controls attacker identity and range, NOT all square effects.
At least 20 roots per archive for descriptive comparison; no claim otherwise.
No tuning, no search. Network hashes and independent forward parity required.
"""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

import chess
import numpy as np

import loose_units as L
import nnue_transformer as T
from harness.c3x_rule_oracle import Board
from inspector import NETWORK, require
from nnue_stacks import forward

SEED = "C3X-pin-microstructure-v1"
ARCHIVES = {
    "b": "3c412699f4e3b92b834f52a09c3d6e3ffa95253d7e2a4384ad5c966e887ded4d",
    "c": "bdeaa14c37b9a1ea5f825843c2f1f18890ceebe4d8b26c22d1cd24005bd024a8",
}


def digest(*values):
    return hashlib.sha256("|".join(map(str, values)).encode()).hexdigest()


def clean(b, owner):
    b = b.copy(stack=False)
    b.turn = owner
    b.castling_rights = 0
    b.ep_square = None
    return b


def safe(b):
    return b.is_valid() and not b.is_check()


def options(b, victim):
    return sum(m.from_square == victim for m in b.legal_moves)


def variants(root, key):
    """Find an outcome-blind, matched attacker range triple or abstain."""
    tasks = []
    for victim, p in root.piece_map().items():
        if p.piece_type in (chess.KING, chess.PAWN):
            continue
        for origin, a in root.piece_map().items():
            if a.color == p.color or a.piece_type not in (chess.BISHOP, chess.ROOK, chess.QUEEN):
                continue
            tasks.append((victim, origin))
    for victim, origin in sorted(tasks, key=lambda x: digest(SEED, key, *x)):
        owner = root.color_at(victim)
        b = clean(root, owner)
        attacker = b.remove_piece_at(origin)
        pool = {}
        for to in chess.SQUARES:
            if b.piece_at(to):
                continue
            b.set_piece_at(to, attacker)
            if safe(b) and victim in b.attacks(to):
                distance = chess.square_distance(to, victim)
                pinned = b.is_pinned(owner, victim) and bool(b.pin(owner, victim) & chess.SquareSet(chess.BB_SQUARES[to]))
                # Reject pins by other sliders: controls must be truly unpinned.
                if pinned or not b.is_pinned(owner, victim):
                    pool.setdefault(distance, [[], []])[int(pinned)].append(to)
            b.remove_piece_at(to)
        for distance, (free, pins) in sorted(pool.items(), key=lambda x: digest(SEED,key,victim,origin,x[0])):
            if len(free) < 2 or not pins:
                continue
            pin = min(pins, key=lambda x: digest(SEED,key,"p",x))
            free = sorted(free, key=lambda x: digest(SEED,key,"f",x))[:2]
            boards = []
            for to in [pin, *free]:
                w = b.copy(stack=False)
                w.set_piece_at(to, attacker)
                boards.append(w)
            ray = "diagonal" if chess.square_file(pin) != chess.square_file(victim) and chess.square_rank(pin) != chess.square_rank(victim) else "orthogonal"
            return {"victim": chess.piece_name(root.piece_type_at(victim)), "attacker": chess.piece_name(attacker.piece_type),
                    "ray": ray, "distance": distance, "victim_square": chess.square_name(victim),
                    "attacker_squares": [chess.square_name(s) for s in [pin,*free]],
                    "mobility": [options(w,victim) for w in boards], "fens": [w.fen() for w in boards]}
    return None


def roots(path, kind):
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == ARCHIVES[kind], "ARCHIVE_SHA")
    with zipfile.ZipFile(path) as z:
        rows = json.loads(z.read(f"R82{kind.upper()}_CANDIDATE_LOCK.json"))["rows"]
    seen = set()
    for row in rows:
        key = row["game_sha256"]
        if key in seen:
            continue
        seen.add(key)
        b = chess.Board(row["initial_fen"])
        for move in row["moves_before_uci"]:
            b.push_uci(move)
        yield key,b


def value(net, fen):
    t = T.transform(Board.parse(fen),net.bias,net.w,net.psqt)
    x = np.asarray(t["transform"],dtype=np.int64)[None,:]
    stack = t["bucket"]
    fc0 = net.fc0(x,stack)
    raw = int(net.tail(fc0,stack)[0])
    require(raw == forward(net.stacks[stack],t["transform"])["scalar"][2], "TAIL_PARITY")
    return raw, t["psqt"]


def describe(rows):
    if not rows:
        return {"n":0}
    delta = np.array([r["delta"] for r in rows])
    placebo = np.array([r["placebo"] for r in rows])
    return {"n":len(rows),"mean_raw":delta.mean(0).tolist(),"median_raw":np.median(delta,axis=0).tolist(),
            "mean_absolute_raw":np.abs(delta).mean(0).tolist(),
            "placebo_mean_absolute_raw":np.abs(placebo).mean(0).tolist(),
            "mobility_loss_mean":float(np.mean([r["mobility_loss"] for r in rows]))}


def run(net, path, kind):
    rows, n = [], 0
    for key, root in roots(path,kind):
        n += 1
        r = variants(root,key)
        if r is None:
            continue
        v = np.asarray([value(net,f) for f in r["fens"]],float)
        r.update(game=key, values=v.tolist(), delta=(v[0]-(v[1]+v[2])/2).tolist(),
                 placebo=(v[1]-v[2]).tolist(), mobility_loss=(r["mobility"][1]+r["mobility"][2])/2-r["mobility"][0])
        rows.append(r)
    groups = {"all":describe(rows)}
    for field in ("victim","ray","attacker"):
        for val in sorted({r[field] for r in rows}):
            groups[field+":"+val] = describe([r for r in rows if r[field]==val])
    for label, predicate in (("immobile",lambda r:r["mobility"][0]==0),("mobile",lambda r:r["mobility"][0]>0)):
        groups[label] = describe([r for r in rows if predicate(r)])
    return {"roots":n,"status":"EXPLORATORY" if len(rows)>=20 else "HOLD_SUPPORT","groups":groups,"rows":rows}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("net",type=Path); p.add_argument("b",type=Path); p.add_argument("c",type=Path)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    raw=a.net.read_bytes(); require(hashlib.sha256(raw).hexdigest()==NETWORK,"NETWORK_SHA")
    net=L.Net(raw)
    out={k:run(net,path,k) for k,path in (("b",a.b),("c",a.c))}
    with a.output.open("x") as f: json.dump(out,f)
    print(json.dumps({k:{i:v for i,v in o.items() if i!="rows"} for k,o in out.items()},indent=2))


if __name__=="__main__":
    main()
