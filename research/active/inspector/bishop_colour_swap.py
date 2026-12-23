"""Does SF16's network charge a bishop for own pawns on its colour?

Preregistered 2026-12-23 (Claude) before any evaluation on these positions.

Question. "Bad bishop" bundles two geometric facts: an own pawn stands on the
bishop's colour, and an own pawn shortens the bishop's diagonal. Classical SF16
priced both by hand (BishopPawns S(3,7) or less per pawn, times a blocked-centre
factor; mobility tables). Does the learned evaluation price either, and is
colour priced beyond obstruction?

Exact intervention, static only. Fresh game positions; one minor bishop B on
square b. For each own pawn that can step one square (target empty, not the
last rank) the step flips the pawn's colour. The piece on b is a bishop, a
knight or a rook. For pieces X, Y
  y(X,Y) = [E(X, stepped) - E(X, unstepped)] - [E(Y, stepped) - E(Y, unstepped)]
in the bishop owner's view. Piece count, kings and hence layer stack and king
buckets are identical in all boards. PSQT is additive in features, so it
cancels: y is purely the network's nonlinear part. E = (1000 psqt + 1048
positional) / 16384 internal units * 100/328, called cp here (nominal: raw
network, no optimism, material scaling or rule-50 damping, no search).

Data (frozen): twic1665g.zip (SHA-256 in castling_decision_ladder; private,
positions not published). Standard-start games with >= 40 plies in order of
SHA-256(SEED | moves); position before ply 20 + h mod (plies - 20). Bishop:
among all bishops of both sides, index h mod count, if any. A step is used if
all six boards are valid with nobody in check; positions without a usable step
are skipped. First 3000 positions with a usable step. Cluster = position.

Model, per (X,Y), weighted 1/steps in the position, all differences stepped
minus unstepped:
  y ~ 1 + SAME + MOB_B + DEF_B + MOB_N + DEF_N + MOB_R + DEF_R + PDEF + DIST
SAME = +1 if the pawn steps onto the bishop's colour, -1 if off it. MOB_X =
squares X on b can reach that are not own; DEF_X = X defends the pawn; PDEF =
pawn defends b; DIST = king-move distance pawn to b. The intercept absorbs the
generic value of a step. 95% intervals: 4000 position bootstrap draws.

Gates (failure -> HOLD): G1 network SHA-256; G2 psqt part of y within 2 raw
units for every row (it cancels up to four half-unit truncations); G3 adding a synthetic cost of 2
cp per same-colour pawn to E for bishops moves the SAME coefficient by exactly
-2; G4 fake colour (b's colour replaced by a hash bit) has a SAME coefficient
interval inside (-1, 1).

  C  SAME in y(B,R). High end < 0 and point <= -1: COLOUR_COST; interval
     inside (-1, 1): NEGLIGIBLE; low end > 0 and point >= 1: COLOUR_BONUS; else
     INCONCLUSIVE.
  S  if C is COLOUR_COST: SPECIFIC if SAME in y(N,R) is above half of it (less
     negative) and SAME in y(B,N) has a high end below 0; else NOT_SPECIFIC.
  M  MOB_B in y(B,R): low end > 0 OBSTRUCTION_COSTS; interval inside (-.5, .5)
     NEGLIGIBLE; high end < 0 REVERSED; else INCONCLUSIVE.
Margin 1 cp: the classical term is 2.4-3.4% of a pawn per pawn at most, about
3 cp, before its multiplier. C and M are read together: colour cost with
obstruction controlled means "colour beyond blocked squares".
Descriptive: SAME and MOB_B by piece-count stack half (<= 16, > 16 pieces),
by one bishop or two, and for pawns that are blocked after the step.

Scope: static network output on edited real positions, not search, not
strategy advice, not a neuron-level mechanism.
"""
import argparse
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "product"), str(ROOT / "research/active/rule_state")]
import nnue_transformer as T
from castling_decision_ladder import TWIC, games
from harness.c3x_rule_oracle import Board
from inspector import NETWORK, require
from nnue_stacks import forward

SEED, POSITIONS, DRAWS = "C3X-bishop-colour-20261223", 3000, 4000
NAMES = ("ONE", "SAME", "MOB_B", "DEF_B", "MOB_N", "DEF_N", "MOB_R", "DEF_R", "PDEF", "DIST")
PAIRS = (("B", "R"), ("N", "R"), ("B", "N"))
CP = 100 / 328 / 16384


def edited(board, b, piece, move=None):
    """Board with piece on b and an optional pawn step, or None if unusable."""
    import chess
    x = board.copy(stack=False)
    x.castling_rights, x.ep_square = 0, None
    colour = board.color_at(b)
    x.set_piece_at(b, chess.Piece(chess.PIECE_SYMBOLS.index(piece.lower()), colour))
    if move:
        x.remove_piece_at(move[0])
        x.set_piece_at(move[1], chess.Piece(chess.PAWN, colour))
    return x if x.is_valid() and not x.is_check() else None


def geometry(x, b, pawn):
    """One board's features with bishop, knight and rook attacks from b."""
    import chess
    colour, out = x.color_at(b), {}
    for name, kind in (("B", chess.BISHOP), ("N", chess.KNIGHT), ("R", chess.ROOK)):
        y = x.copy(stack=False)
        y.set_piece_at(b, chess.Piece(kind, colour))
        hits = y.attacks(b)
        out["MOB_" + name] = len(hits - chess.SquareSet(y.occupied_co[colour]))
        out["DEF_" + name] = int(pawn in hits)
    out["SAME"] = int((chess.square_file(b) + chess.square_rank(b) - chess.square_file(pawn) - chess.square_rank(pawn)) % 2 == 0)
    out["PDEF"] = int(b in x.attacks(pawn))
    out["DIST"] = chess.square_distance(b, pawn)
    return out


def steps(board, b):
    import chess
    colour = board.color_at(b)
    for p in board.pieces(chess.PAWN, colour):
        to = p + (8 if colour else -8)
        if board.piece_at(to) is None and chess.square_rank(to) not in (0, 7):
            yield p, to


def position(moves):
    """(board, bishop square) by hash, or None."""
    import chess
    key = hashlib.sha256(f"{SEED}|{' '.join(moves)}".encode()).hexdigest()
    h = int(key, 16)
    if len(moves) < 40:
        return None
    board = chess.Board()
    for m in moves[:20 + h % (len(moves) - 20)]:
        board.push_uci(m)
    bishops = sorted([*board.pieces(chess.BISHOP, True), *board.pieces(chess.BISHOP, False)])
    return (key, board, bishops[h % len(bishops)]) if bishops else None


def rows_of(key, board, b, value):
    """value(board) -> (psqt raw, positional raw) for the side to move."""
    import chess
    colour = board.color_at(b)
    sign = 1 if board.turn == colour else -1
    base = {p: edited(board, b, p) for p in "BNR"}
    if None in base.values():
        return []
    cache, out = {}, []
    for step in steps(board, b):
        after = {p: edited(board, b, p, step) for p in "BNR"}
        if None in after.values():
            continue
        cache = cache or {p: value(x) for p, x in base.items()}
        delta = {}
        for p, x in after.items():
            v = value(x)
            delta[p] = [sign * (v[i] - cache[p][i]) for i in (0, 1)]
        g0, g1 = geometry(base["B"], b, step[0]), geometry(after["B"], b, step[1])
        ahead = step[1] + (8 if colour else -8)
        out.append({"position": key, "x": {k: g1[k] - g0[k] for k in g0}, "delta": delta,
                    "pieces": chess.popcount(board.occupied), "pair": len(board.pieces(chess.BISHOP, colour)) > 1,
                    "blocked": after["B"].piece_at(ahead) is not None})
    return out


def outcome(rows, a, b, part=(1000, 1048)):
    return np.array([sum(w * (r["delta"][a][i] - r["delta"][b][i]) for i, w in enumerate(part)) for r in rows]) * CP


def design(rows):
    return np.array([[1.0] + [r["x"][n] for n in NAMES[1:]] for r in rows])


def fit(rows, y, X=None, draws=DRAWS):
    """Weighted least squares with position bootstrap via normal equations."""
    X = design(rows) if X is None else X
    names, ids = np.unique([r["position"] for r in rows], return_inverse=True)
    w = 1 / np.bincount(ids)[ids]
    k = X.shape[1]
    xx, xy = np.zeros((len(names), k, k)), np.zeros((len(names), k))
    np.add.at(xx, ids, w[:, None, None] * X[:, :, None] * X[:, None, :])
    np.add.at(xy, ids, (w * y)[:, None] * X)
    solve = lambda A, v: np.linalg.lstsq(A, v, rcond=None)[0]
    point, rng = solve(xx.sum(0), xy.sum(0)), np.random.default_rng(0)
    boot = np.empty((draws, k))
    for d in range(draws):
        m = np.bincount(rng.integers(len(names), size=len(names)), minlength=len(names))
        boot[d] = solve(np.tensordot(m, xx, 1), m @ xy)
    low, high = np.percentile(boot, [2.5, 97.5], axis=0)
    return {n: {"cp": float(point[i]), "low": float(low[i]), "high": float(high[i])} for i, n in enumerate(NAMES)}


def judge(fits):
    c, m, n, bn = fits["B-R"]["SAME"], fits["B-R"]["MOB_B"], fits["N-R"]["SAME"], fits["B-N"]["SAME"]
    inside = lambda e, k: -k < e["low"] and e["high"] < k
    C = ("COLOUR_COST" if c["high"] < 0 and c["cp"] <= -1 else "NEGLIGIBLE" if inside(c, 1)
         else "COLOUR_BONUS" if c["low"] > 0 and c["cp"] >= 1 else "INCONCLUSIVE")
    S = "NOT_APPLICABLE" if C != "COLOUR_COST" else "SPECIFIC" if n["cp"] > c["cp"] / 2 and bn["high"] < 0 else "NOT_SPECIFIC"
    M = "OBSTRUCTION_COSTS" if m["low"] > 0 else "NEGLIGIBLE" if inside(m, .5) else "REVERSED" if m["high"] < 0 else "INCONCLUSIVE"
    return {"C": C, "S": S, "M": M}


def analyze(rows, draws=DRAWS):
    X = design(rows)
    fits = {f"{a}-{b}": fit(rows, outcome(rows, a, b), X, draws) for a, b in PAIRS}
    psqt = max(abs(r["delta"][a][0] - r["delta"][b][0]) for r in rows for a, b in PAIRS)
    synthetic = fit(rows, outcome(rows, "B", "R") - 2 * X[:, 1], X, 1)["SAME"]["cp"] - fits["B-R"]["SAME"]["cp"]
    fake = X.copy()
    fake[:, 1] *= [1 if int(r["position"][-1], 16) % 2 else -1 for r in rows]
    f = fit(rows, outcome(rows, "B", "R"), fake, draws)["SAME"]
    gates = {"G2": {"max_raw": psqt, "pass": psqt <= 2}, "G3": {"shift": synthetic, "pass": abs(synthetic + 2) < 1e-6},
             "G4": {**f, "pass": -1 < f["low"] and f["high"] < 1}}
    verdicts = judge(fits) if all(g["pass"] for g in gates.values()) else dict.fromkeys("CSM", "HOLD")
    parts = {"pieces<=16": lambda r: r["pieces"] <= 16, "pieces>16": lambda r: r["pieces"] > 16, "one bishop": lambda r: not r["pair"],
             "two bishops": lambda r: r["pair"], "blocked after step": lambda r: r["blocked"], "free after step": lambda r: not r["blocked"]}
    sub = {}
    for name, keep in parts.items():
        part = [r for r in rows if keep(r)]
        e = fit(part, outcome(part, "B", "R"), None, draws) if len(part) > 100 else None
        sub[name] = {"steps": len(part), **({k: e[k] for k in ("SAME", "MOB_B")} if e else {})}
    return {"positions": len({r["position"] for r in rows}), "steps": len(rows), "gates": gates, "verdicts": verdicts, "fits": fits, "descriptive": sub}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("twic", "net"):
        p.add_argument(name, type=Path)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    raw, net = a.twic.read_bytes(), a.net.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == TWIC, "TWIC_SHA")
    require(hashlib.sha256(net).hexdigest() == NETWORK, "NETWORK_SHA")
    _, bias, w, psqt, stacks = T.parameters(net)

    def value(x):
        t = T.transform(Board.parse(x.fen()), bias, w, psqt)
        return t["psqt"], forward(stacks[t["bucket"]], t["transform"])["scalar"][2]
    text = zipfile.ZipFile(io.BytesIO(raw)).read("twic1665.pgn").decode("latin-1")
    keyed = {hashlib.sha256(f"{SEED}|{' '.join(m)}".encode()).hexdigest(): m for m in games(io.StringIO(text))}
    rows, used = [], 0
    for key in sorted(keyed):
        found = position(keyed[key])
        new = rows_of(*found, value) if found else []
        used += bool(new)
        rows += new
        if used == POSITIONS:
            break
    require(used == POSITIONS, "COHORT")
    result = {"schema": "c3x-bishop-colour-swap-v1", "network_sha256": NETWORK, **analyze(rows)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": rows}, f, sort_keys=True); f.write("\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
