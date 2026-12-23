"""Which textbook concepts does SF16's network price? A shallow, wide screen.

Preregistered 2026-12-23 (Claude) before any evaluation on these positions.
Target: Mechanistic features. Learner sentence: "the network values this knight
above a usual knight on that square, as it does outposts in general", or, for a
concept that fails, no such sentence.

One exact measurement serves all concepts: the value of a piece in its place,
V = E(board) - E(board without it), for its owner, with the layer stack fixed
to that of the full board (removing a piece must not switch networks). E =
(1000 psqt + 1048 positional) / 16384 * 100 / 328, nominal cp, static. A
piece is skipped if removing it leaves a king attacked by the side to move or
the mover in check; kings are never removed. Pins are therefore not testable.

Regression per piece type: V on fixed effects for the square (owner's view)
and for the layer stack, plus all concepts of that type together. A concept is
thus identified from equal pieces on equal squares in different contexts.
Clusters are games; one position per game.

Concepts and textbook signs (24):
  knight  OUTPOST+ (relative rank 4-6, own pawn defends, no enemy pawn can
          come to attack) MOBILITY+ (per square neither own nor attacked by an
          enemy pawn) KING_NEAR+ (<= 3 steps from the enemy king)
          PAWN_ATTACKED- LOOSE- (attacked, undefended)
  bishop  SAME_COLOUR- (per own pawn on its colour) MOBILITY+ PAIR+ LOOSE-
  rook    OPEN_FILE+ HALF_OPEN+ SEVENTH+ (enemy king on the 8th) CONNECTED+
          MOBILITY+ LOOSE-
  queen   MOBILITY+ KING_NEAR+ LOOSE-
  pawn    PASSED+ ISOLATED- DOUBLED- (own pawn ahead on the file) BLOCKED-
          (any piece in front) SHIELD+ (own king on relative rank 1-2 behind,
          at most one file away, pawn on rank 2-3, queens on) CHAIN+ (defended
          by an own pawn)
  The five pawn-structure concepts and SHIELD count as families of their own
  beside minor pieces, major pieces and loose pieces.

Data (frozen): rozim/ChessData aaadf90e. Cohort A: Botvinnik, Smyslov, Euwe,
Geller, Schlechter. Cohort B: Najdorf, Petrosian, Korchnoi, Larsen,
Bogoljubow, Bernstein; games of A removed from B by move text. Standard starts,
>= 40 plies, any year. In order of SHA-256(SEED | moves), the position before
ply 16 + h mod (plies - 16), not in check, |E| <= 400. First 4000 per cohort.

Gates (failure -> HOLD): G1 network SHA-256; G2 the batched evaluation equals
the audited reference (nnue_transformer, nnue_stacks) on 200 full boards;
G3 FAKE, a hash bit per piece added to every regression, stays inside (-3, 3)
for all types in both cohorts.

Per concept, 99.8% interval (24 tests, Bonferroni) from 2000 game bootstrap
draws in each cohort. PRICED: in both cohorts the interval excludes 0 with the
textbook sign and the estimate is at least 2 cp. AGAINST: in both it excludes 0
with the other sign and 2 cp. Otherwise NOT_SHOWN. Fewer than 100 pieces with
and without a yes/no concept in a cohort: HOLD for it.
Program target: at least five PRICED concepts from at least three families
would justify naming priced concepts in commentary. Descriptive: the part of
each effect that comes from the linear piece-square output.

Second pair of cohorts (added 2026-12-23 after the first run, before any
evaluation of these positions). The first run is HOLD: G3 asked for a 99.8%
interval inside (-3, 3), which the sample size cannot give (intervals of +-7
around estimates near 0). That was a design error; its numbers were seen. With
--pair 2, G3 is: the 99.8% interval of FAKE contains 0 in all ten fits. The
cohorts are C: Capablanca, Alekhine, Fischer, Tal, Keres, Lasker, and D:
Spassky, Bronstein, Rubinstein, Nimzowitsch, Marshall, Tarrasch, Tartakower,
Spielmann, Stein, without any game of A and B, up to 8000 positions each and
at least 4000 (a launch that required exactly 8000 stopped for lack of games
before any result was computed or shown). Labels, signs, margin,
intervals and support are unchanged. Verdicts come from C and D alone.

Scope: static network, correlation within square across real positions; a
concept can stand for something that goes with it. Not search, not advice, not
a neuron. An average price is no reason in one position (CLAUDE.md).
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "product"), str(ROOT / "research/active/dynamics"), str(ROOT / "research/active/rule_state")]
import nnue_transformer as T
from harness.c3x_rule_oracle import Board
from inspector import NETWORK, require
from nnue_stacks import forward

SEED, POSITIONS, DRAWS, LEAST = "C3X-concept-prices-20261223", 4000, 2000, 100
COHORTS = {"A": ("Botvinnik", "Smyslov", "Euwe", "Geller", "Schlechter"), "B": ("Najdorf", "Petrosian", "Korchnoi", "Larsen", "Bogoljubow", "Bernstein")}
PAIR2 = {"C": ("Capablanca", "Alekhine", "Fischer", "Tal", "Keres", "Lasker"),
         "D": ("Spassky", "Bronstein", "Rubinstein", "Nimzowitsch", "Marshall", "Tarrasch", "Tartakower", "Spielmann", "Stein")}
SIGNS = {"N": {"OUTPOST": 1, "MOBILITY": 1, "KING_NEAR": 1, "PAWN_ATTACKED": -1, "LOOSE": -1},
         "B": {"SAME_COLOUR": -1, "MOBILITY": 1, "PAIR": 1, "LOOSE": -1},
         "R": {"OPEN_FILE": 1, "HALF_OPEN": 1, "SEVENTH": 1, "CONNECTED": 1, "MOBILITY": 1, "LOOSE": -1},
         "Q": {"MOBILITY": 1, "KING_NEAR": 1, "LOOSE": -1},
         "P": {"PASSED": 1, "ISOLATED": -1, "DOUBLED": -1, "BLOCKED": -1, "SHIELD": 1, "CHAIN": 1}}
COUNTS = {"MOBILITY", "SAME_COLOUR"}
CP = 100 / 328 / 16384


class Network:
    """Batched exact evaluation with a chosen layer stack."""
    def __init__(self, raw):
        _, self.bias, self.w, self.psqt, self.stacks = T.parameters(raw)

    def parts(self, board):
        """Accumulator and psqt row sums for (mover, other)."""
        out = []
        for side in (board.turn, -board.turn):
            ids = T.indices(board, side)
            out.append((self.bias.astype(np.int64) + self.w[ids].sum(0, dtype=np.int64), self.psqt[ids].sum(0, dtype=np.int64), ids))
        return out

    def output(self, own, other, psqt, stack):
        """(psqt, positional) raw for rows of accumulators; int16 wrap as native."""
        halves = [np.clip(a.astype(np.int16).astype(np.int64), 0, 127) for a in (own, other)]
        x = np.concatenate([h[:, :768] * h[:, 768:] // 128 for h in halves], 1)
        (b0, w0), (b1, w1), (b2, w2) = self.stacks[stack]
        fc0 = b0 + x @ w0.T
        part = fc0[:, :15]
        mixed = np.concatenate([np.minimum(127, (part * part) >> 19), np.clip(part >> 6, 0, 127)], 1)
        ac1 = np.clip((b1 + mixed @ w1.T) >> 6, 0, 127)
        skip = fc0[:, 15] * 9600
        return np.sign(psqt) * (np.abs(psqt) // 2), (b2 + ac1 @ w2.T)[:, 0] + np.sign(skip) * (np.abs(skip) // 8128)

    def without(self, board, squares):
        """[psqt, positional] of the full board, then without each square."""
        (a, pa, ia), (b, pb, ib) = self.parts(board)
        stack = (len(ia) - 1) // 4
        rows = [(a, b, pa[stack] - pb[stack])]
        for s in squares:
            smaller = Board(board.b[:s] + "." + board.b[s + 1:], board.turn, "", None, board.half, board.full)
            da, db = (set(ids) - set(T.indices(smaller, side)) for ids, side in ((ia, board.turn), (ib, -board.turn)))
            (da,), (db,) = da, db
            rows.append((a - self.w[da], b - self.w[db], pa[stack] - self.psqt[da, stack] - pb[stack] + self.psqt[db, stack]))
        return np.stack(self.output(np.array([r[0] for r in rows]), np.array([r[1] for r in rows]), np.array([r[2] for r in rows]), stack), 1), stack


def pawn_span(board, square, colour):
    """Can an enemy pawn ever attack this square (moving straight)?"""
    import chess
    f, r = chess.square_file(square), chess.square_rank(square)
    ahead = (lambda q: q > r) if colour else (lambda q: q < r)
    return any(abs(chess.square_file(p) - f) == 1 and ahead(chess.square_rank(p)) for p in board.pieces(chess.PAWN, not colour))


def concepts(board, s):
    """Textbook facts about the piece on s, by the definitions above."""
    import chess
    piece, colour = board.piece_at(s), board.color_at(s)
    kind = piece.symbol().upper()
    rank = lambda q: chess.square_rank(q) if colour else 7 - chess.square_rank(q)
    f = chess.square_file(s)
    own, enemy = board.pieces(chess.PAWN, colour), board.pieces(chess.PAWN, not colour)
    pawn_hits = chess.SquareSet(chess.BB_EMPTY)
    for p in enemy:
        pawn_hits |= board.attacks(p)
    guards = board.attackers(colour, s)
    loose = bool(board.attackers(not colour, s)) and not guards
    chain = any(board.piece_type_at(g) == chess.PAWN for g in guards)
    if kind == "P":
        same, files = [p for p in own if p != s and chess.square_file(p) == f], {chess.square_file(p) for p in own}
        front = s + (8 if colour else -8)
        k = board.king(colour)
        return kind, {"PASSED": not any(abs(chess.square_file(p) - f) <= 1 and rank(p) > rank(s) for p in enemy) and not any(rank(p) > rank(s) for p in same),
                      "ISOLATED": f - 1 not in files and f + 1 not in files, "DOUBLED": any(rank(p) > rank(s) for p in same), "BLOCKED": board.piece_at(front) is not None,
                      "SHIELD": rank(k) <= 1 and rank(s) in (1, 2) and rank(s) > rank(k) and abs(chess.square_file(k) - f) <= 1 and bool(board.queens), "CHAIN": chain}
    free = len(board.attacks(s) - chess.SquareSet(board.occupied_co[colour]) - pawn_hits)
    near = chess.square_distance(s, board.king(not colour)) <= 3
    if kind == "N":
        return kind, {"OUTPOST": rank(s) in (3, 4, 5) and chain and not pawn_span(board, s, colour), "MOBILITY": free, "KING_NEAR": near, "PAWN_ATTACKED": s in pawn_hits, "LOOSE": loose}
    if kind == "B":
        shade = lambda q: (chess.square_file(q) + chess.square_rank(q)) % 2
        return kind, {"SAME_COLOUR": sum(shade(p) == shade(s) for p in own), "MOBILITY": free, "PAIR": len(board.pieces(chess.BISHOP, colour)) > 1, "LOOSE": loose}
    if kind == "R":
        mine, theirs = any(chess.square_file(p) == f for p in own), any(chess.square_file(p) == f for p in enemy)
        return kind, {"OPEN_FILE": not mine and not theirs, "HALF_OPEN": not mine and theirs, "SEVENTH": rank(s) == 6 and rank(board.king(not colour)) == 7,
                      "CONNECTED": any(board.piece_type_at(g) == chess.ROOK for g in guards), "MOBILITY": free, "LOOSE": loose}
    return kind, {"MOBILITY": free, "KING_NEAR": near, "LOOSE": loose}


def pieces(net, board, key):
    """One row per removable piece."""
    import chess
    squares = []
    for s in board.piece_map():
        if board.piece_type_at(s) == chess.KING:
            continue
        x = board.copy(stack=False)
        x.remove_piece_at(s)
        if not x.is_check() and not x.was_into_check():
            squares.append(s)
    out, stack = net.without(Board.parse(board.fen()), squares)
    raw = lambda row: np.array([1000 * row[0], 1048 * row[1]]) * CP
    rows = []
    for s, row in zip(squares, out[1:]):
        colour = board.color_at(s)
        kind, facts = concepts(board, s)
        change = (raw(out[0]) - raw(row)) * (1 if colour == board.turn else -1)
        rows.append({"game": key, "kind": kind, "square": s if colour else s ^ 56, "stack": stack, "value": round(float(change.sum()), 3), "psqt": round(float(change[0]), 3),
                     "facts": {k: int(v) for k, v in facts.items()}, "fake": int(hashlib.sha256(f"{key}|{s}".encode()).hexdigest(), 16) % 2})
    return rows, float(raw(out[0]).sum())


def fit(rows, column, draws, level):
    """Concept coefficients with square and stack effects, game bootstrap."""
    names = list(rows[0]["facts"]) + ["FAKE"]
    squares, stacks = sorted({r["square"] for r in rows}), sorted({r["stack"] for r in rows})
    X = np.zeros((len(rows), len(names) + len(squares) + len(stacks) - 1))
    for i, r in enumerate(rows):
        X[i, :len(names)] = [*r["facts"].values(), r["fake"]]
        X[i, len(names) + squares.index(r["square"])] = 1
        if (k := stacks.index(r["stack"])):
            X[i, len(names) + len(squares) + k - 1] = 1
    y = np.array([r[column] for r in rows])
    ids = np.unique([r["game"] for r in rows], return_inverse=True)[1]
    n, k = ids.max() + 1, X.shape[1]
    solve = lambda w: np.linalg.lstsq((X * w[:, None]).T @ X, X.T @ (w * y), rcond=None)[0][:len(names)]
    rng = np.random.default_rng(0)
    point = solve(np.ones(len(rows)))
    boot = np.array([solve(np.bincount(rng.integers(n, size=n), minlength=n)[ids].astype(float)) for _ in range(draws)]) if draws else np.array([point, point])
    low, high = np.percentile(boot, [50 * (1 - level), 50 * (1 + level)], axis=0)
    return {m: {"cp": float(point[i]), "low": float(low[i]), "high": float(high[i])} for i, m in enumerate(names)}


def label(sign, a, b):
    def way(e):
        return 1 if e["low"] > 0 and e["cp"] >= 2 else -1 if e["high"] < 0 and e["cp"] <= -2 else 0
    x, y = way(a), way(b)
    return "PRICED" if x == y == sign else "AGAINST" if x == y == -sign else "NOT_SHOWN"


def analyze(data, gates, draws=DRAWS, pair=1):
    first, second = data
    level = 1 - .05 / 24
    fits = {c: {t: fit([r for r in rows if r["kind"] == t], "value", draws, level) for t in SIGNS} for c, rows in data.items()}
    linear = {t: fit([r for r in data[first] if r["kind"] == t], "psqt", 0, level) for t in SIGNS}
    fakes = {f"{c}{t}": fits[c][t]["FAKE"] for c in data for t in SIGNS}
    gates = {**gates, "G3": {"fake": fakes, "pass": all(-3 < e["low"] and e["high"] < 3 if pair == 1 else e["low"] < 0 < e["high"] for e in fakes.values())}}
    table = {}
    for t, signs in SIGNS.items():
        for name, sign in signs.items():
            has = [min(sum(r["facts"][name] == v for r in data[c] if r["kind"] == t) for v in (0, 1)) for c in data] if name not in COUNTS else [LEAST]
            a, b = (fits[c][t][name] for c in data)
            table[f"{t}:{name}"] = {first: a, second: b, "linear_part": linear[t][name]["cp"], "least_support": min(has), "textbook": sign,
                                    "status": "HOLD" if min(has) < LEAST or not all(g["pass"] for g in gates.values()) else label(sign, a, b)}
    return {"gates": gates, "concepts": table, "rows": {c: len(r) for c, r in data.items()},
            "mean_value": {t: float(np.mean([r["value"] for r in data[first] if r["kind"] == t])) for t in SIGNS}}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", type=Path)
    p.add_argument("net", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--pair", type=int, choices=(1, 2), default=1)
    a = p.parse_args()
    import chess
    import chess.pgn
    raw = a.net.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == NETWORK, "NETWORK_SHA")
    net, data, seen, checked, wrong = Network(raw), {}, set(), 0, 0
    for cohort, files in {**COHORTS, **(PAIR2 if a.pair == 2 else {})}.items():
        found, skip = {}, a.pair == 2 and cohort in COHORTS
        for name in files:
            with (a.source / "PgnMentor" / f"{name}.pgn").open(encoding="latin-1") as f:
                while (g := chess.pgn.read_game(f)) is not None:
                    moves = [m.uci() for m in g.mainline_moves()]
                    if not g.errors and "FEN" not in g.headers and len(moves) >= 40 and " ".join(moves) not in seen:
                        found[" ".join(moves)] = moves
        seen |= set(found)
        if skip:
            continue
        rows, used, wanted = [], 0, POSITIONS * a.pair
        for key, moves in sorted((hashlib.sha256(f"{SEED}|{t}".encode()).hexdigest(), m) for t, m in found.items()):
            board = chess.Board()
            for m in moves[:16 + int(key, 16) % (len(moves) - 16)]:
                board.push_uci(m)
            if board.is_check():
                continue
            new, value = pieces(net, board, key)
            if abs(value) > 400:
                continue
            if checked < 200:
                b = Board.parse(board.fen())
                t = T.transform(b, net.bias, net.w, net.psqt)
                want = (1000 * t["psqt"] + 1048 * forward(net.stacks[t["bucket"]], t["transform"])["scalar"][2]) * CP
                checked += 1; wrong += abs(want - value) > 1e-9
            rows += new
            used += 1
            if used == wanted:
                break
        require(POSITIONS <= used <= wanted, "COHORT")
        print("positions", cohort, used, flush=True)
        data[cohort] = rows
    gates = {"G1": {"pass": True}, "G2": {"boards": checked, "wrong": wrong, "pass": checked == 200 and wrong == 0}}
    result = {"schema": "c3x-concept-prices-v1", "network_sha256": NETWORK, "pair": a.pair, **analyze(data, gates, DRAWS, a.pair)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=1); f.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k != "gates"}, indent=0)[:200])
    for k, v in result["concepts"].items():
        print(f"{k:18s} {v['status']:10s}", *(f"{v[c]['cp']:+7.1f} [{v[c]['low']:+.1f},{v[c]['high']:+.1f}]" for c in data), f"linear {v['linear_part']:+.1f} n>={v['least_support']}")
    print(result["gates"], result["mean_value"], result["rows"])


if __name__ == "__main__":
    main()
