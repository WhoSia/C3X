"""Does forbidding an aim explain comparisons that no single move explains?

Preregistered 2026-12-23 (Claude) before any search on the selected pairs.
Target: Search and planning. Learner sentence at stake: "A is better than B
because after B the pawn on d5 falls, whichever piece takes it", where today
the answer is "no single move explains this".

The first survey (REASON_COVERAGE_20261223) left 24 of 80 separated pairs
without a reason. Reading them suggested substitutes: another piece makes the
same capture, the attacker has a second square. product/c3x_aims.py forbids the
aim: every capture on one square by one side, or every move of one piece. A
wider ban removes more, so it must beat an equal ban aimed elsewhere.

Pairs (frozen): rozim/ChessData aaadf90e, PgnMentor tournament files Dortmund*,
Linares*, WijkaanZee*, Tilburg* (master games at classical time control, not
read by any earlier study), dated 1990 or later, standard start, no errors,
>= 30 plies. Order, position, groups ERROR and CLOSE, depth 11 and centipawn
windows as in reason_coverage.py, new seed, first 75 of each group.

For every separated pair, at depths 12-15 and with the bands of the product:
the four single-move families, four aims, one control per aim (same side, same
kind of ban, another target chosen by hash), three clock placebos. EXPLAINS
means at most half of the gap left at every depth and a shift beyond noise at
every depth (the rule as corrected today, before this study).

Gates (failure -> HOLD): G1 bench 2,593,605. G2 the engine passes the
capability probes for moves and aims; the stock engine is refused by both and
the engine before the aim switch by the second. G3 first five pairs repeated
identically. V at most .05 of >= 60 placebos named (EXPLAINS or CONTRIBUTES).
Support: >= 60 separated pairs and >= 15 of them without a single-move reason.

Per separated pair: SINGLE, AIM, CONTROL = some option of that kind EXPLAINS.
  A  added share = mean(AIM and not SINGLE); added by control = mean(CONTROL
     and not SINGLE); D = their paired difference, 95% pair bootstrap.
     ADDS: low end of D > 0 and added share >= .05. CLOSED: high end of D <
     .05. Otherwise INCONCLUSIVE.
  S  controls that EXPLAIN / controls run. Above .10: bans of this width name
     reasons too easily, and nothing goes into the product whatever A says.
  F  each aim family minus its own control, share of separated pairs, 98.75%
     interval (four tests). Only families with low end > 0 may be offered.
Product use needs ADDS, S <= .10 and F. Then the text must say what was
forbidden. Without it the aims stay a research tool and `why` is unchanged.
Reported without a rule: coverage of single moves on this second source beside
the first (56 of 80 by the old average rule, 50 of 80 by the corrected one).

Scope: SF16, these depths, no game history, no learner. EXPLAINS is about the
engine's gap. Bans also stop later, unrelated captures on the same square.
"""
import argparse
import hashlib
import json
import re
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import reason_coverage as C
import c3x_aims as A
import c3x_reason_check as R
import castling_claim_fresh as F

SEED, PER_GROUP = "C3X-aim-coverage-20261223", 75
FILES = ("Dortmund", "Linares", "WijkaanZee", "Tilburg")
is_ = lambda x: int(bool(x) and x["status"] == "EXPLAINS")


def games(folder):
    import chess.pgn
    out = {}
    for path in sorted(p for name in FILES for p in folder.glob(f"{name}[0-9]*.pgn")):
        with path.open(encoding="latin-1") as f:
            while (g := chess.pgn.read_game(f)) is not None:
                year = g.headers.get("Date", "")[:4]
                if g.errors or "FEN" in g.headers or not year.isdigit() or int(year) < 1990:
                    continue
                moves = [m.uci() for m in g.mainline_moves()]
                if len(moves) >= 30:
                    out[" ".join(moves)] = moves
    return list(out.values())


def with_aims(make, exe, root, depths=R.DEPTHS):
    import chess
    row = C.run(make, exe, root, depths)
    if row["status"] != "SEPARATED":
        return row
    pair, done = [row["better"], row["worse"]], {}

    def ban(item):
        if item is None:
            return None
        key = tuple(item)
        done[key] = done.get(key) or R.blocked_gaps(make, root["fen"], pair, key, depths)
        return {"blocked_cp": done[key], **R.judge(row["gap_cp"], done[key], row["bands_cp"])}
    row["aims"], row["aim_controls"] = {}, {}
    for i, (family, aim) in enumerate(A.aims(chess.Board(root["fen"]), *row["lines"]).items()):
        other = A.control(family, aim, int(root["case"][12 + 8 * i:20 + 8 * i], 16))
        row["aims"][family] = {k: aim[k] for k in ("side", "square", "piece", "ply", "fen", "line")} | ban(aim["codes"])
        row["aim_controls"][family] = other and {"first": other[0], **ban(other)}
    return row


def analyze(rows, gates, draws=10000):
    base = C.analyze(rows, gates, draws)
    done = [r for r in rows if r["status"] == "SEPARATED"]
    single = [int(any(is_(x) for x in r["reasons"].values())) for r in done]
    any_of = lambda key: [int(any(is_(x) for x in r[key].values())) for r in done]
    aim, ctrl = any_of("aims"), any_of("aim_controls")
    added, by_control = [a * (1 - s) for a, s in zip(aim, single)], [c * (1 - s) for c, s in zip(ctrl, single)]
    d = C.interval([a - c for a, c in zip(added, by_control)], draws)
    support = len(done) >= 60 and single.count(0) >= 15
    valid = support and base["V"]["status"] == "BAND_VALID" and all(g["pass"] for g in gates.values())
    share = sum(added) / len(done) if done else 0
    status = "HOLD" if not valid else "ADDS" if d["low"] > 0 and share >= .05 else "CLOSED" if d["high"] < .05 else "INCONCLUSIVE"
    ran = [x for r in done for x in r["aim_controls"].values() if x]
    specific = {"explains": sum(map(is_, ran)), "controls": len(ran)}
    specific["pass"] = bool(ran) and specific["explains"] <= .1 * len(ran)
    families = {}
    for f in A.FAMILIES:
        got, other = [is_(r["aims"].get(f)) for r in done], [is_(r["aim_controls"].get(f)) for r in done]
        e = interval_9875([g - o for g, o in zip(got, other)], draws)
        families[f] = {"proposed": sum(f in r["aims"] for r in done), "explains": sum(got), "control_explains": sum(other), "difference": e,
                       "adds_to_single": sum(g * (1 - s) for g, s in zip(got, single)), "offer": bool(valid and status == "ADDS" and specific["pass"] and e["low"] > 0)}
    return {"single": base, "A": {"status": status, "separated": len(done), "single": sum(single), "aim": sum(aim), "control": sum(ctrl), "added": sum(added),
                                  "added_by_control": sum(by_control), "difference": d, "support": support}, "S": specific, "F": families}


def interval_9875(values, draws):
    import random
    if not values:
        return {"mean": None, "low": None, "high": None}
    rng = random.Random(0)
    means = sorted(sum(rng.choices(values, k=len(values))) / len(values) for _ in range(draws))
    return {"mean": sum(values) / len(values), "low": means[int(.00625 * draws)], "high": means[int(.99375 * draws) - 1]}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", type=Path, help="folder with the tournament files")
    for name in ("engine", "before", "stock"):
        p.add_argument(name, type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--checkpoint", type=Path, required=True)
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    import chess
    import chess.engine
    from c3x_explain_two_moves import evaluation_profile
    nodes = int(re.search(r"Nodes searched\s*:\s*(\d+)", subprocess.run([str(a.engine), "bench"], capture_output=True, text=True).stderr).group(1))
    probe = {"moves": R.capability(a.engine)["pass"], "aims": A.capability(a.engine)["pass"],
             "stock_refused": not R.capability(a.stock)["pass"] and not A.capability(a.stock)["pass"], "before_refused": not A.capability(a.before)["pass"]}
    gates = {"G1": {"bench": nodes, "pass": nodes == 2593605}, "G2": {**probe, "pass": all(probe.values())}}
    if not all(g["pass"] for g in gates.values()):
        raise ValueError("ENGINE_GATE")
    make = R.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))
    roots, seen = {g: [] for g in C.GROUPS}, set()
    with make() as (engine, _):
        for key, moves in sorted((C.key_of(SEED, m), m) for m in games(a.source)):
            found = C.candidate(moves, key)
            if found is None or found[0].rsplit(" ", 2)[0] in seen:
                continue
            board, played = chess.Board(found[0]), found[1]
            seen.add(found[0].rsplit(" ", 2)[0])
            top = engine.analyse(board, chess.engine.Limit(depth=C.DEPTH), multipv=2, game=object())
            best, other = ((i["pv"][0].uci(), i["score"].pov(board.turn).score()) for i in top)
            cp = best[1] if played == best[0] else R.observe(engine, found[0], [chess.Move.from_uci(played)], C.DEPTH)["cp"]
            got = C.classify(best, other, played, cp)
            if got and len(roots[got[0]]) < PER_GROUP:
                roots[got[0]].append({"case": key, "group": got[0], "fen": found[0], "pair": got[1]})
            if all(len(r) == PER_GROUP for r in roots.values()):
                break
    jobs = [r for g in C.GROUPS for r in roots[g]]
    print({g: len(r) for g, r in roots.items()}, "positions screened", len(seen), flush=True)
    digest, lock = hashlib.sha256(a.engine.read_bytes()).hexdigest(), threading.Lock()
    saved = F.resume(a.checkpoint, digest)

    def one(job):
        root, repeat = job
        if (root["case"], repeat) in saved:
            return saved[root["case"], repeat]
        row = json.loads(json.dumps(with_aims(make, a.engine, root)))
        with lock, a.checkpoint.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"engine": digest, "case": root["case"], "repeat": repeat, "row": row}) + "\n")
        return row
    with ThreadPoolExecutor(a.jobs) as pool:
        rows = list(pool.map(one, [(r, 0) for r in jobs]))
        again = list(pool.map(one, [(r, 1) for r in jobs[:5]]))
    gates["G3"] = {"mismatched": sum(x != y for x, y in zip(rows, again)), "pass": rows[:5] == again}
    result = {"schema": "c3x-aim-coverage-v1", "engine_sha256": digest, "gates": gates, "screened": len(seen), **analyze(rows, gates)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": rows}, f, indent=1, sort_keys=True); f.write("\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
