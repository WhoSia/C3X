"""Are the mistakes of the human-ideas studies still mistakes at depth 20?

Preregistered 2026-12-23 (Claude) before any search at depth 20 on them.
Target: Human transfer. Learner sentence at stake: "this was a mistake; it
looks good down to depth 7 but overlooks R1f6+". One published example
(26...Qxh3) turned out to be no decisive mistake at depth 20.

Data: the stored rows of both studies (HUMAN_IDEAS_20261223; SHA-256 below):
141 + 125 played mistakes, their equally bad unplayed controls (106 + 100),
and 200 moves labelled SOUND, taken in order of SHA-256(SEED | case).
Each move is read again to depth 20 against all others (c3x_move_idea.curve).

  mistake at 20   at depths 18, 19 and 20 at least 80 cp worse than the best
                  other move, and neither still winning (own >= 300) nor lost
                  anyway (other <= -300): the study's rule, moved from 12-14
  story at 20     the stored story (attraction or threat, and an overlooked
                  reply) of a mistake at 20 whose overlooked reply, forbidden,
                  gives back at least half of the loss at 18, 19 and 20

Gates (failure -> HOLD): G1 bench 2,593,605 and capability probe. G2 the new
search passes through the stored depths: gaps at depths 1-14 equal the stored
ones in at least 95% of moves. G3 first five repeated identically. G4 the same
verdict at halfmove clock + 1 for at least 80% of 60 played mistakes by hash
(otherwise the depth-20 label is itself noise).

  K  share of the 266 played mistakes that are mistakes at 20, 95% bootstrap.
     Low end >= .8 ROBUST; high end < .6 FRAGILE; otherwise PARTLY.
  S  pairs whose played and control move are both mistakes at 20: story at 20
     of the played move minus that of the control. Low end > 0: HOLDS. High end
     < .05: FAILS. Else INCONCLUSIVE. Fewer than 60 pairs: HOLD.
  L  share of the 200 sound moves that are mistakes at 20; no rule.
Reported: what the lost labels became; survival of controls beside that of
played moves; survival by size of loss at 14.
Use fixed in advance: unless K is ROBUST, the product reads every mistake it
tells as a scene to depth 20 before calling it one.

Scope: SF16, one search per move, no game history. Depth 20 is not truth.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT), str(ROOT / "product"), str(ROOT / "research/active/rule_state")]
import c3x_move_idea as M
import human_ideas as H

SEED, DEPTH, LATE, SOUND, CLOCKED = "C3X-mistakes-at-20", 20, (18, 19, 20), 200, 60
FILES = ("4cbf3de3450285a52ad1915f30b130d179f9003cd11fd63a5b774cdb60072a96", "02597f6588c6200beb56da2aa48b4be0d8e5e7c7ff1e8e342a35d60afba3eb48")


def label(gap, own, other):
    """The study's rule at the late depths."""
    if any(gap[d] is None for d in LATE):
        return "HOLD"
    loss = -sum(gap[d] for d in LATE) / len(LATE)
    if max(gap[d] for d in LATE) <= -M.MISTAKE:
        return "STILL_WINNING" if own >= M.WON else "ALREADY_LOST" if other <= -M.WON else "MISTAKE"
    return "SOUND" if loss <= M.SOUND else "INACCURACY"


def reread(make, fen, uci, codes=()):
    import chess
    board, move = chess.Board(fen), chess.Move.from_uci(uci)
    with make(codes) as (engine, _):
        own, other = M.curve(engine, board, [move], DEPTH), M.curve(engine, board, M.rivals(board, move), DEPTH)
    gap = M.gaps(own, other)
    return gap, label(gap, own[DEPTH][0] if own[DEPTH] else 0, other[DEPTH][0] if other[DEPTH] else 0)


def job(make, item):
    """item: {id, fen, stored result, clock}."""
    r = item["result"]
    gap, kind = reread(make, item["fen"], r["move"])
    stored = {int(k): v for k, v in r["gap_cp"].items()}
    out = {"id": item["id"], "kind": kind, "gap": {str(k): v for k, v in gap.items()}, "same_path": all(gap[d] == stored[d] for d in stored), "loss14": r["loss_cp"], "story14": H.parts(r)["STORY"] if r["kind"] == "MISTAKE" else False}
    out["story"] = False
    if kind == "MISTAKE" and out["story14"]:
        after, _ = reread(make, item["fen"], r["move"], r["oversight"]["moves"])
        loss = -sum(gap[d] for d in LATE) / len(LATE)
        out["story"] = None not in after.values() and all(after[d] >= gap[d] + max(M.STEP, loss / 2) for d in LATE)
    if item.get("clock"):
        out["clocked"] = reread(make, H.world(item["fen"], item["fen"].split()[2], 1), r["move"])[1]
    return out


def items(studies):
    order = lambda c: hashlib.sha256(f"{SEED}|{c}".encode()).hexdigest()
    out, sound = [], []
    for n, rows in enumerate(studies, 1):
        wrong = [r for r in rows if r["result"]["kind"] == "MISTAKE"][:H.MISTAKES]
        for r in wrong:
            out.append({"id": f"{n}|{r['case']}|played", "fen": r["fen"], "result": r["result"]})
            if r["control"]:
                out.append({"id": f"{n}|{r['case']}|control", "fen": r["fen"], "result": r["control"]})
        sound += [{"id": f"{n}|{r['case']}|sound", "fen": r["fen"], "result": r["result"]} for r in rows if r["result"]["kind"] == "SOUND"]
    for x in sorted((x for x in out if x["id"].endswith("played")), key=lambda x: order(x["id"]))[:CLOCKED]:
        x["clock"] = True
    return out + sorted(sound, key=lambda x: order(x["id"]))[:SOUND]


def analyze(rows, gates, draws=10000):
    by = {r["id"]: r for r in rows}
    played, control, sound = ([r for r in rows if r["id"].endswith(k)] for k in ("played", "control", "sound"))
    clocked = [r for r in rows if "clocked" in r]
    gates = {**gates, "G2": {"same": sum(r["same_path"] for r in rows), "moves": len(rows)}, "G4": {"same": sum((r["clocked"] == "MISTAKE") == (r["kind"] == "MISTAKE") for r in clocked), "moves": len(clocked)}}
    gates["G2"]["pass"] = bool(rows) and gates["G2"]["same"] >= .95 * len(rows)
    gates["G4"]["pass"] = bool(clocked) and gates["G4"]["same"] >= .8 * len(clocked)
    ok = all(g["pass"] for g in gates.values())
    is_ = lambda r: int(r["kind"] == "MISTAKE")
    k = H.interval([is_(r) for r in played], draws)
    k["status"] = "HOLD" if not ok else "ROBUST" if k["low"] >= .8 else "FRAGILE" if k["high"] < .6 else "PARTLY"
    pairs = [(r, by[r["id"][:-6] + "control"]) for r in played if r["id"][:-6] + "control" in by]
    both = [(a, b) for a, b in pairs if is_(a) and is_(b)]
    s = H.interval([int(a["story"]) - int(b["story"]) for a, b in both], draws)
    s.update(played=sum(a["story"] for a, _ in both), control=sum(b["story"] for _, b in both))
    s["status"] = "HOLD" if not ok or len(both) < 60 else "HOLDS" if s["low"] > 0 else "FAILS" if s["high"] < .05 else "INCONCLUSIVE"
    kinds = lambda rs: {x: sum(r["kind"] == x for r in rs) for x in sorted({r["kind"] for r in rs})}
    bands = {n: [sum(map(is_, x)), len(x)] for n, lo, hi in (("80-149", 0, 150), ("150-299", 150, 300), ("300+", 300, 10 ** 6)) for x in [[r for r in played if lo <= r["loss14"] < hi]]}
    return {"gates": gates, "K": k, "S": s, "L": H.interval([is_(r) for r in sound], draws), "became": {"played": kinds(played), "control": kinds(control), "sound": kinds(sound)},
            "survival_by_loss_at_14": bands, "stories": {"at_14": sum(r["story14"] for r in played), "at_20": sum(r["story"] for r in played), "of_mistakes_at_20": sum(map(is_, played))}}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("study1", "study2", "engine"):
        p.add_argument(name, type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--checkpoint", type=Path, required=True)
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    from c3x_explain_two_moves import evaluation_profile
    from castling_claim_fresh import resume
    studies = []
    for path, sha in zip((a.study1, a.study2), FILES):
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError("STUDY_SHA")
        studies.append(json.loads(raw)["rows"])
    nodes = int(re.search(r"Nodes searched\s*:\s*(\d+)", subprocess.run([str(a.engine), "bench"], capture_output=True, text=True).stderr).group(1))
    gates = {"G1": {"bench": nodes, "pass": nodes == 2593605 and M.capability(a.engine)["pass"]}}
    if not gates["G1"]["pass"]:
        raise ValueError("ENGINE_GATE")
    make = M.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))
    digest, lock, todo = hashlib.sha256(a.engine.read_bytes()).hexdigest(), threading.Lock(), items(studies)
    saved = resume(a.checkpoint, digest)
    print("moves", len(todo), flush=True)

    def one(x):
        item, repeat = x
        if (item["id"], repeat) not in saved:
            row = json.loads(json.dumps(job(make, item)))
            with lock, a.checkpoint.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"engine": digest, "case": item["id"], "repeat": repeat, "row": row}) + "\n")
            saved[item["id"], repeat] = row
        return saved[item["id"], repeat]
    with ThreadPoolExecutor(a.jobs) as pool:
        rows = list(pool.map(one, [(x, 0) for x in todo]))
        again = list(pool.map(one, [(x, 1) for x in todo[:5]]))
    gates["G3"] = {"pass": rows[:5] == again}
    result = {"schema": "c3x-mistakes-at-20-v1", "engine_sha256": digest, **analyze(rows, gates)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": rows}, f, indent=1, sort_keys=True); f.write("\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
