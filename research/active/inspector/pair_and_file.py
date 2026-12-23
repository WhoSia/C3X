"""Do the bishop pair and the open file bring anything when only one man moves?

Preregistered 2026-12-24 (Claude) before any evaluation on these positions.
Target: Mechanistic features. `story` tells learners "White loses the bishop
pair" and "Black's rook takes the open file" because CONCEPT_PRICES_20261223
priced them at +16 to +21 and +15 to +16 cp. That was a comparison between
different positions, and for defenders such a comparison was ten times too
high. Learner sentences at stake: those two.

One man X is taken off the board to get its worth, V = evaluation with X minus
without, owner's view, layer stack of the full board. A second man Y slides
along its rank; the interaction of X and Y is what changes in V.
  PAIR    X and Y the only bishops of one side, on different colours. Y stands
          on its square (0) and one, two and three files to one side. Every step
          changes its colour. V(2) - [V(1) + V(3)] / 2: worth of X with a
          partner on the other colour minus with one on its own colour. The real
          square is not used, and a steady change with distance cancels.
  KNIGHT  the same with Y a knight and X the only bishop: control, a knight has
          no colour to share
  OWN     X a rook, Y an own pawn ahead of it. Y stands on the file of X (0) or
          one, two files to one side, at its own rank, no other pawn of either
          side on the file of X. V(1) - V(0): open against closed file
  ENEMY   the same with an enemy pawn: open against half-open file
  FAR     V(2) - V(1) in the same rook cases: control, the file is open in both
Empty squares, all boards valid, mover not in check. In rook cases the real
place of Y is 0, 1 or 2, each with equal weight. One case per kind and game.

Games: rozim/ChessData aaadf90e, PgnMentor, read by no earlier study. Cohort 1
Leko, Svidler, Gelfand, Bareev; cohort 2 Kramnik, Short, Morozevich, without
games of cohort 1. Standard start, no errors, >= 40 plies; up to twelve plies
>= 16 by hash, the first with a case of the kind.

99% intervals, 5000 draws of games. Gates (failure -> HOLD): network SHA-256;
200 boards equal to the audited evaluation; interaction 0 in the accumulators
and <= 2 raw units in the piece-square part; per cohort >= 200 cases of PAIR and
KNIGHT, >= 50 per place of OWN and ENEMY.
  SHOWN       in both cohorts low end > 0, mean >= 5 cp, and the difference to
              the control has low end > 0
  NEGLIGIBLE  in both cohorts high end < 5 cp
  else NOT_SHOWN
Use fixed in advance, for the words of c3x_scene_facts.shape_words:
  PAIR SHOWN keeps the sentence; NEGLIGIBLE removes it; NOT_SHOWN keeps it with
  the report naming comparison as its only support.
  OWN and ENEMY SHOWN: kept. Only OWN SHOWN: the rook counts on files without
  own pawns, open or half-open. OWN not SHOWN and ENEMY not SHOWN: removed.
  Only ENEMY SHOWN: kept.
Descriptive: few men (stack <= 3) or many; pawns at least five a side for PAIR.
Scope: static network, no search. X on a wrong-coloured partner's board may be
unreachable in play; the boards are legal, not likely. Colour here is the
coverage part of the pair; the worth of two bishops against bishop and knight
is another question. Support was counted before this commit without evaluating a
board: PAIR 7813 and 5176, KNIGHT 7009 and 4929, OWN 10269 and 7123, ENEMY 10828
and 7482 cases.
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

SEED, DRAWS, PLIES = "C3X-pair-and-file-20261224", 5000, 12
COHORTS = {"1": ("Leko", "Svidler", "Gelfand", "Bareev"), "2": ("Kramnik", "Short", "Morozevich")}
PLACES = {"PAIR": 4, "KNIGHT": 4, "OWN": 3, "ENEMY": 3}
LEAST = {"PAIR": 200, "KNIGHT": 200, "OWN": 50, "ENEMY": 50}
sha = lambda *x: int(hashlib.sha256("|".join(map(str, x)).encode()).hexdigest(), 16)


def candidates(base, kind):
    """(X, Y, side, file from which Y's places are counted)."""
    import chess
    B, N, K, P = chess.BISHOP, chess.KNIGHT, chess.ROOK, chess.PAWN
    colour_of = lambda s: bool(chess.BB_LIGHT_SQUARES >> s & 1)
    for c in chess.COLORS:
        bishops = list(base.pieces(B, c))
        if kind == "PAIR" and len(bishops) == 2 and colour_of(bishops[0]) != colour_of(bishops[1]):
            pairs = [(bishops[0], bishops[1]), (bishops[1], bishops[0])]
        elif kind == "KNIGHT" and len(bishops) == 1:
            pairs = [(bishops[0], n) for n in base.pieces(N, c)]
        elif kind in ("OWN", "ENEMY"):
            pairs = []
            for r in base.pieces(K, c):
                f = chess.square_file(r)
                for y in base.pieces(P, c if kind == "OWN" else not c):
                    rest = {chess.square_file(p) for p in chess.SquareSet(base.pawns) if p != y}
                    if f not in rest and (chess.square_rank(y) - chess.square_rank(r)) * (1 if c else -1) > 0:
                        pairs.append((r, y))
        else:
            pairs = []
        for x, y in pairs:
            for side in (-1, 1):
                start = chess.square_file(y) if kind in ("PAIR", "KNIGHT") else chess.square_file(x)
                files = [start + k * side for k in range(PLACES[kind])]
                if 0 <= files[-1] <= 7 and chess.square_file(y) in files:
                    yield x, y, side, files


def worlds(board, key, kind):
    """One case by hash, or None: FENs with Y on each place, with X and without."""
    import chess
    base = chess.Board(board.fen())
    base.castling_rights, base.ep_square = 0, None
    fine = lambda b: b.is_valid() and not b.is_check()
    if not fine(base):
        return None
    for x, y, side, files in sorted(candidates(base, kind), key=lambda c: sha(SEED, key, kind, *c)):
        man, full = base.piece_at(y), []
        for f in files:
            b, to = base.copy(stack=False), chess.square(f, chess.square_rank(y))
            b.remove_piece_at(y)
            if b.piece_at(to):
                break
            b.set_piece_at(to, man); full.append(b)
        if len(full) < len(files):
            continue
        bare = [b.copy(stack=False) for b in full]
        for b in bare:
            b.remove_piece_at(x)
        if all(map(fine, full + bare)):
            return {"game": key[:16], "kind": kind, "place": files.index(chess.square_file(y)), "owner_moves": base.color_at(x) == base.turn, "stack": (len(base.piece_map()) - 1) // 4,
                    "pawns": min(len(base.pieces(chess.PAWN, c)) for c in chess.COLORS), "x": chess.square_name(x), "full": [b.fen() for b in full], "bare": [b.fen() for b in bare]}
    return None


CONTRASTS = {"PAIR": {"MAIN": ((2, 1), (2, 3)), "WITH_REAL": ((0, 1),)}, "KNIGHT": {"MAIN": ((2, 1), (2, 3)), "WITH_REAL": ((0, 1),)},
             "OWN": {"MAIN": ((1, 0),), "FAR": ((2, 1),)}, "ENEMY": {"MAIN": ((1, 0),), "FAR": ((2, 1),)}}


def values(net, case):
    """Contrasts in cp, worst accumulator and piece-square interaction, a parity sample."""
    cp, acc, psqt = {}, 0, 0
    for name, steps in CONTRASTS[case["kind"]].items():
        got = []
        for a, b in steps:
            c = L.Case(net, {**case, "fens": [case["full"][a], case["full"][b], case["bare"][a], case["bare"][b]]})
            got.append(c.full); acc, psqt = max(acc, c.acc), max(psqt, abs(c.psqt))
        cp[name] = float(np.mean(got))
    return cp, acc, psqt


def draws_of(rows, value, draws, seed):
    """(mean, bootstrap means), real places with equal weight."""
    parts = [np.array([value(r) for r in rows if r["place"] == k]) for k in range(4)]
    parts = [p for p in parts if len(p)]
    if not parts:
        return None
    rng = np.random.default_rng(seed)
    return float(np.mean([p.mean() for p in parts])), np.mean([[p[rng.integers(len(p), size=len(p))].mean() for p in parts] for _ in range(draws)], axis=1), sum(map(len, parts))


def summary(mean, boot, cases):
    low, high = np.percentile(boot, [.5, 99.5])
    return {"cp": mean, "low": float(low), "high": float(high), "cases": cases}


def estimate(rows, kind, draws=DRAWS, test=lambda r: True):
    """{MAIN, CONTROL, DIFFERENCE}."""
    pick = lambda k: [r for r in rows if r["kind"] == k and test(r)]
    main = draws_of(pick(kind), lambda r: r["cp"]["MAIN"], draws, 1)
    control = draws_of(pick("KNIGHT"), lambda r: r["cp"]["MAIN"], draws, 2) if kind == "PAIR" else draws_of(pick(kind), lambda r: r["cp"]["FAR"], draws, 1)
    if not main or not control:
        return None
    if kind == "PAIR":
        diff = main[0] - control[0], main[1] - control[1], main[2]
    else:
        diff = draws_of(pick(kind), lambda r: r["cp"]["MAIN"] - r["cp"]["FAR"], draws, 1)
    return {"MAIN": summary(*main), "CONTROL": summary(*control), "DIFFERENCE": summary(*diff)}


def analyze(cohorts, gates, draws=DRAWS):
    support = {c: {k: [sum(r["kind"] == k and r["place"] == i for r in rows) for i in ((0,) if k in ("PAIR", "KNIGHT") else range(3))] for k in PLACES} for c, rows in cohorts.items()}
    ok = all(g["pass"] for g in gates.values()) and all(min(v) >= LEAST[k] for s in support.values() for k, v in s.items())
    table = {c: {k: estimate(rows, k, draws) for k in ("PAIR", "OWN", "ENEMY")} for c, rows in cohorts.items()}
    verdict = {}
    for k in ("PAIR", "OWN", "ENEMY"):
        e = [t[k] for t in table.values()]
        verdict[k] = ("HOLD" if not ok or None in e else "SHOWN" if all(x["MAIN"]["low"] > 0 and x["MAIN"]["cp"] >= 5 and x["DIFFERENCE"]["low"] > 0 for x in e)
                      else "NEGLIGIBLE" if all(x["MAIN"]["high"] < 5 for x in e) else "NOT_SHOWN")
    return {"gates": {**gates, "support": support}, "verdict": verdict, "estimates": table}


def collect(source):
    import chess
    import chess.pgn
    seen, out = set(), {}
    for cohort, names in COHORTS.items():
        games = {}
        for name in names:
            with (source / f"{name}.pgn").open(encoding="latin-1") as f:
                while (g := chess.pgn.read_game(f)) is not None:
                    moves = [m.uci() for m in g.mainline_moves()]
                    if not g.errors and "FEN" not in g.headers and len(moves) >= 40 and " ".join(moves) not in seen:
                        games[" ".join(moves)] = moves
        seen |= set(games)
        out[cohort] = []
        for text, moves in games.items():
            key, board, at = f"{sha(SEED, text):064x}", chess.Board(), {}
            wanted = sorted(range(16, len(moves)), key=lambda p: sha(SEED, key, p))[:PLIES]
            for i, m in enumerate(moves[:max(wanted) + 1]):
                if i in wanted:
                    at[i] = board.copy(stack=False)
                board.push_uci(m)
            for kind in PLACES:
                case = next((c for p in wanted if (c := worlds(at[p], key, kind))), None)
                if case:
                    out[cohort].append(case)
        print(cohort, len(games), {k: sum(r["kind"] == k for r in out[cohort]) for k in PLACES}, flush=True)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", type=Path, help="folder with the PgnMentor files")
    p.add_argument("net", type=Path)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    raw = a.net.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == NETWORK, "NETWORK_SHA")
    net, cases = L.Net(raw), collect(a.source)
    checked = wrong = acc = psqt = 0
    for rows in cases.values():
        for i, r in enumerate(rows):
            r["cp"], x, y = values(net, r)
            acc, psqt = max(acc, x), max(psqt, y)
            if i < 100:
                t = T.transform(Board.parse(r["full"][1]), net.bias, net.w, net.psqt)
                mine = L.Case(net, {**r, "fens": [r["full"][1], r["full"][0], r["bare"][1], r["bare"][0]]})
                checked += 1
                wrong += t["bucket"] != r["stack"] or forward(net.stacks[t["bucket"]], t["transform"])["scalar"][2] != int(mine.base[0])
    gates = {"parity": {"checked": checked, "wrong": wrong, "pass": checked == 200 and not wrong}, "linear": {"accumulator": acc, "psqt": psqt, "pass": acc == 0 and psqt <= 2}}
    tests = {"few men": lambda r: r["stack"] <= 3, "many men": lambda r: r["stack"] > 3, "five pawns a side": lambda r: r["pawns"] >= 5}
    result = {"schema": "c3x-pair-and-file-v1", **analyze(cases, gates),
              "details": {c: {n: {k: estimate(rows, k, DRAWS, t) for k in ("PAIR", "OWN", "ENEMY")} for n, t in tests.items()} for c, rows in cases.items()},
              "with_real": {c: {k: summary(*draws_of([r for r in rows if r["kind"] == k], lambda r: r["cp"]["WITH_REAL"], DRAWS, 3)) for k in ("PAIR", "KNIGHT")} for c, rows in cases.items()}}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": cases}, f)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
