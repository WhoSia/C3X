"""Do the gains and threats of named moves hold in Stockfish 17.1?

Preregistered 2026-12-24 (Claude) before any search of these pairs with 17.1.
Target: Chess concepts. Learner sentences at stake, said by `why` since today:
"the line with Nb6 ends with at least a pawn more" (WINS) and "if nothing is
done about it, Nxd5 follows, for example" (THREATENS). WHY_STRONG_20261224
tested them with the engine that proposed them.

Data: rows of WHY_STRONG_20261224 (file SHA-256 below) where SF16 confirmed
WINS or THREATENS. 17.1 judges SF16's own statement, not a new one: the same
named move R, the same threat T. Engine, product code, depths 12-15 and noise
bands as in second_pass_171.py; WINS uses 17.1's lines.

Gates (failure -> HOLD): G1 bench of patched and unpatched 17.1 equal, probe
passed by the first and failed by the second; G2 clock placebos named in at
most 5% of >= 60; G3 first five pairs repeated identically.
Used: pairs where 17.1 prefers the same move beyond its own noise and R
explains the gap there too, because only then would the sentence appear.
  T  share where the statement holds in 17.1
  D  T minus the share where its stored control does (WINS: the random ban of
     the first study gains, or R's own ban does)
     TRANSFERS: low end of T >= .5 and of D > 0. ENGINE_BOUND: high end of T <
     .5 or high end of D <= 0. Otherwise PARTLY. 97.5% pair bootstrap (two
     kinds). Fewer than 25 pairs: HOLD.
Use fixed in advance: an ENGINE_BOUND kind is taken out of `why` again. With
TRANSFERS, PARTLY or HOLD it stays, and PARTLY is written in the module text.
Reported: pairs of the same, no or opposite preference; how often R explains.
Scope: two versions of one program family; only statements SF16 confirmed, so
nothing is said about what 17.1 would find by itself.
"""
import argparse
import hashlib
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import castling_claim_fresh as F
import reason_coverage as C
import c3x_move_strength as W
import c3x_reason_check as R
from fresh_silences import interval

DATA, KINDS = "c0a4ff3f36524af77b6b2855f8fafa265c7dcefcc1ed6ef5965e00163c40ff54", ("WINS", "THREATENS")


def tasks(rows):
    out = []
    for r in rows:
        said = [k for k in KINDS if r[k]["yes"]]
        if said:
            out.append({"case": r["case"], "group": r["group"], "fen": r["fen"], "pair": r["pair"], "option": r["option"], "said": said,
                        "threat": r["THREATENS"].get("moves"), "controls": {k: r["controls"][k] and r["controls"][k]["moves"] for k in KINDS}})
    return out


def run(make, item, depths=R.DEPTHS):
    import chess
    own = R.check(make, item["fen"], item["pair"], depths)
    row = {**item, "status": own["status"], "better": own["better"], "gap_cp": own["gap_cp"], "bands_cp": own["bands_cp"], "explains": None, "holds": {}, "fakes": {}, "placebo": []}
    if own["status"] != "SEPARATED" or own["better"] != item["pair"][0]:
        return row
    here = {**item, "gap_cp": own["gap_cp"], "bands_cp": own["bands_cp"]}
    row["explains"] = W.closes(make, here, item["option"]["moves"], depths)["yes"]
    if "WINS" in item["said"]:
        free = W.points(make, here, (), depths)
        n, c = W.won(free, W.points(make, here, item["option"]["moves"], depths)), item["controls"]["WINS"]
        row["points"], row["holds"]["WINS"] = n, n >= W.POINT
        row["fakes"]["WINS"] = n <= -W.POINT or bool(c) and W.won(free, W.points(make, here, c, depths)) >= W.POINT
    if "THREATENS" in item["said"]:
        c = item["controls"]["THREATENS"]
        row["holds"]["THREATENS"] = W.closes(make, here, item["threat"], depths)["yes"]
        row["fakes"]["THREATENS"] = bool(c) and W.closes(make, here, c, depths)["yes"]
    with make() as (engine, _):
        for c in C.PLACEBO:
            w = R.world(item["fen"], item["fen"].split()[2], c)
            row["placebo"].append(R.judge(own["gap_cp"], [R.gap(*(R.observe(engine, w, [chess.Move.from_uci(m)], d) for m in item["pair"])) for d in depths], own["bands_cp"])["status"])
    return row


def analyze(rows, gates, draws=10000):
    same = [r for r in rows if r["status"] == "SEPARATED" and r["better"] == r["pair"][0]]
    fakes = [s for r in same for s in r["placebo"] if s != "HOLD_INCOMPLETE"]
    gates = {**gates, "G2": {"named": sum(s in C.NAMED for s in fakes), "placebos": len(fakes)}}
    gates["G2"]["pass"] = len(fakes) >= 60 and gates["G2"]["named"] <= .05 * len(fakes)
    ok, kinds = all(g["pass"] for g in gates.values()), {}
    for k in KINDS:
        use = [r for r in same if r["explains"] and k in r["holds"]]
        kept, fake = [int(r["holds"][k]) for r in use], [int(r["fakes"][k]) for r in use]
        t, d = interval(kept, .975, draws), interval([a - b for a, b in zip(kept, fake)], .975, draws)
        status = ("HOLD" if not ok or len(use) < 25 else "TRANSFERS" if t["low"] >= .5 and d["low"] > 0
                  else "ENGINE_BOUND" if t["high"] < .5 or d["high"] <= 0 else "PARTLY")
        kinds[k] = {"status": status, "said_by_16": sum(k in r["said"] for r in rows), "pairs": len(use), "kept": sum(kept), "by_control": sum(fake), "T": t, "D": d}
    return {"gates": gates, "kinds": kinds, "pairs": {"all": len(rows), "same": len(same), "move_explains": sum(bool(r["explains"]) for r in same), "opposite": sum(r["status"] == "SEPARATED" for r in rows) - len(same),
                                                       "not_separated": sum(r["status"] == "NOT_SEPARATED" for r in rows), "hold": sum(r["status"] == "HOLD_INCOMPLETE" for r in rows)}}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("first", "engine", "stock"):
        p.add_argument(name, type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--checkpoint", type=Path, required=True)
    a = p.parse_args()
    from build_reason_engine_171 import bench
    from c3x_explain_two_moves import evaluation_profile
    raw = a.first.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DATA:
        raise ValueError("FIRST_SHA")
    counts = [bench(x.resolve()) for x in (a.engine, a.stock)]
    gates = {"G1": {"bench": counts, "pass": counts[0] == counts[1] and R.capability(a.engine)["pass"] and not R.capability(a.stock)["pass"]}}
    if not gates["G1"]["pass"]:
        raise ValueError("ENGINE_GATE")
    make = R.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))
    digest, lock, jobs = hashlib.sha256(a.engine.read_bytes()).hexdigest(), threading.Lock(), tasks(json.loads(raw)["rows"])
    saved = F.resume(a.checkpoint, digest)
    print("pairs", len(jobs), flush=True)

    def one(job):
        item, repeat = job
        if (item["case"], repeat) in saved:
            return saved[item["case"], repeat]
        row = json.loads(json.dumps(run(make, item)))
        with lock, a.checkpoint.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"engine": digest, "case": item["case"], "repeat": repeat, "row": row}) + "\n")
        return row
    with ThreadPoolExecutor(2) as pool:
        rows = list(pool.map(one, [(x, 0) for x in jobs]))
        again = list(pool.map(one, [(x, 1) for x in jobs[:5]]))
    gates["G3"] = {"pass": rows[:5] == again}
    result = {"schema": "c3x-why-strong-171-v1", "engine_sha256": digest, **analyze(rows, gates)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": rows}, f, indent=1)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
