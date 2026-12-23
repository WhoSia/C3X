"""What do a doubled and a neighbouring pawn cost or bring when only the file changes?

Preregistered 2026-12-24 (Claude) before any evaluation on these positions.
Target: Mechanistic features. Learner sentences at stake: "two pawns on one
file are worth about d cp less than on separate files" and "a pawn with a
neighbour on the next file is worth about n cp more than an isolated one".

CONCEPT_PRICES_20261223 priced doubled pawns at -22 and isolated pawns at -16
to -17 cp by comparing different positions; for defenders such a comparison was
ten times too high. PAWN_PAIR_INTERACTION_20261223 (GPT) moved one pawn and found
+36, but +18 to +21 in a control taken from other pawns. Here pawns, ranks and
all other pieces are the same in every arm.

Case: own pawns X and Y on different ranks. Y stands, at its own rank, on the
file of X (0), the next file (1), two files away (2) or three (3), all on one
side of X. No other own pawn on these files nor on the file on X's other side.
The other squares are empty and all eight boards (with and without X) valid,
the mover not in check. In the real position Y is on place 0, 1 or 2.
V(k) = value of X (evaluation with X minus without), owner's view, layer stack
of the full board. What Y is worth on each file cancels.
  DOUBLED    V(2) - V(0)
  NEIGHBOUR  V(1) - V(2)
  FAR        V(2) - V(3), control: no relation in either place

Games: rozim/ChessData aaadf90e, read by no earlier study. Cohort 1
Britbase without its mega files; cohort 2 ChessNostalgia.com/1941-1960.pgn
without games of cohort 1. Standard start, no errors, >= 40 plies. Per game up
to twelve plies >= 16 by hash, the first with a case; one case per game by hash.

Estimate: mean over the three real places of Y with equal weight, so that a
preference for real positions cancels as far as it can; 99% interval, 5000 game
draws within each place.
Gates (failure -> HOLD): network SHA-256; 200 boards equal to the audited
evaluation; interaction 0 in the accumulators and <= 2 raw units in the
piece-square part; >= 50 cases per place and cohort.
  SHOWN       in both cohorts low end > 0, mean >= 5 cp, and the difference to
              FAR on the same cases has low end > 0
  NEGLIGIBLE  in both cohorts high end < 5 cp
  else NOT_SHOWN
Use fixed in advance: a SHOWN price replaces the correlation of the screen when
the size is told; for NEGLIGIBLE the concept is no longer used as a word for
position differences; NOT_SHOWN changes nothing.
Descriptive: Y ahead of X or behind it; neighbour one rank away (one protects
the other) or further; few pieces (stack <= 3) or many; share of positions of
the cohort with a doubled pawn.
Support was counted before this commit without evaluating a board: 563, 5659,
2593 cases by place in cohort 1 and 605, 6674, 3012 in cohort 2.
Scope: static network, no search. Sparse pawn structures only, because four
files must be free of other own pawns; many are endings.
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

SEED, DRAWS, LEAST, PLIES = "C3X-pawn-neighbours-20261224", 5000, 50, 12
PLACES = (0, 1, 2)
CONTRASTS = {"DOUBLED": (2, 0), "NEIGHBOUR": (1, 2), "FAR": (2, 3)}
sha = lambda *x: int(hashlib.sha256("|".join(map(str, x)).encode()).hexdigest(), 16)


def worlds(board, key):
    """One case by hash, or None: eight FENs, Y on places 0-3 with X and without."""
    import chess
    base = chess.Board(board.fen())
    base.castling_rights, base.ep_square = 0, None
    fine = lambda b: b.is_valid() and not b.is_check()
    if not fine(base):
        return None
    found = []
    for colour in chess.COLORS:
        pawns = list(base.pieces(chess.PAWN, colour))
        for x in pawns:
            for y in pawns:
                if chess.square_rank(x) == chess.square_rank(y):
                    continue
                others, fx = {chess.square_file(p) for p in pawns if p not in (x, y)}, chess.square_file(x)
                for side in (-1, 1):
                    files = [fx + k * side for k in range(4)]
                    if not 0 <= files[3] <= 7 or others & {fx - side, *files} or chess.square_file(y) not in files[:3]:
                        continue
                    found.append((x, y, side))
    for x, y, side in sorted(found, key=lambda c: sha(SEED, key, *c)):
        pawn, full = base.piece_at(y), []
        for k in range(4):
            to = chess.square(chess.square_file(x) + k * side, chess.square_rank(y))
            b = base.copy(stack=False)
            b.remove_piece_at(y)
            if b.piece_at(to):
                break
            b.set_piece_at(to, pawn); full.append(b)
        if len(full) < 4:
            continue
        bare = [b.copy(stack=False) for b in full]
        for b in bare:
            b.remove_piece_at(x)
        if all(map(fine, full + bare)):
            ahead = (chess.square_rank(y) > chess.square_rank(x)) == pawn.color
            return {"game": key[:16], "place": abs(chess.square_file(y) - chess.square_file(x)), "owner_moves": pawn.color == base.turn, "stack": (len(base.piece_map()) - 1) // 4,
                    "other_ahead": ahead, "ranks": abs(chess.square_rank(x) - chess.square_rank(y)), "x": chess.square_name(x), "full": [b.fen() for b in full], "bare": [b.fen() for b in bare]}
    return None


def values(net, case):
    """Contrasts in cp, worst accumulator and piece-square interaction, a parity sample."""
    cp, acc, psqt = {}, 0, 0
    for name, (a, b) in CONTRASTS.items():
        c = L.Case(net, {**case, "fens": [case["full"][a], case["full"][b], case["bare"][a], case["bare"][b]]})
        cp[name], acc, psqt = c.full, max(acc, c.acc), max(psqt, abs(c.psqt))
    return cp, acc, psqt, int(c.base[0])


def estimate(rows, name, draws=DRAWS):
    """Equal weight per real place; name 'A-B' is a paired difference."""
    parts = [np.array([r["cp"][name.split("-")[0]] - (r["cp"][name.split("-")[1]] if "-" in name else 0) for r in rows if r["place"] == k]) for k in PLACES]
    parts = [p for p in parts if len(p)]
    if not parts:
        return {"cp": None, "low": None, "high": None, "cases": 0}
    rng = np.random.default_rng(1)
    boot = np.mean([[p[rng.integers(len(p), size=len(p))].mean() for p in parts] for _ in range(draws)], axis=1)
    low, high = np.percentile(boot, [.5, 99.5])
    return {"cp": float(np.mean([p.mean() for p in parts])), "low": float(low), "high": float(high), "cases": sum(map(len, parts)), "by_place": [float(p.mean()) for p in parts]}


def analyze(cohorts, gates, draws=DRAWS):
    gates = {**gates, "support": {c: [sum(r["place"] == k for r in rows) for k in PLACES] for c, rows in cohorts.items()}}
    ok = all(g["pass"] for k, g in gates.items() if k != "support") and all(min(v) >= LEAST for v in gates["support"].values())
    table = {c: {n: estimate(rows, n, draws) for n in (*CONTRASTS, "DOUBLED-FAR", "NEIGHBOUR-FAR")} for c, rows in cohorts.items()}
    verdict = {}
    for n in ("DOUBLED", "NEIGHBOUR"):
        e, d = [t[n] for t in table.values()], [t[n + "-FAR"] for t in table.values()]
        verdict[n] = ("HOLD" if not ok else "SHOWN" if all(x["low"] > 0 and x["cp"] >= 5 for x in e) and all(x["low"] > 0 for x in d)
                      else "NEGLIGIBLE" if all(x["high"] < 5 for x in e) else "NOT_SHOWN")
    return {"gates": gates, "verdict": verdict, "estimates": table}


def details(rows, draws=DRAWS):
    pick = lambda name, test: estimate([r for r in rows if test(r)], name, draws)
    return {"doubled, other pawn ahead": pick("DOUBLED", lambda r: r["other_ahead"]), "doubled, other pawn behind": pick("DOUBLED", lambda r: not r["other_ahead"]),
            "neighbour one rank away": pick("NEIGHBOUR", lambda r: r["ranks"] == 1), "neighbour further": pick("NEIGHBOUR", lambda r: r["ranks"] > 1),
            **{f"{n.lower()}, {w}": pick(n, t) for n in ("DOUBLED", "NEIGHBOUR") for w, t in (("few pieces", lambda r: r["stack"] <= 3), ("many pieces", lambda r: r["stack"] > 3))}}


def collect(source):
    import chess
    import chess.pgn
    seen, out, doubled = set(), {}, {}
    files = {"1": sorted(p for p in (source / "Britbase").glob("*.pgn") if not p.name.startswith("mega")), "2": [source / "ChessNostalgia.com/1941-1960.pgn"]}
    for cohort, paths in files.items():
        games = {}
        for path in paths:
            with path.open(encoding="latin-1") as f:
                while (g := chess.pgn.read_game(f)) is not None:
                    moves = [m.uci() for m in g.mainline_moves()]
                    if not g.errors and "FEN" not in g.headers and len(moves) >= 40 and " ".join(moves) not in seen:
                        games[" ".join(moves)] = moves
        seen |= set(games)
        out[cohort], pairs = [], 0
        for text, moves in games.items():
            key, board, at = f"{sha(SEED, text):064x}", chess.Board(), {}
            wanted = sorted(range(16, len(moves)), key=lambda p: sha(SEED, key, p))[:PLIES]
            for i, m in enumerate(moves[:max(wanted) + 1]):
                if i in wanted:
                    at[i] = board.copy(stack=False)
                board.push_uci(m)
            first = [chess.square_file(p) for p in at[wanted[0]].pieces(chess.PAWN, True)]
            pairs += len(set(first)) < len(first)
            case = next((c for p in wanted if (c := worlds(at[p], key))), None)
            if case:
                out[cohort].append(case)
        doubled[cohort] = {"games": len(games), "white_doubled_pawn_at_a_random_ply": pairs / max(1, len(games))}
    return out, doubled


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", type=Path, help="ChessData folder")
    p.add_argument("net", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--support-only", action="store_true", help="count cases, evaluate nothing")
    a = p.parse_args()
    cases, doubled = collect(a.source)
    support = {c: [sum(r["place"] == k for r in rows) for k in PLACES] for c, rows in cases.items()}
    print(json.dumps({"support": support, "games": doubled}), flush=True)
    if a.support_only:
        return
    raw = a.net.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == NETWORK, "NETWORK_SHA")
    net, checked, wrong, acc, psqt = L.Net(raw), 0, 0, 0, 0
    for rows in cases.values():
        for i, r in enumerate(rows):
            r["cp"], x, y, raw_score = values(net, r)
            acc, psqt = max(acc, x), max(psqt, y)
            if i < 100:
                t = T.transform(Board.parse(r["full"][2]), net.bias, net.w, net.psqt)
                checked += 1
                wrong += t["bucket"] != r["stack"] or forward(net.stacks[t["bucket"]], t["transform"])["scalar"][2] != raw_score
    gates = {"parity": {"checked": checked, "wrong": wrong, "pass": checked == 200 and not wrong}, "linear": {"accumulator": acc, "psqt": psqt, "pass": acc == 0 and psqt <= 2}}
    result = {"schema": "c3x-pawn-neighbours-v1", "games": doubled, **analyze(cases, gates), "details": {c: details(rows) for c, rows in cases.items()}}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": cases}, f)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
