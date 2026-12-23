"""How often can C3X name a checked reason why one move is better than another?

Preregistered 2026-12-23 (Claude) before any search on the selected pairs.

Why this and not another mechanism. The founding question (RESEARCH_INTENT,
2026-08-14) is why a move is good, and why slightly better than another. The
last increments went deep into castling rights and network terms. No one has
measured what share of ordinary comparisons any of it explains. This is a
broad, shallow survey: every reason family of product/c3x_reason_check.py on
the same unselected decisions.

Pairs (frozen): twic1665g.zip (SHA-256 checked; private, positions are not
published). Standard-start games with >= 30 plies in order of SHA-256(SEED |
moves), skipping the games of the two castling cohorts. One position per game,
before ply 12 + h mod (plies - 12), not in check, >= 2 legal moves. SF16,
depth 11, MultiPV 2:
  ERROR  the played move is not the best and trails it by 30-300 cp (separate
         search of the played move). Pair: best, played.
  CLOSE  the played move is the best and leads the second by 15-300 cp. Pair:
         best, second.
First 75 of each. Mate scores are excluded at this step.
Check: product settings (SF16 with forbidden moves, depths 12-15, Hash 64,
Threads 1, new game per search, no history), families REPLY, FOLLOW_UP, BREAK,
CASTLING, plus the static bishop-colour check.

Controls on every separated pair: RANDOM_REPLY, another legal reply to the
worse move, and RANDOM_FOLLOW, another legal second move of the better line,
both chosen by hash and judged identically; PLACEBO, the unblocked position at
halfmove clocks +8, +9, +10 in place of the block (the band uses 0-7).

Gates (failure -> HOLD): G1 bench 2,593,605; G2 capability probe passes, stock
engine refused; G3 first five pairs repeated identically.

  V  placebos labelled EXPLAINS or CONTRIBUTES / placebos. Above .05: BAND_INVALID
     and everything below is HOLD. Fewer than 60: HOLD.
  R  share EXPLAINS of REPLY minus RANDOM_REPLY, per separated pair, 95%
     interval from 10,000 bootstrap draws. Low end > 0 INFORMATIVE; high end
     < .05 NOT_INFORMATIVE; else INCONCLUSIVE.
  F  the same for FOLLOW_UP minus RANDOM_FOLLOW.
  C  share of separated pairs with at least one EXPLAINS among the four
     families. Low end >= .5 BROAD; high end < .25 NARROW; else PARTIAL.
R, F and C need 60 separated pairs, else HOLD.
Reported: share of pairs not separated from noise; each family's share where it
was proposed and over all separated pairs; CONTRIBUTES; coverage each family
adds alone; by group; bishop-colour checks applicable, confirmed.
Use fixed in advance: a family whose EXPLAINS share over separated pairs is
below .02 is not worth further depth as an explanation source by itself.

A forbidden best reply must help the worse move, so REPLY is asked whether one
reply carries half the gap, not whether it matters. Scope: SF16, these depths,
mostly online blitz, no learner. Explains the engine's gap, nothing else.
"""
import argparse
import hashlib
import io
import json
import random
import re
import subprocess
import sys
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT), str(ROOT / "product"), str(ROOT / "research/active/inspector")]
import c3x_bishop_colour as B
import c3x_reason_check as R
import castling_claim_fresh as F
import castling_decision_ladder as L

SEED, PER_GROUP, GROUPS = "C3X-reason-coverage-20261223", 75, ("ERROR", "CLOSE")
PLACEBO, DEPTH = (8, 9, 10), 11
NAMED = ("EXPLAINS", "CONTRIBUTES")


def key_of(seed, moves):
    return hashlib.sha256(f"{seed}|{' '.join(moves)}".encode()).hexdigest()


def candidate(moves, key):
    """(fen, played move) or None; no engine."""
    import chess
    if len(moves) < 30:
        return None
    board = chess.Board()
    ply = 12 + int(key, 16) % (len(moves) - 12)
    for m in moves[:ply]:
        board.push_uci(m)
    return None if board.is_check() or board.legal_moves.count() < 2 else (board.fen(), moves[ply])


def classify(best, second, played, played_cp):
    """Group and pair from depth-11 scores; None when the pair is out of range."""
    if None in (best[1], second[1], played_cp):
        return None
    if played != best[0]:
        return ("ERROR", [best[0], played]) if 30 <= best[1] - played_cp <= 300 else None
    return ("CLOSE", [best[0], second[0]]) if 15 <= best[1] - second[1] <= 300 else None


def randoms(fen, lines, key):
    """Other legal moves at the places of REPLY and FOLLOW_UP."""
    import chess
    out = {}
    for name, line, ply in (("RANDOM_REPLY", lines[1], 1), ("RANDOM_FOLLOW", lines[0], 2)):
        board = chess.Board(fen)
        if len(line) <= ply:
            continue
        for m in line[:ply]:
            board.push_uci(m)
        taken = set(R.option_moves(board, chess.Move.from_uci(line[ply])))
        others = [m for m in sorted(board.legal_moves, key=chess.Move.uci) if not taken & set(R.option_moves(board, m))]
        if others:
            out[name] = R.option_moves(board, others[int(key[:12], 16) % len(others)])
    return out


def run(make, exe, root, depths=R.DEPTHS):
    import chess
    r = R.check(make, root["fen"], root["pair"], depths)
    out = {**root, **{k: r[k] for k in ("status", "better", "worse", "gap_cp", "bands_cp", "lines", "reasons")},
           "bishop": B.check(exe, root["fen"], [r["better"], r["worse"]])}
    if r["status"] != "SEPARATED":
        return out
    pair = [r["better"], r["worse"]]
    out["controls"] = {}
    for name, moves in randoms(root["fen"], r["lines"], root["case"]).items():
        gaps = R.blocked_gaps(make, root["fen"], pair, moves, depths)
        out["controls"][name] = {"moves": moves, "blocked_cp": gaps, **R.judge(r["gap_cp"], gaps, r["bands_cp"])}
    with make() as (engine, _):
        out["placebo"] = [R.judge(r["gap_cp"], [R.gap(*(R.observe(engine, R.world(root["fen"], root["fen"].split()[2], c), [chess.Move.from_uci(m)], d) for m in pair))
                                                for d in depths], r["bands_cp"])["status"] for c in PLACEBO]
    return out


def interval(values, draws=10000):
    if not values:
        return {"mean": None, "low": None, "high": None}
    rng = random.Random(0)
    means = sorted(sum(rng.choices(values, k=len(values))) / len(values) for _ in range(draws))
    return {"mean": sum(values) / len(values), "low": means[int(.025 * draws)], "high": means[int(.975 * draws) - 1]}


def analyze(rows, gates, draws=10000):
    done = [r for r in rows if r["status"] == "SEPARATED"]
    fakes = [s for r in done for s in r["placebo"] if s != "HOLD_INCOMPLETE"]
    v = {"named": sum(s in NAMED for s in fakes), "placebos": len(fakes)}
    v["status"] = "HOLD" if len(fakes) < 60 else "BAND_VALID" if v["named"] <= .05 * len(fakes) else "BAND_INVALID"
    is_ = lambda x, label="EXPLAINS": int(bool(x) and x["status"] == label)
    diff = lambda f, c: interval([is_(r["reasons"].get(f)) - is_(r["controls"].get(c)) for r in done], draws)
    reply, follow = diff("REPLY", "RANDOM_REPLY"), diff("FOLLOW_UP", "RANDOM_FOLLOW")
    covered = lambda r, skip=None: int(any(is_(r["reasons"].get(f)) for f in R.FAMILIES if f != skip))
    cover = interval([covered(r) for r in done], draws)
    for e in (reply, follow):
        e["status"] = "HOLD" if len(done) < 60 else "INFORMATIVE" if e["low"] > 0 else "NOT_INFORMATIVE" if e["high"] < .05 else "INCONCLUSIVE"
    cover["status"] = "HOLD" if len(done) < 60 else "BROAD" if cover["low"] >= .5 else "NARROW" if cover["high"] < .25 else "PARTIAL"
    if v["status"] != "BAND_VALID" or not all(g["pass"] for g in gates.values()):
        for e in (reply, follow, cover):
            e["status"] = "HOLD"
    families = {}
    for f in R.FAMILIES + ("RANDOM_REPLY", "RANDOM_FOLLOW"):
        part = [r["reasons"].get(f) or r["controls"].get(f) for r in done]
        there = [x for x in part if x]
        families[f] = {"proposed": len(there), "explains": sum(map(is_, there)), "contributes": sum(is_(x, "CONTRIBUTES") for x in there),
                       "held": sum(is_(x, "HOLD_INCOMPLETE") for x in there), "share_of_separated": sum(map(is_, there)) / len(done) if done else None}
        if f in R.FAMILIES:
            families[f]["only_source"] = sum(covered(r) - covered(r, f) for r in done)
    count = lambda part: {s: sum(r["status"] == s for r in part) for s in ("SEPARATED", "NOT_SEPARATED", "HOLD_INCOMPLETE")}
    bishops = [b["status"] for r in rows for b in r["bishop"]]
    return {"gates": gates, "V": v, "R": reply, "F": follow, "C": cover, "status": count(rows), "families": families,
            "groups": {g: {**count([r for r in rows if r["group"] == g]), "covered": sum(covered(r) for r in done if r["group"] == g)} for g in GROUPS},
            "bishop_colour": {"pairs_applicable": sum(bool(r["bishop"]) for r in rows), "pairs_confirmed": sum(any(b["status"] == "CONFIRMED" for b in r["bishop"]) for r in rows),
                              "checks": {s: bishops.count(s) for s in sorted(set(bishops))}}}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("twic", "engine", "stock"):
        p.add_argument(name, type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--checkpoint", type=Path, required=True, help="JSON lines; private, holds positions")
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    import chess
    import chess.engine
    from c3x_explain_two_moves import evaluation_profile
    raw = a.twic.read_bytes()
    if hashlib.sha256(raw).hexdigest() != L.TWIC:
        raise ValueError("TWIC_SHA")
    everything = list(L.games(io.StringIO(zipfile.ZipFile(io.BytesIO(raw)).read("twic1665.pgn").decode("latin-1"))))
    first = {r["case"] for r in L.select(everything, L.PER_GROUP)}
    exclude = {" ".join(m) for m in everything if key_of(L.SEED, m) in first}
    second = {r["case"] for r in F.select(everything, exclude)}
    exclude |= {" ".join(m) for m in everything if key_of(F.SEED, m) in second}
    nodes = int(re.search(r"Nodes searched\s*:\s*(\d+)", subprocess.run([str(a.engine), "bench"], capture_output=True, text=True).stderr).group(1))
    probe = R.capability(a.engine)
    gates = {"G1": {"bench": nodes, "pass": nodes == 2593605}, "G2": {**probe, "stock": R.capability(a.stock)["pass"]}}
    gates["G2"]["pass"] = probe["pass"] and not gates["G2"]["stock"]
    if not all(g["pass"] for g in gates.values()):
        raise ValueError("ENGINE_GATE")
    make = R.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))
    roots, seen = {g: [] for g in GROUPS}, set()
    with make() as (engine, _):
        for key, moves in sorted((key_of(SEED, m), m) for m in everything if " ".join(m) not in exclude):
            found = candidate(moves, key)
            if found is None or found[0].rsplit(" ", 2)[0] in seen:
                continue
            board, played = chess.Board(found[0]), found[1]
            seen.add(found[0].rsplit(" ", 2)[0])
            top = engine.analyse(board, chess.engine.Limit(depth=DEPTH), multipv=2, game=object())
            best, other = ((i["pv"][0].uci(), i["score"].pov(board.turn).score()) for i in top)
            cp = best[1] if played == best[0] else R.observe(engine, found[0], [chess.Move.from_uci(played)], DEPTH)["cp"]
            got = classify(best, other, played, cp)
            if got and len(roots[got[0]]) < PER_GROUP:
                roots[got[0]].append({"case": key, "group": got[0], "fen": found[0], "pair": got[1]})
            if all(len(r) == PER_GROUP for r in roots.values()):
                break
    jobs = [r for g in GROUPS for r in roots[g]]
    print({g: len(r) for g, r in roots.items()}, flush=True)
    digest, lock = hashlib.sha256(a.engine.read_bytes()).hexdigest(), threading.Lock()
    saved = F.resume(a.checkpoint, digest)

    def one(job):
        root, repeat = job
        if (root["case"], repeat) in saved:
            return saved[root["case"], repeat]
        row = json.loads(json.dumps(run(make, a.engine, root)))
        with lock, a.checkpoint.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"engine": digest, "case": root["case"], "repeat": repeat, "row": row}) + "\n")
        return row
    with ThreadPoolExecutor(a.jobs) as pool:
        rows = list(pool.map(one, [(r, 0) for r in jobs]))
        again = list(pool.map(one, [(r, 1) for r in jobs[:5]]))
    gates["G3"] = {"mismatched": sum(x != y for x, y in zip(rows, again)), "pass": rows[:5] == again}
    result = {"schema": "c3x-reason-coverage-v1", "engine_sha256": digest, **analyze(rows, gates)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": rows}, f, indent=1, sort_keys=True); f.write("\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
