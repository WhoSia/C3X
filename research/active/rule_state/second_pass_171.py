"""Do the reasons of the second pass hold in Stockfish 17.1?

Preregistered 2026-12-24 (Claude) before any search of these pairs with 17.1.
Target: Search and planning. Learner sentences at stake: "the opponent's second
move Nxd4 explains the difference" and "after Qb3 there are two good answers",
which `why` says since today. For reasons of the first pass 17.1 agreed in 84%
(SECOND_ENGINE_20261223). The second pass is weaker evidence: equal random bans
explained 13% of the same silences.

Data: the silences of FRESH_SILENCES_20261224 (file SHA-256 below) in which SF16
named a later move (A) or two replies (C), each named option with its stored
control. Engine, product code, depths 12-15 and bands as in second_engine.py.

Gates (failure -> HOLD): G1 bench of patched and unpatched 17.1 equal, probe
passed by the first and failed by the second; G2 clock placebos named in at
most 5% of >= 60; G3 first five pairs repeated identically.
Among pairs where 17.1 prefers the same move beyond its own noise, per kind:
  T  share with at least one of SF16's named options that EXPLAINS in 17.1
  D  T minus the share with one of the controls of these options that does
     TRANSFERS: low end of T >= .5 and of D > 0. ENGINE_BOUND: high end of T <
     .5 or high end of D <= 0. Otherwise PARTLY. 97.5% pair bootstrap (two
     kinds). Fewer than 25 pairs: HOLD.
Use fixed in advance: an ENGINE_BOUND kind is taken out of `why` again. With
TRANSFERS, PARTLY or HOLD it stays, and PARTLY is written in the module text.
Reported: pairs of the same, no or opposite preference; how many of these
silences 17.1 explains with one of the options its first pass would try there.
Scope: two versions of one program family; only silences SF16 could cure.
"""
import argparse
import hashlib
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import castling_claim_fresh as F
import reason_coverage as C
import c3x_reason_check as R
from fresh_silences import interval

DATA = "69eea0b3d808f77c7a0835eddd795a87dd208d8531e098e0e1528b13de7abb18"
is_ = lambda x: x["status"] == "EXPLAINS"


def tasks(rows):
    out = []
    for r in rows:
        named = {k: [{"moves": o["moves"], "controls": [c["moves"] for c in o["controls"]]} for o in r["options"][k] if is_(o)] for k in "AC"}
        if any(named.values()):
            out.append({"case": r["case"], "group": r["group"], "fen": r["fen"], "pair": r["pair"], "named": named})
    return out


def run(make, item, depths=R.DEPTHS):
    import chess
    own = R.check(make, item["fen"], item["pair"], depths)
    row = {**item, "status": own["status"], "better": own["better"], "gap_cp": own["gap_cp"], "bands_cp": own["bands_cp"],
           "own": {f: x["status"] for f, x in own["reasons"].items()}, "asked": {}, "controls": {}, "placebo": []}
    if own["status"] != "SEPARATED" or own["better"] != item["pair"][0]:
        return row
    ban = lambda moves: R.judge(own["gap_cp"], R.blocked_gaps(make, item["fen"], item["pair"], moves, depths), own["bands_cp"])
    for kind, options in item["named"].items():
        row["asked"][kind] = [ban(o["moves"]) for o in options]
        row["controls"][kind] = [ban(c) for o in options for c in o["controls"]]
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
    for k in "AC":
        use = [r for r in same if r["asked"][k]]
        kept, fake = [int(any(map(is_, r["asked"][k]))) for r in use], [int(any(map(is_, r["controls"][k]))) for r in use]
        t, d = interval(kept, .975, draws), interval([a - b for a, b in zip(kept, fake)], .975, draws)
        status = ("HOLD" if not ok or len(use) < 25 else "TRANSFERS" if t["low"] >= .5 and d["low"] > 0
                  else "ENGINE_BOUND" if t["high"] < .5 or d["high"] <= 0 else "PARTLY")
        kinds[k] = {"status": status, "pairs": len(use), "kept": sum(kept), "by_control": sum(fake), "T": t, "D": d}
    return {"gates": gates, "kinds": kinds, "pairs": {"all": len(rows), "same": len(same), "opposite": sum(r["status"] == "SEPARATED" for r in rows) - len(same),
                                                       "not_separated": sum(r["status"] == "NOT_SEPARATED" for r in rows), "hold": sum(r["status"] == "HOLD_INCOMPLETE" for r in rows)},
            "own_first_pass_explains": sum("EXPLAINS" in r["own"].values() for r in same)}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("silences", "engine", "stock"):
        p.add_argument(name, type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--checkpoint", type=Path, required=True)
    a = p.parse_args()
    from build_reason_engine_171 import bench
    from c3x_explain_two_moves import evaluation_profile
    raw = a.silences.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DATA:
        raise ValueError("SILENCES_SHA")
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
    result = {"schema": "c3x-second-pass-171-v1", "engine_sha256": digest, **analyze(rows, gates)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": rows}, f, indent=1)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
