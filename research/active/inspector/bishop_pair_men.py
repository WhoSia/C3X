"""Is losing the bishop pair worth a word, and does that depend on how empty the board is?

Preregistered 2026-12-28 (Claude) before any evaluation of these positions. Target:
Mechanistic features. Sentence at stake: `story` says "White loses the bishop pair" of
any position, although PAIR_AND_FILE_20261224 did not show that the partner's colour
brings anything on average. Exploratory there: +33 and +35 cp with at most 16 men,
nothing with more. A learner could read "loses the bishop pair" only where it counts.

What is changed. One side has two minor pieces, on x and y, and no bishop elsewhere.
Bishop or knight is put on each of the two squares; nothing else moves, no man leaves
the board:
    I = E(B,B) - E(B,N) - E(N,B) + E(N,N), owner's view.
What a bishop is worth instead of a knight on x, and on y, cancels. I is what the two
bishops bring together. (The study before took a man off and compared bishops of one
colour with bishops of two; this is the pair against bishop and knight, as in the words.)
  PAIR   the side really has two bishops, x and y of different colours
  APART  it really has bishop and knight or two knights, x and y of different colours
  ALIKE  the same with x and y of one colour: two bishops that share their squares.
         Control for APART: same kind of game, same swap, no pair
Bands by men on the board: FEW <= 16, MID 17 to 24, MANY >= 25. All four boards valid,
mover not in check, no castling rights. One case per kind, band and game: up to 24 plies
>= 16 in the order of a hash, the first with a case; the squares by hash.

Games: rozim/ChessData aaadf90e, PgnMentor, files read by no earlier study. Cohort 1
Karjakin, Grischuk, Ponomariov, Dreev; cohort 2 Nakamura, Seirawan, Vaganian, Nunn,
Speelman, without games of cohort 1. Games with a player of the study before (Leko,
Svidler, Gelfand, Bareev, Kramnik, Short, Morozevich) are left out. Standard start, no
errors, >= 40 plies.

1. Network. Static evaluation of SF16, nominal cp, 99% bootstrap intervals (5000).
   A band is SHOWN if in both cohorts PAIR has low end > 0 and mean >= 5 cp, and APART
   minus ALIKE has low end > 0. NEGLIGIBLE if in both cohorts the high end of PAIR is
   < 5 cp. Otherwise NOT_SHOWN.
   GROWS if PAIR in FEW minus PAIR in MANY has low end > 0 in both cohorts.
2. Search. The first 1000 PAIR cases of each band (order by game hash, both cohorts) are
   searched on all four boards at depth 12 by SF16 and SF17.1 (one thread, 16 MiB, new
   game each). Cases with a mate or |score| >= 1000 cp on a board are left out and
   counted. An engine CONFIRMS a band if the mean I has a 99% low end > 0 and is >= 5 cp.
Gates (else HOLD): network SHA-256; 200 boards equal to the audited evaluation; I = 0 in
the accumulators and <= 2 raw units in the piece-square part; >= 200 cases of every kind
per band and cohort; >= 300 searched cases per band and engine; bench 2,593,605 and
2,030,154; five cases searched twice with the same result.

Use fixed in advance. c3x_scene_facts.shape_words says that a side loses or keeps the
bishop pair only if the end of the line lies in a band that is SHOWN and confirmed by
both engines. HOLD changes nothing.
Descriptive, no rule: share of searched PAIR cases with I > 0 and with I >= 20 cp, i.e.
how often the average is true of one position; share of all sampled positions in which
exactly one side has the pair, by band.
Scope: an average over positions; not a reason in one position. A swapped minor piece
may stand where no game would put it, equally so for ALIKE. Bands differ in much besides
the number of men (queens, pawns); GROWS names a tendency, not its cause.
Support was counted before this commit, without evaluating a board: PAIR in FEW, MID,
MANY 762, 5324, 11228 and 619, 5111, 10896 cases, APART 1457, 7665, 7245 and 1282, 7358, 6930, ALIKE
1470, 7704, 7271 and 1289, 7337, 7022.
"""
import argparse
import hashlib
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

import loose_units as L
import nnue_transformer as T
from harness.c3x_rule_oracle import Board
from inspector import NETWORK, require
from nnue_stacks import forward

SEED, DRAWS, PLIES, LEAST, SEARCHED, LEAST_SEARCHED, DEPTH, LIMIT = "C3X-bishop-pair-men-20261228", 5000, 24, 200, 1000, 300, 12, 1000
COHORTS = {"1": ("Karjakin", "Grischuk", "Ponomariov", "Dreev"), "2": ("Nakamura", "Seirawan", "Vaganian", "Nunn", "Speelman")}
BEFORE = re.compile(r"^(Leko|Svidler|Gelfand|Bareev|Kramnik|Short|Morozevich)\b", re.I)
KINDS, BANDS = ("PAIR", "APART", "ALIKE"), ("FEW", "MID", "MANY")
BENCH = {"sf16": 2593605, "sf171": 2030154}
sha = lambda *x: int(hashlib.sha256("|".join(map(str, x)).encode()).hexdigest(), 16)


def band(men):
    return "FEW" if men <= 16 else "MID" if men <= 24 else "MANY"


def cases(board, key):
    """{kind: case} of one position. FENs in the order BB, BN, NB, NN."""
    import chess
    base = chess.Board(board.fen())
    base.castling_rights, base.ep_square = 0, None
    fine = lambda b: b.is_valid() and not b.is_check()
    if not fine(base):
        return {}
    light = lambda s: bool(chess.BB_LIGHT_SQUARES >> s & 1)
    pool = {k: [] for k in KINDS}
    for c in chess.COLORS:
        bishops, knights = sorted(base.pieces(chess.BISHOP, c)), sorted(base.pieces(chess.KNIGHT, c))
        if len(bishops) == 2:
            pairs = [tuple(bishops)]
        elif len(bishops) == 1:
            pairs = [(bishops[0], n) for n in knights]
        elif not bishops:
            pairs = [(a, b) for i, a in enumerate(knights) for b in knights[i + 1:]]
        else:
            pairs = []
        for x, y in pairs:
            apart = light(x) != light(y)
            kind = ("PAIR" if apart else None) if len(bishops) == 2 else "APART" if apart else "ALIKE"
            if kind:
                pool[kind].append((c, x, y))
    out, men = {}, len(base.piece_map())
    for kind, found in pool.items():
        for c, x, y in sorted(found, key=lambda p: sha(SEED, key, kind, *p)):
            boards = []
            for a, b in ((chess.BISHOP, chess.BISHOP), (chess.BISHOP, chess.KNIGHT), (chess.KNIGHT, chess.BISHOP), (chess.KNIGHT, chess.KNIGHT)):
                w = base.copy(stack=False)
                w.set_piece_at(x, chess.Piece(a, c)); w.set_piece_at(y, chess.Piece(b, c))
                boards.append(w)
            if all(map(fine, boards)):
                out[kind] = {"game": key[:16], "kind": kind, "band": band(men), "men": men, "stack": (men - 1) // 4, "owner_moves": c == base.turn, "real": base.fen(),
                             "x": chess.square_name(x), "y": chess.square_name(y), "fens": [w.fen() for w in boards]}
                break
    return out


def one_sided(board):
    """Exactly one side has bishops on both colours."""
    import chess
    has = [all(board.pieces(chess.BISHOP, c) & m for m in (chess.BB_LIGHT_SQUARES, chess.BB_DARK_SQUARES)) for c in chess.COLORS]
    return has[0] != has[1]


def boot(values, seed, draws=DRAWS):
    v, rng = np.asarray(values, float), np.random.default_rng(seed)
    return np.array([v[rng.integers(len(v), size=len(v))].mean() for _ in range(draws)])


def spread(mean, means, n):
    low, high = np.percentile(means, [.5, 99.5])
    return {"cp": float(mean), "low": float(low), "high": float(high), "cases": n}


def estimate(rows, draws=DRAWS):
    """Static estimates of one cohort."""
    get = lambda k, b: [r["cp"] for r in rows if r["kind"] == k and r["band"] == b]
    out, kept = {}, {}
    for b in BANDS:
        out[b] = {}
        for i, k in enumerate(KINDS):
            v = get(k, b)
            if not v:
                return None
            kept[k, b] = np.mean(v), boot(v, 10 * i + BANDS.index(b), draws), len(v)
            out[b][k] = spread(*kept[k, b])
        p, q = kept["APART", b], kept["ALIKE", b]
        out[b]["COLOUR"] = spread(p[0] - q[0], p[1] - q[1], min(p[2], q[2]))
    p, q = kept["PAIR", "FEW"], kept["PAIR", "MANY"]
    out["FEW_MINUS_MANY"] = spread(p[0] - q[0], p[1] - q[1], min(p[2], q[2]))
    return out


def searched(rows, engine, draws=DRAWS):
    """Per band: mean interaction in the search of one engine."""
    out = {}
    for b in BANDS:
        mine = [r for r in rows if r["band"] == b and r.get("search", {}).get(engine)]
        v = [r["search"][engine]["cp"] for r in mine if r["search"][engine]["cp"] is not None]
        if not v:
            out[b] = None
            continue
        s = spread(np.mean(v), boot(v, 100 + BANDS.index(b), draws), len(v))
        out[b] = {**s, "left_out": len(mine) - len(v), "median": float(np.median(v)), "above_0": float(np.mean(np.array(v) > 0)), "from_20": float(np.mean(np.array(v) >= 20)),
                  "confirms": "HOLD" if len(v) < LEAST_SEARCHED else bool(s["low"] > 0 and s["cp"] >= 5)}
    return out


def analyze(cohorts, gates, draws=DRAWS):
    support = {c: {b: {k: sum(r["kind"] == k and r["band"] == b for r in rows) for k in KINDS} for b in BANDS} for c, rows in cohorts.items()}
    static = {c: estimate(rows, draws) for c, rows in cohorts.items()}
    everything = [r for rows in cohorts.values() for r in rows]
    engines = {e: searched(everything, e, draws) for e in BENCH}
    ok = all(g["pass"] for g in gates.values()) and None not in static.values()
    verdict, told = {}, {}
    for b in BANDS:
        if not ok or min(n for s in support.values() for n in s[b].values()) < LEAST:
            verdict[b] = told[b] = "HOLD"
            continue
        e = [s[b] for s in static.values()]
        verdict[b] = ("SHOWN" if all(x["PAIR"]["low"] > 0 and x["PAIR"]["cp"] >= 5 and x["COLOUR"]["low"] > 0 for x in e)
                      else "NEGLIGIBLE" if all(x["PAIR"]["high"] < 5 for x in e) else "NOT_SHOWN")
        c = [s[b]["confirms"] if s[b] else "HOLD" for s in engines.values()]
        told[b] = "HOLD" if "HOLD" in c else verdict[b] == "SHOWN" and all(c)
    grows = "HOLD" if "HOLD" in verdict.values() else "GROWS" if all(s["FEW_MINUS_MANY"]["low"] > 0 for s in static.values()) else "NOT_SHOWN"
    return {"gates": {**gates, "support": support}, "verdict": verdict, "grows": grows, "told": told, "static": static, "search": engines}


def collect(source):
    import chess
    import chess.pgn
    seen, out, survey = set(), {}, {}
    for cohort, names in COHORTS.items():
        games = {}
        for name in names:
            with (source / f"{name}.pgn").open(encoding="latin-1") as f:
                while (g := chess.pgn.read_game(f)) is not None:
                    if any(BEFORE.match(g.headers.get(s, "").strip()) for s in ("White", "Black")):
                        continue
                    moves = [m.uci() for m in g.mainline_moves()]
                    if not g.errors and "FEN" not in g.headers and len(moves) >= 40 and " ".join(moves) not in seen:
                        games[" ".join(moves)] = moves
        seen |= set(games)
        out[cohort], survey[cohort] = [], {b: [0, 0] for b in BANDS}
        for text, moves in games.items():
            key, board, at = f"{sha(SEED, text):064x}", chess.Board(), {}
            wanted = sorted(range(16, len(moves)), key=lambda p: sha(SEED, key, p))[:PLIES]
            for i, m in enumerate(moves[:max(wanted) + 1]):
                if i in wanted:
                    at[i] = board.copy(stack=False)
                board.push_uci(m)
            count = survey[cohort][band(len(at[wanted[0]].piece_map()))]
            count[0] += one_sided(at[wanted[0]]); count[1] += 1
            got = {}
            for p in wanted:
                for kind, c in cases(at[p], key).items():
                    got.setdefault((kind, c["band"]), {**c, "ply": p})
            out[cohort] += got.values()
        print(cohort, len(games), {b: {k: sum(r["kind"] == k and r["band"] == b for r in out[cohort]) for k in KINDS} for b in BANDS}, "one-sided pair", survey[cohort], flush=True)
    return out, survey


class Uci:
    """One engine process, interactive, a new game for every board."""
    def __init__(self, path):
        self.p = subprocess.Popen([str(path)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, cwd=Path(path).parent)
        self.ask("uci", "uciok")
        self.say("setoption name Threads value 1"); self.say("setoption name Hash value 16")

    def say(self, line):
        self.p.stdin.write(line + "\n"); self.p.stdin.flush()

    def ask(self, line, end):
        self.say(line)
        got = []
        while True:
            x = self.p.stdout.readline()
            require(bool(x), "ENGINE_DIED")
            got.append(x)
            if x.startswith(end):
                return got

    def score(self, fen):
        """Centipawns for the side to move at the last completed depth, None for mate."""
        self.say("ucinewgame"); self.ask("isready", "readyok"); self.say(f"position fen {fen}")
        last = [x for x in self.ask(f"go depth {DEPTH}", "bestmove") if " score " in x and "bound" not in x][-1]
        m = re.search(r"score cp (-?\d+)", last)
        return int(m.group(1)) if m else None

    def close(self):
        self.say("quit"); self.p.wait()


def search_case(engine, case):
    s = [engine.score(f) for f in case["fens"]]
    if any(x is None or abs(x) >= LIMIT for x in s):
        return {"scores": s, "cp": None}
    return {"scores": s, "cp": (1 if case["owner_moves"] else -1) * int(np.array(s) @ L.SIGN)}


def bench(path):
    r = subprocess.run([str(path), "bench"], capture_output=True, text=True, cwd=Path(path).parent)
    return int(re.search(r"Nodes searched\s*:\s*(\d+)", r.stderr + r.stdout).group(1))


def search_all(path, rows):
    def part(k):
        e = Uci(path)
        got = [(i, search_case(e, r)) for i, r in enumerate(rows) if i % 2 == k]
        e.close()
        return got
    with ThreadPoolExecutor(2) as pool:
        return [r for _, r in sorted(sum(pool.map(part, (0, 1)), []), key=lambda x: x[0])]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", type=Path, help="folder with the PgnMentor files")
    p.add_argument("--net", type=Path)
    p.add_argument("--sf16", type=Path)
    p.add_argument("--sf171", type=Path)
    p.add_argument("--output", type=Path)
    p.add_argument("--support", action="store_true", help="count cases and stop, no evaluation")
    a = p.parse_args()
    rows, survey = collect(a.source)
    if a.support:
        return
    raw = a.net.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == NETWORK, "NETWORK_SHA")
    net = L.Net(raw)
    checked = wrong = acc = psqt = 0
    for mine in rows.values():
        for i, r in enumerate(mine):
            c = L.Case(net, r)
            r["cp"], acc, psqt = float(c.full), max(acc, c.acc), max(psqt, abs(c.psqt))
            if i < 100:
                t = T.transform(Board.parse(r["fens"][0]), net.bias, net.w, net.psqt)
                checked += 1
                wrong += t["bucket"] != r["stack"] or forward(net.stacks[t["bucket"]], t["transform"])["scalar"][2] != int(c.base[0])
    gates = {"parity": {"checked": checked, "wrong": wrong, "pass": checked == 200 and not wrong}, "linear": {"accumulator": acc, "psqt": psqt, "pass": acc == 0 and psqt <= 2}}
    print("static done", gates, flush=True)
    everything = sorted((r for mine in rows.values() for r in mine if r["kind"] == "PAIR"), key=lambda r: r["game"])
    chosen = [r for b in BANDS for r in [r for r in everything if r["band"] == b][:SEARCHED]]
    for name, path in (("sf16", a.sf16), ("sf171", a.sf171)):
        got = search_all(path, chosen)
        again = search_all(path, chosen[:5])
        for r, s in zip(chosen, got):
            r.setdefault("search", {})[name] = s
        nodes = bench(path)
        gates[name] = {"bench": nodes, "repeat": again == got[:5], "pass": nodes == BENCH[name] and again == got[:5]}
        print(name, gates[name], flush=True)
    result = {"schema": "c3x-bishop-pair-men-v1", **analyze(rows, gates), "survey": survey}
    text = json.dumps({**result, "rows": rows})
    with a.output.open("x", encoding="utf-8") as f:
        f.write(text)
    print(json.dumps(result, indent=1))
    print("sha256", hashlib.sha256(text.encode()).hexdigest())


if __name__ == "__main__":
    main()
