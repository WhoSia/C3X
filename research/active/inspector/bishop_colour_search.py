"""Does the network's price for a pawn on the bishop's colour survive search?

Preregistered 2026-12-23 (Claude) before any search or evaluation on these
positions; written after the result of bishop_colour_swap.py.

Background. On 3000 positions the network charges a bishop 4.5 cp more than a
knight for a step onto its colour, with obstruction controlled. Split after
the fact by piece count, the charge was about 5 cp with more than 20 pieces
and -0.4 [-3.7, 3.2] with at most 16. Textbooks say the reverse: a bad bishop
hurts most in the endgame. A static price could also be a shortcut that a
search corrects, and an endgame cost could be left to the search.

Same intervention and regression as bishop_colour_swap (y(B,N), covariates,
weights, cluster bootstrap), two outcomes per row: STATIC, the network value
as there, and SEARCH, the score of a search of the edited board, depth 12
(primary) and 6. Stock SF16, bench 2,593,605, Threads 1, Hash 16, new game per
search, no history. Scores in cp for the owner, clipped to +-1000; y clipped
to +-150 in both outcomes. Rooks are not searched.

Positions (frozen): twic1665g.zip, games with >= 40 plies in order of
SHA-256(SEED | moves), not among the games behind bishop_colour_swap. Odd hash:
group FEW, even: MANY. Eligible plies: >= 20, a bishop on the board, and at
most 16 (FEW) or more than 16 (MANY) pieces; index h mod count, bishop index
h // 1000 mod count. A step is used if all four boards are valid and check
free; a position if it has a usable step and |static| <= 300 cp for both
unstepped boards. First 1500 per group; below 800 a group is HOLD.

Gates (failure -> HOLD): G1 bench; G2 the first 20 positions searched twice
give identical scores; G3 hash-bit colour has a SAME coefficient at depth 12
whose interval contains a value in (-1, 1), in each group.

For each group and outcome, on the SAME coefficient of y(B,N):
  high end < 0 and point <= -1: COST; interval inside (-2, 2): NEGLIGIBLE;
  low end > 0 and point >= 1: BONUS; otherwise INCONCLUSIVE.
  A  MANY, SEARCH depth 12: COST means the price survives search.
  B  FEW, STATIC: NEGLIGIBLE confirms the exploratory split.
  D  FEW, SEARCH depth 12: COST with B NEGLIGIBLE means search supplies an
     endgame cost that the static network lacks.
  T  difference of the SAME coefficient, FEW minus MANY, STATIC (independent
     groups, bootstrap draws subtracted): low end > 0 FADES_WITH_PIECES; high
     end < 0 GROWS; else INCONCLUSIVE.
Descriptive: depth 6; MOB_B in every cell; ratio SEARCH / STATIC.

Second cohort (added 2026-12-23 after the first run, before any search on it).
The first run ended in HOLD: only 506 MANY and 131 FEW positions passed, below
the 800 required. Its numbers were seen: STATIC SAME was -4.2 [-5.3, -3.3] in
MANY and -5.5 [-9.3, -2.0] in FEW, which speaks against the exploratory split
that motivated B and T. With --cohort 2 the rules above are unchanged except:
all games with >= 40 plies; per game and group every eligible ply at least 8
after the previous one; bishop index from h = SHA-256(SEED | moves | ply);
positions in order of h, first 4000 per group, positions of the first run
excluded (first 4 FEN fields and bishop square). Several positions share a
game, so the game is the cluster and the unit of weight; 800 games per group
are required. Depth 12 only. Games behind bishop_colour_swap are included;
STATIC is also reported without them.

Scope: one engine, short searches, edited real positions. Not game results.
"""
import argparse
import hashlib
import io
import json
import re
import subprocess
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

import bishop_colour_swap as S
import nnue_transformer as T
from castling_decision_ladder import TWIC, games
from harness.c3x_rule_oracle import Board
from inspector import NETWORK, require
from nnue_stacks import forward

SEED, PER_GROUP, LEAST, DEPTHS = "C3X-bishop-search-20261223", 1500, 800, (6, 12)
PER_GROUP2, SPACING, DEPTHS2 = 4000, 8, (12,)
GROUPS = ("MANY", "FEW")


def position(moves):
    """(key, group, board, bishop square) or None; outcome-blind."""
    import chess
    key = hashlib.sha256(f"{SEED}|{' '.join(moves)}".encode()).hexdigest()
    h = int(key, 16)
    if len(moves) < 40:
        return None
    group, board, eligible = GROUPS[h % 2], chess.Board(), []
    for ply, m in enumerate(moves):
        if ply >= 20 and board.bishops and (chess.popcount(board.occupied) <= 16) == (group == "FEW"):
            eligible.append(ply)
        board.push_uci(m)
    if not eligible:
        return None
    board = chess.Board()
    for m in moves[:eligible[h % len(eligible)]]:
        board.push_uci(m)
    bishops = sorted(chess.SquareSet(board.bishops))
    return key, group, board, bishops[h // 1000 % len(bishops)]


def positions2(moves):
    """Every spaced eligible ply of one game: (h, (game key, group, board, bishop))."""
    import chess
    text, board, last = " ".join(moves), chess.Board(), dict.fromkeys(GROUPS, -SPACING)
    game = hashlib.sha256(f"{SEED}|{text}".encode()).hexdigest()
    if len(moves) < 40:
        return
    for ply, m in enumerate(moves):
        group = "FEW" if chess.popcount(board.occupied) <= 16 else "MANY"
        if ply >= 20 and board.bishops and ply - last[group] >= SPACING:
            last[group] = ply
            h = hashlib.sha256(f"{SEED}|{text}|{ply}".encode()).hexdigest()
            bishops = sorted(chess.SquareSet(board.bishops))
            yield h, (game, group, board.copy(stack=False), bishops[int(h, 16) % len(bishops)])
        board.push_uci(m)


def identity(found):
    return " ".join(found[2].fen().split()[:4]), found[3]


def boards(board, b):
    """Base boards and usable steps for bishop and knight, or None."""
    base = {p: S.edited(board, b, p) for p in "BN"}
    if None in base.values():
        return None
    usable = [(s, after) for s in S.steps(board, b) if None not in (after := {p: S.edited(board, b, p, s) for p in "BN"}).values()]
    return (base, usable) if usable else None


def measure(found, score):
    """Rows with y per outcome; score(board) -> {outcome: cp for side to move}."""
    key, group, board, b = found
    base, usable = boards(board, b)
    sign = 1 if board.turn == board.color_at(b) else -1
    before = {p: score(x) for p, x in base.items()}
    out = []
    for step, after in usable:
        end = {p: score(x) for p, x in after.items()}
        g0, g1 = S.geometry(base["B"], b, step[0]), S.geometry(after["B"], b, step[1])
        out.append({"position": key, "group": group, "x": {k: g1[k] - g0[k] for k in g0},
                    "y": {k: float(np.clip(sign * ((end["B"][k] - before["B"][k]) - (end["N"][k] - before["N"][k])), -150, 150)) for k in before["B"]}})
    return out


def label(e):
    if e["high"] < 0 and e["cp"] <= -1:
        return "COST"
    if -2 < e["low"] and e["high"] < 2:
        return "NEGLIGIBLE"
    return "BONUS" if e["low"] > 0 and e["cp"] >= 1 else "INCONCLUSIVE"


def difference(few, many, draws):
    """SAME coefficient FEW minus MANY, STATIC, independent position bootstraps."""
    X = [S.design(r) for r in (few, many)]
    both = [boot(r, np.array([q["y"]["STATIC"] for q in r]), x, draws, i) for i, (r, x) in enumerate(zip((few, many), X))]
    d = both[0][1] - both[1][1]
    return {"cp": both[0][0] - both[1][0], "low": float(np.percentile(d, 2.5)), "high": float(np.percentile(d, 97.5))}


def boot(rows, y, X, draws, seed):
    names, ids = np.unique([r["position"] for r in rows], return_inverse=True)
    w, rng = 1 / np.bincount(ids)[ids], np.random.default_rng(seed)
    solve = lambda v: np.linalg.lstsq(X * np.sqrt(v)[:, None], y * np.sqrt(v), rcond=None)[0][1]
    return float(solve(w)), np.array([solve(w * np.bincount(rng.integers(len(names), size=len(names)), minlength=len(names))[ids]) for _ in range(draws)])


def analyze(rows, gates, draws=S.DRAWS):
    split = {g: [r for r in rows if r["group"] == g] for g in GROUPS}
    outcomes = list(rows[0]["y"])
    fits, size, fake = {}, {}, {}
    for g, part in split.items():
        X = S.design(part)
        size[g] = {"positions": len({r["position"] for r in part}), "steps": len(part)}
        fits[g] = {k: {n: e for n, e in S.fit(part, np.array([r["y"][k] for r in part]), X, draws).items() if n in ("SAME", "MOB_B")} for k in outcomes}
        F = X.copy()
        F[:, 1] *= [1 if int(r["position"][0], 16) % 2 else -1 for r in part]
        fake[g] = S.fit(part, np.array([r["y"]["DEPTH_12"] for r in part]), F, draws)["SAME"]
    gates = {**gates, "G3": {"fake": fake, "pass": all(e["low"] < 1 and e["high"] > -1 for e in fake.values())}}
    t = difference(split["FEW"], split["MANY"], min(draws, 1000))
    v = {"A": label(fits["MANY"]["DEPTH_12"]["SAME"]), "B": label(fits["FEW"]["STATIC"]["SAME"]), "D": label(fits["FEW"]["DEPTH_12"]["SAME"]),
         "T": "FADES_WITH_PIECES" if t["low"] > 0 else "GROWS" if t["high"] < 0 else "INCONCLUSIVE"}
    low = {g for g in GROUPS if size[g]["positions"] < LEAST}
    for k, needs in (("A", {"MANY"}), ("B", {"FEW"}), ("D", {"FEW"}), ("T", set(GROUPS))):
        if needs & low or not all(g["pass"] for g in gates.values()):
            v[k] = "HOLD"
    return {"gates": gates, "size": size, "verdicts": v, "fits": fits, "T": t}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("twic", "net", "stockfish"):
        p.add_argument(name, type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--cohort", type=int, choices=(1, 2), default=1)
    a = p.parse_args()
    import chess.engine
    raw, net = a.twic.read_bytes(), a.net.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == TWIC, "TWIC_SHA")
    require(hashlib.sha256(net).hexdigest() == NETWORK, "NETWORK_SHA")
    nodes = int(re.search(r"Nodes searched\s*:\s*(\d+)", subprocess.run([str(a.stockfish), "bench"], capture_output=True, text=True).stderr).group(1))
    require(nodes == 2593605, "BENCH")
    _, bias, w, psqt, stacks = T.parameters(net)

    def static(x):
        t = T.transform(Board.parse(x.fen()), bias, w, psqt)
        return (1000 * t["psqt"] + 1048 * forward(stacks[t["bucket"]], t["transform"])["scalar"][2]) * S.CP

    text = zipfile.ZipFile(io.BytesIO(raw)).read("twic1665.pgn").decode("latin-1")
    everything = list(games(io.StringIO(text)))
    old, count = set(), 0
    # Replays the first selection far enough to cover it: usable or not.
    for key, m in sorted((hashlib.sha256(f"{S.SEED}|{' '.join(m)}".encode()).hexdigest(), m) for m in everything):
        found = S.position(m)
        old.add(" ".join(m))
        if found:
            base = {q: S.edited(found[1], found[2], q) for q in "BNR"}
            count += None not in base.values() and any(None not in [S.edited(found[1], found[2], q, s) for q in "BNR"] for s in S.steps(found[1], found[2]))
        if count == S.POSITIONS:
            break
    roots = {g: [] for g in GROUPS}
    for key, m in sorted((hashlib.sha256(f"{SEED}|{' '.join(m)}".encode()).hexdigest(), m) for m in everything if " ".join(m) not in old):
        found = position(m)
        if found and len(roots[found[1]]) < PER_GROUP and (pair := boards(found[2], found[3])) and all(abs(static(x)) <= 300 for x in pair[0].values()):
            roots[found[1]].append(found)
    depths = DEPTHS
    if a.cohort == 2:
        depths, seen = DEPTHS2, {identity(f) for part in roots.values() for f in part}
        roots = {g: [] for g in GROUPS}
        pool2 = {h: f for m in {" ".join(m): m for m in everything}.values() for h, f in positions2(m)}
        for h in sorted(pool2):
            found = pool2[h]
            if len(roots[found[1]]) < PER_GROUP2 and identity(found) not in seen and (pair := boards(found[2], found[3])) and all(abs(static(x)) <= 300 for x in pair[0].values()):
                seen.add(identity(found))
                roots[found[1]].append(found)
    exposed = {hashlib.sha256(f"{SEED}|{m}".encode()).hexdigest() for m in old}
    print({g: len(r) for g, r in roots.items()}, flush=True)

    def work(part):
        out = []
        with chess.engine.SimpleEngine.popen_uci(str(a.stockfish)) as engine:
            engine.configure({"Threads": 1, "Hash": 16})

            def score(x):
                got = {"STATIC": static(x)}
                for d in depths:
                    info = engine.analyse(x, chess.engine.Limit(depth=d), game=object())
                    got[f"DEPTH_{d}"] = int(np.clip(info["score"].pov(x.turn).score(mate_score=100000), -1000, 1000))
                return got
            for i, found in enumerate(part):
                out.append(measure(found, score))
                if i % 250 == 249:
                    print("DONE", i + 1, flush=True)
        return out
    jobs = [f for g in GROUPS for f in roots[g]]
    with ThreadPoolExecutor(a.jobs) as pool:
        parts = list(pool.map(work, [jobs[i::a.jobs] for i in range(a.jobs)]))
        again = list(pool.map(work, [jobs[:20]]))[0]
    first = [parts[i % a.jobs][i // a.jobs] for i in range(20)]
    rows = [r for part in parts for chunk in part for r in chunk]
    gates = {"G1": {"bench": nodes, "pass": True}, "G2": {"pass": first == again}}
    result = {"schema": "c3x-bishop-colour-search-v1", "network_sha256": NETWORK, "engine_sha256": hashlib.sha256(a.stockfish.read_bytes()).hexdigest(), "cohort": a.cohort, **analyze(rows, gates)}
    if a.cohort == 2:
        result["static_unexposed_games"] = {}
        for g in GROUPS:
            part = [r for r in rows if r["group"] == g and r["position"] not in exposed]
            fit = S.fit(part, np.array([r["y"]["STATIC"] for r in part]))
            result["static_unexposed_games"][g] = {"games": len({r["position"] for r in part}), "steps": len(part), "SAME": fit["SAME"]}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": rows}, f, sort_keys=True); f.write("\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
