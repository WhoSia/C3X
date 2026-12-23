"""When a reply explains why B is worse, does A prevent that reply?

Preregistered 2026-12-23 (Claude) before any search of the replies after the
better move. Target: Chess concepts (prevention). Learner sentence at stake:
"Nf6 is better than f6: after f6 White has d4; after Nf6 the same d4 costs
him 80 cp", where `why` now stops after "because of d4".

Data: the 153 separated pairs of the two stored surveys (SHA-256 as in
second_engine.py). The reply R is the first answer to the worse move in SF16's
line. EXPLAINED: R explains the gap by the corrected rule. OTHER: it does not.
After the better move A, c3x_reason_check.fate reads R again at depths 12-15:
  GONE        R is not legal any more (same piece, same squares; pawn pushes
              count by target square)
  ANSWERED    R is legal and costs the opponent >= 50 cp at every depth
  STILL_GOOD  R costs less than 50 cp at every depth;  UNCLEAR otherwise.
Both groups start from the same place: R is the best answer to B. If "R
explains" means that A deals with R, prevention must be more common in
EXPLAINED than in OTHER.

Gates (failure -> HOLD): bench 2,593,605 and capability probe; first ten pairs
repeated identically; at least 40 pairs in each group.
  P  prevented = GONE or ANSWERED. Share in EXPLAINED minus share in OTHER, 95%
     bootstrap within groups. Low end > 0: PREVENTION. High end < .10:
     NO_LINK. Else INCONCLUSIVE.
  A  share prevented among EXPLAINED: low end >= .5 MOSTLY; high end < .5
     MINORITY; else ABOUT_HALF.
Negative control: the stored random reply of the same EXPLAINED pairs, read
after A and after B; "prevented by A" asks that it was playable at < 50 cp
after B. Its rate must stay below .10, else the measure names prevention
everywhere and the verdict is HOLD.
Product use: the fate is measured in the position itself, so `why` may state
it for any reply that explains, in every case and whatever the verdict. The
verdict decides only whether the report may call it the usual meaning.
Scope: SF16, no history. "Prevents" is about this one move, not about a plan.
"""
import argparse
import hashlib
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import reason_coverage as C
import c3x_reason_check as R
from second_engine import SHAS, public, restore, tasks

STOPPED = ("GONE", "ANSWERED")


def run(make, item, depths=R.DEPTHS):
    a, b = item["pair"]
    reply = item["sf16"].get("REPLY")
    row = {"case": item["case"], "source": item["source"], "pair": item["pair"], "fen": item["fen"], "group": "EXPLAINED" if reply["explains"] else "OTHER",
           "reply": reply["moves"], **R.fate(make, item["fen"], a, reply["moves"], depths)}
    fake = item["random"].get("RANDOM_REPLY")
    if fake and reply["explains"]:
        row["random"] = [R.fate(make, item["fen"], m, fake, depths)["fate"] for m in (a, b)]
    return row


def analyze(rows, gates, draws=10000):
    import random
    groups = {g: [r for r in rows if r["group"] == g and r["fate"] != "HOLD_INCOMPLETE"] for g in ("EXPLAINED", "OTHER")}
    stopped = {g: [int(r["fate"] in STOPPED) for r in rs] for g, rs in groups.items()}
    fakes = [r["random"] for r in groups["EXPLAINED"] if "random" in r]
    named = sum(a in STOPPED and b == "STILL_GOOD" for a, b in fakes)
    gates = {**gates, "support": {"pass": min(map(len, groups.values())) >= 40}, "random": {"named": named, "of": len(fakes), "pass": bool(fakes) and named < .1 * len(fakes)}}
    if not all(stopped.values()):
        return {"gates": gates, "P": {"status": "HOLD"}, "A": {"status": "HOLD"}}
    rng, x, y = random.Random(0), stopped["EXPLAINED"], stopped["OTHER"]
    mean = lambda v: sum(v) / len(v)
    boot = sorted(mean(rng.choices(x, k=len(x))) - mean(rng.choices(y, k=len(y))) for _ in range(draws))
    p = {"mean": mean(x) - mean(y), "low": boot[int(.025 * draws)], "high": boot[int(.975 * draws) - 1]}
    a, ok = C.interval(x, draws), all(g["pass"] for g in gates.values())
    p["status"] = "HOLD" if not ok else "PREVENTION" if p["low"] > 0 else "NO_LINK" if p["high"] < .1 else "INCONCLUSIVE"
    a["status"] = "HOLD" if not ok else "MOSTLY" if a["low"] >= .5 else "MINORITY" if a["high"] < .5 else "ABOUT_HALF"
    return {"gates": gates, "P": p, "A": a, "fates": {g: {f: sum(r["fate"] == f for r in rs) for f in ("GONE", "ANSWERED", "STILL_GOOD", "UNCLEAR")} for g, rs in groups.items()},
            "by_source": {s: {g: [sum(r["fate"] in STOPPED for r in rs if r["source"] == s), sum(r["source"] == s for r in rs)] for g, rs in groups.items()} for s in (1, 2)}}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("first", "archive", "second", "engine"):
        p.add_argument(name, type=Path)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    from c3x_explain_two_moves import evaluation_profile
    files = []
    for path, sha in zip((a.first, a.second), SHAS):
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError("SURVEY_SHA")
        files.append(json.loads(raw)["rows"])
    files[0] = restore(files[0], a.archive)
    nodes = int(re.search(r"Nodes searched\s*:\s*(\d+)", subprocess.run([str(a.engine), "bench"], capture_output=True, text=True).stderr).group(1))
    gates = {"engine": {"bench": nodes, "pass": nodes == 2593605 and R.capability(a.engine)["pass"]}}
    make = R.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))
    jobs = [x for x in tasks(files) if "REPLY" in x["sf16"]]
    with ThreadPoolExecutor(2) as pool:
        rows = list(pool.map(lambda x: run(make, x), jobs))
        again = list(pool.map(lambda x: run(make, x), jobs[:10]))
    gates["repeat"] = {"pass": rows[:10] == again}
    result = {"schema": "c3x-prevented-reply-v1", **analyze(rows, gates)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": public(rows)}, f, indent=1)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
