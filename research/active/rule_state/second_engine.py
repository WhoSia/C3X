"""Does another engine give the same reason for the same comparison?

Preregistered 2026-12-23 (Claude) before any search of these pairs with
Stockfish 17.1. Target: Search and planning. Learner sentence at stake: "Nf6
is better than f6 because of White's d4". If only one engine finds that d4
carries the gap, it is a fact about that engine and not about the move.

Data: the 153 separated pairs of the two stored surveys (REASON_COVERAGE and
AIM_COVERAGE_20261223, SF16; file SHA-256 below), with SF16's better move, its
options that EXPLAIN by the corrected rule (half the gap at every depth) and
the stored random reply and random follow-up of the same pair. The pairs were
separated by SF16, so agreement on them is measured where SF16 was sure.

Engine: Stockfish 17.1, another network and search, built by
build_reason_engine_171.py. Same product code, depths 12-15, bands from eight
halfmove clocks measured anew. A depth is not the same effort in both engines.

Gates (failure -> HOLD): G1 the patched engine searches the bench of the
unpatched one; its reply counts pass the capability probe and the unpatched
engine fails it. G2 clock placebos 8, 9, 10 named (EXPLAINS or CONTRIBUTES) in
at most 5% of >= 60. G3 first five pairs repeated identically.

  V  pairs with the same better move beyond 17.1's own noise, the opposite one,
     or neither; no rule.
  T  among pairs with the same better move and at least one SF16 reason: share
     where at least one of these reasons EXPLAINS in 17.1.
  C  the same for the stored random options; D = T - C per pair.
     TRANSFERS: low end of T >= .5 and of D > 0. ENGINE_BOUND: high end of T <
     .5. Otherwise PARTLY. 95% pair bootstrap. Fewer than 60 pairs: HOLD.
Reported: T by source and family; what 17.1's own lines explain; reasons that
SF16 refused and 17.1 accepts.
Use fixed in advance: whatever the verdict, a reason shown to a learner stays
a statement about the engine that was asked. ENGINE_BOUND would add that
warning to the text of `why`.

Scope: two versions of one program family; not an independent school of chess.
Stockfish 18 and 19 could not be tested here: their networks are not reachable.
"""
import argparse
import hashlib
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import reason_coverage as C
import c3x_reason_check as R
import castling_claim_fresh as F

SHAS = ("7b9a7c47729bd33c6840fd41e269be95eb0342f874ff27d05368b00299033618", "2a4b0916895c377fa004517598cc8b309753a62f11d025d332c7ff4f1f42062b")
is_ = lambda x: int(bool(x) and x["status"] == "EXPLAINS")


def restore(rows, archive):
    """Positions of the first survey, from the private archive by case hash.

    Its published rows carry no positions; neither may anything written here.
    """
    import io
    import zipfile
    import castling_decision_ladder as L
    raw = archive.read_bytes()
    if hashlib.sha256(raw).hexdigest() != L.TWIC:
        raise ValueError("TWIC_SHA")
    wanted, fens = {r["case"] for r in rows}, {}
    for moves in L.games(io.StringIO(zipfile.ZipFile(io.BytesIO(raw)).read("twic1665.pgn").decode("latin-1"))):
        key = C.key_of(C.SEED, moves)
        if key in wanted:
            fens[key] = C.candidate(moves, key)[0]
    if set(fens) != wanted:
        raise ValueError("POSITIONS_MISSING")
    return [{**r, "fen": fens[r["case"]]} for r in rows]


def public(rows):
    return [{k: v for k, v in r.items() if k != "fen" or r["source"] != 1} for r in rows]


def tasks(files):
    """One item per separated pair; reasons judged again by the current rule."""
    out = []
    for source, rows in enumerate(files, 1):
        for r in rows:
            if r["status"] != "SEPARATED":
                continue
            again = {f: R.judge(r["gap_cp"], x["blocked_cp"], r["bands_cp"])["status"] for f, x in r["reasons"].items()}
            out.append({"case": r["case"], "source": source, "fen": r["fen"], "pair": [r["better"], r["worse"]],
                        "sf16": {f: {"moves": r["reasons"][f]["moves"], "explains": s == "EXPLAINS"} for f, s in again.items()},
                        "random": {f: x["moves"] for f, x in r["controls"].items()}})
    return out


def run(make, item, depths=R.DEPTHS):
    import chess
    own = R.check(make, item["fen"], item["pair"], depths)
    row = {**item, "status": own["status"], "better": own["better"], "gap_cp": own["gap_cp"], "bands_cp": own["bands_cp"],
           "own": {f: {"moves": x["moves"], "status": x["status"]} for f, x in own["reasons"].items()}, "asked": {}, "controls": {}, "placebo": []}
    if own["status"] != "SEPARATED" or own["better"] != item["pair"][0]:
        return row
    done = {tuple(x["moves"]): x["blocked_cp"] for x in own["reasons"].values()}

    def ban(moves):
        key = tuple(moves)
        done[key] = done.get(key) or R.blocked_gaps(make, item["fen"], item["pair"], key, depths)
        return R.judge(own["gap_cp"], done[key], own["bands_cp"])
    row["asked"] = {f: ban(x["moves"]) for f, x in item["sf16"].items()}
    row["controls"] = {f: ban(m) for f, m in item["random"].items()}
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
    kept = lambda r: int(any(is_(r["asked"][f]) for f, x in r["sf16"].items() if x["explains"]))
    fake = lambda r: int(any(map(is_, r["controls"].values())))
    use = [r for r in same if any(x["explains"] for x in r["sf16"].values())]
    t, d = C.interval([kept(r) for r in use], draws), C.interval([kept(r) - fake(r) for r in use], draws)
    hold = len(use) < 60 or not all(g["pass"] for g in gates.values())
    status = "HOLD" if hold else "TRANSFERS" if t["low"] >= .5 and d["low"] > 0 else "ENGINE_BOUND" if t["high"] < .5 else "PARTLY"
    refused = [(r, f) for r in same for f, x in r["sf16"].items() if not x["explains"]]
    return {"gates": gates, "status": status, "T": {**t, "kept": sum(map(kept, use)), "pairs": len(use)}, "C": sum(map(fake, use)), "D": d,
            "V": {"pairs": len(rows), "same": len(same), "opposite": sum(r["status"] == "SEPARATED" and r["better"] != r["pair"][0] for r in rows),
                  "not_separated": sum(r["status"] == "NOT_SEPARATED" for r in rows), "hold": sum(r["status"] == "HOLD_INCOMPLETE" for r in rows)},
            "by_source": {s: [sum(kept(r) for r in use if r["source"] == s), sum(r["source"] == s for r in use)] for s in (1, 2)},
            "by_family": {f: [sum(is_(r["asked"][f]) for r in same if r["sf16"].get(f, {}).get("explains")), sum(bool(r["sf16"].get(f, {}).get("explains")) for r in same)] for f in R.FAMILIES},
            "refused_by_sf16_accepted": [sum(is_(r["asked"][f]) for r, f in refused), len(refused)],
            "own_lines_explain": [sum(any(map(is_, r["own"].values())) for r in same), len(same)]}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("first", "archive", "second", "engine", "stock"):
        p.add_argument(name, type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--checkpoint", type=Path, required=True)
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    from build_reason_engine_171 import bench
    from c3x_explain_two_moves import evaluation_profile
    files = []
    for path, sha in zip((a.first, a.second), SHAS):
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError("SURVEY_SHA")
        files.append(json.loads(raw)["rows"])
    files[0] = restore(files[0], a.archive)
    counts = [bench(x.resolve()) for x in (a.engine, a.stock)]
    gates = {"G1": {"bench": counts, "pass": counts[0] == counts[1] and R.capability(a.engine)["pass"] and not R.capability(a.stock)["pass"]}}
    if not gates["G1"]["pass"]:
        raise ValueError("ENGINE_GATE")
    make = R.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))
    digest, lock, jobs = hashlib.sha256(a.engine.read_bytes()).hexdigest(), threading.Lock(), tasks(files)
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
    with ThreadPoolExecutor(a.jobs) as pool:
        rows = list(pool.map(one, [(x, 0) for x in jobs]))
        again = list(pool.map(one, [(x, 1) for x in jobs[:5]]))
    gates["G3"] = {"pass": rows[:5] == again}
    result = {"schema": "c3x-second-engine-v1", "engine_sha256": digest, **analyze(rows, gates)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": public(rows)}, f, indent=1, sort_keys=True); f.write("\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
