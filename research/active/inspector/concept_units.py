"""Do the units that carry "defended" also carry other concepts?

Preregistered 2026-12-23 (Claude) before any evaluation on these positions.
Target: Mechanistic features. Learner sentences at stake: "an enemy pawn that
attacks your knight costs you about x", "the pawn in front of your king is
worth more while the enemy queen is there", each as an effect of that one
change in the same position; and whether the network has a part of its own for
loose pieces or one general part for piece relations.

LOOSE_DEFENDER_20261223 found 32 of 1536 products that carry 56% of the net
price of a defender. Here the same measurement is made for a panel. Each case
has four boards, X present or absent times good or bad placement of Y, kings
fixed, layer stack of the full board, and
    I = [E(X, good) - E(X, bad)] - [E(no X, good) - E(no X, bad)]
from the owner's view, so that the interaction in the accumulators is zero:
  DEFENCE  X a piece attacked by the enemy, Y its only defender, which makes a
           quiet move: the ATTACKED cases of loose_units.py
  KNIGHT   X a knight; Y an enemy pawn on two squares of one file, one step
           apart; good: it does not attack the knight, bad: it does
  SHIELD   X the enemy queen; Y a pawn of the owner on its second or third
           rank, at most one file from the own king, which stands on its first
           rank; good: second rank, bad: third
  WING     the same with a pawn at least three files from the own king:
           control for SHIELD
  BLOCK    X a pawn; Y an own knight, bishop, rook or queen making a quiet move;
           good: the square before the pawn is empty, bad: Y stands on it
The real position is one of the two placements. All boards valid, mover not in
check. One case per kind and position, chosen by hash.

Data: rozim/ChessData aaadf90e, PgnMentor, never read by a concept study.
Cohort 1 (ranking) Karpov, Beliavsky, Adams, Anand. Cohort 2 (judging) Kasparov,
Ivanchuk, Shirov, Topalov, without games of cohort 1. One position per game as
in loose_units.py, own seed, first 6000 games each.

Gates (failure -> HOLD): network SHA-256; evaluation equal to the audited one
on 200 boards; accumulator interaction 0, piece-square part at most 2 raw.
Support 200 cases per cohort, else HOLD for that concept.

Price per concept: mean I with equal weight for real-good and real-bad cases,
99% interval as in loose_units.py. SHOWN: low end > 0 and mean >= 2 cp in both
cohorts. SHIELD also needs SHIELD minus WING with low end > 0 in both, else it
is a queen-and-pawn effect, not a king effect, and is called NOT_SHOWN.

Units: DEFENCE uses the 32 units of the earlier study, recomputed from its
cohort-1 rows (file SHA-256 below), not chosen again. Every other concept takes
its own first 32 from cohort 1. For set A on concept B, cohort 2:
  removed(A, B) = share of B's price lost when the interaction of A is removed
  matched(A, B) = 95th percentile of the same for 200 sets with equal dose in B
DEFENCE units on a shown concept B:
  GENERAL   removed(DEFENCE, B) > matched and >= half of removed(B, B)
  SPECIFIC  removed(DEFENCE, B) <= matched
  PARTLY    otherwise.
Overall, over shown concepts other than DEFENCE and WING (none shown: HOLD):
all SPECIFIC -> OWN_PART; at least half GENERAL -> GENERAL_PART; else MIXED.
Reported: the whole matrix, overlap of the sets, replication of DEFENCE.
Scope: static network; averages; removal of an interaction at one layer.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

import loose_units as L
import nnue_transformer as T
from harness.c3x_rule_oracle import Board
from inspector import NETWORK, require
from nnue_stacks import forward

SEED, TOP = "C3X-concept-units-20261223", 32
ROWS = "c889b6550b805358698e72464332f72910280a77b515e7385d8fd8bd2b65ee8a"
COHORTS = {"1": ("Karpov", "Beliavsky", "Adams", "Anand"), "2": ("Kasparov", "Ivanchuk", "Shirov", "Topalov")}
PANEL = ("DEFENCE", "KNIGHT", "SHIELD", "WING", "BLOCK")


def ok(b):
    return b.is_valid() and not b.is_check()


def placements(base):
    """{kind: [(square of Y, other square of Y, square of X, real is good)]}."""
    import chess
    out = {k: [] for k in PANEL[1:]}
    for d, piece in base.piece_map().items():
        c, up = piece.color, 8 if piece.color else -8
        rank = chess.square_rank(d) if c else 7 - chess.square_rank(d)
        if piece.piece_type == chess.PAWN:
            for to in (d + up, d - up):
                r = chess.square_rank(to) if c else 7 - chess.square_rank(to)
                if not 1 <= r <= 6 or base.piece_at(to):
                    continue
                hits = [chess.BB_PAWN_ATTACKS[c][s] for s in (d, to)]
                for n in base.pieces(chess.KNIGHT, not c):
                    now, then = (bool(h & chess.BB_SQUARES[n]) for h in hits)
                    if now != then:
                        out["KNIGHT"].append((d, to, n, not now))
                queens = list(base.pieces(chess.QUEEN, not c))
                if {rank, r} == {1, 2} and len(queens) == 1:
                    k = base.king(c)
                    kr = chess.square_rank(k) if c else 7 - chess.square_rank(k)
                    away = abs(chess.square_file(k) - chess.square_file(d))
                    if kr <= 1 and away >= 3:
                        out["WING"].append((d, to, queens[0], rank == 1))
                    elif kr == 0 and away <= 1:
                        out["SHIELD"].append((d, to, queens[0], rank == 1))
        elif piece.piece_type != chess.KING:
            fronts = {p + up: p for p in base.pieces(chess.PAWN, c)}
            for to in base.attacks(d) - chess.SquareSet(base.occupied):
                if d in fronts and to not in fronts:
                    out["BLOCK"].append((d, to, fronts[d], False))
                if to in fronts and d not in fronts:
                    out["BLOCK"].append((d, to, fronts[to], True))
    return out


def cases(board, key):
    import chess
    base = chess.Board(board.fen())
    base.castling_rights, base.ep_square = 0, None
    if not ok(base):
        return {}
    out = {}
    first = L.worlds(board, key).get("ATTACKED")
    if first:
        out["DEFENCE"] = {**first, "kind": "DEFENCE"}
    for kind, found in placements(base).items():
        for d, to, x, good in sorted(found, key=lambda t: L.sha(SEED, key, kind, *t)):
            other = base.copy(stack=False)
            other.remove_piece_at(d); other.set_piece_at(to, base.piece_at(d))
            pair = [base.copy(stack=False), other] if good else [other, base.copy(stack=False)]
            bare = [b.copy(stack=False) for b in pair]
            for b in bare:
                b.remove_piece_at(x)
            if all(map(ok, pair + bare)):
                # Owner: of X, except for the queen, whose victim is the owner.
                owner = base.color_at(x) if kind in ("KNIGHT", "BLOCK") else not base.color_at(x)
                out[kind] = {"game": key[:16], "kind": kind, "real_first": good, "piece": base.piece_at(x).symbol().upper(), "owner_moves": owner == base.turn,
                             "stack": (len(base.piece_map()) - 1) // 4, "fens": [b.fen() for b in (*pair, *bare)]}
                break
    return out


firsts = lambda cs: [c.info["real_first"] for c in cs]


def prices(data, draws=L.DRAWS):
    out = {}
    for kind in PANEL:
        rows, boots = {}, {}
        for c in data:
            cs = data[c][kind]
            if len(cs) < L.LEAST or len(set(firsts(cs))) < 2:
                rows = None
                break
            v, f = [x.full for x in cs], firsts(cs)
            boots[c] = L.draws_of(v, f, draws, PANEL.index(kind))
            rows[c] = {**L.summary(L.balanced(v, f), boots[c]), "cases": len(v), "when_real_good": float(np.mean([a for a, b in zip(v, f) if b])), "when_real_bad": float(np.mean([a for a, b in zip(v, f) if not b]))}
        status = "HOLD" if rows is None else "SHOWN" if all(r["low"] > 0 and r["cp"] >= 2 for r in rows.values()) else "NOT_SHOWN"
        out[kind] = {"status": status, "cohorts": rows, "boots": boots}
    s, w = out["SHIELD"], out["WING"]
    if s["status"] == "SHOWN":
        if w["status"] == "HOLD":
            s["status"] = "HOLD"
        else:
            s["minus_wing"] = {c: L.summary(s["cohorts"][c]["cp"] - w["cohorts"][c]["cp"], s["boots"][c] - w["boots"][c]) for c in data}
            if any(e["low"] <= 0 for e in s["minus_wing"].values()):
                s["status"] = "NOT_SHOWN"
    for x in out.values():
        del x["boots"]
    return out


def top(cs, k=TOP):
    return np.argsort(-L.balanced(np.array([c.alone() for c in cs]), firsts(cs)), kind="stable")[:k]


def matrix(sets, test, controls=200):
    """{A: {B: {removed, matched_95}}} on the judging cohort."""
    out = {a: {} for a in sets}
    for b, cs in test.items():
        whole, f = L.balanced([c.full for c in cs], firsts(cs)), firsts(cs)
        dose, rng = np.mean([np.abs(c.inter) for c in cs], axis=0), np.random.default_rng(2)
        share = lambda group: 1 - L.balanced(np.array([c.without(group) for c in cs]), f) / whole
        for a, s in sets.items():
            fake = share([L.matched(s, dose, rng) for _ in range(controls)])
            out[a][b] = {"removed": float(share([s])[0]), "matched_95": float(np.percentile(fake, 95)), "matched_mean": float(fake.mean())}
    return out


def verdict(price, table):
    shown = [b for b in PANEL if b not in ("DEFENCE", "WING") and price[b]["status"] == "SHOWN"]
    labels = {}
    for b in shown:
        d, own = table["DEFENCE"][b], table[b][b]
        labels[b] = "SPECIFIC" if d["removed"] <= d["matched_95"] else "GENERAL" if d["removed"] >= own["removed"] / 2 else "PARTLY"
    general = sum(v == "GENERAL" for v in labels.values())
    return labels, "HOLD" if not shown else "OWN_PART" if set(labels.values()) == {"SPECIFIC"} else "GENERAL_PART" if 2 * general >= len(shown) else "MIXED"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", type=Path)
    p.add_argument("net", type=Path)
    p.add_argument("rows", type=Path, help="result of loose_units.py")
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    import chess
    import chess.pgn
    raw, old = a.net.read_bytes(), a.rows.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == NETWORK, "NETWORK_SHA")
    require(hashlib.sha256(old).hexdigest() == ROWS, "ROWS_SHA")
    net, seen, data = L.Net(raw), set(), {}
    defence = top([L.Case(net, x) for x in json.loads(old)["rows"] if x["cohort"] == "1" and x["kind"] == "ATTACKED"])
    for cohort, names in COHORTS.items():
        games = {}
        for name in names:
            with (a.source / f"{name}.pgn").open(encoding="latin-1") as f:
                while (g := chess.pgn.read_game(f)) is not None:
                    moves = [m.uci() for m in g.mainline_moves()]
                    if not g.errors and "FEN" not in g.headers and len(moves) >= 40 and " ".join(moves) not in seen:
                        games[" ".join(moves)] = moves
        seen |= set(games)
        data[cohort] = {k: [] for k in PANEL}
        for h, moves in sorted((L.sha(SEED, t), m) for t, m in games.items())[:L.GAMES]:
            board = chess.Board()
            for m in moves[:16 + h % (len(moves) - 16)]:
                board.push_uci(m)
            for kind, case in cases(board, f"{h:064x}").items():
                data[cohort][kind].append(L.Case(net, case))
        print(cohort, {k: len(v) for k, v in data[cohort].items()}, flush=True)
    flat = [c for kinds in data.values() for cs in kinds.values() for c in cs]
    sample = flat[:: max(1, len(flat) // 200)][:200]
    wrong = 0
    for c in sample:
        b = Board.parse(c.info["fens"][0])
        t = T.transform(b, net.bias, net.w, net.psqt)
        wrong += t["bucket"] != c.info["stack"] or forward(net.stacks[t["bucket"]], t["transform"])["scalar"][2] != int(c.base[0])
    gates = {"evaluation": {"checked": len(sample), "wrong": wrong, "pass": len(sample) == 200 and not wrong},
             "linear": {"accumulator": max(c.acc for c in flat), "psqt": max(abs(c.psqt) for c in flat)}}
    gates["linear"]["pass"] = gates["linear"]["accumulator"] == 0 and gates["linear"]["psqt"] <= 2
    price = prices(data)
    usable = [k for k in PANEL if price[k]["status"] != "HOLD"]
    sets = {"DEFENCE": defence, **{k: top(data["1"][k]) for k in usable if k != "DEFENCE"}}
    table = matrix(sets, {k: data["2"][k] for k in usable})
    labels, overall = verdict(price, table)
    result = {"schema": "c3x-concept-units-v1", "gates": gates, "status": overall if all(g["pass"] for g in gates.values()) else "HOLD", "defence_units_on": labels, "price": price, "matrix": table,
              "overlap": {x: {y: len(set(sets[x]) & set(sets[y])) for y in sets} for x in sets}, "defence_chosen_again": len(set(defence) & set(top(data["1"]["DEFENCE"]))), "sets": {k: [int(u) for u in v] for k, v in sets.items()}}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": [{**c.info, "cohort": k, "I": c.full} for k, kinds in data.items() for cs in kinds.values() for c in cs]}, f)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
