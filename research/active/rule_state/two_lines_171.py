"""Which rule for a reason gives the same answer in a second engine?

Preregistered 2026-12-24 (Claude) before any search of these pairs with
Stockfish 17.1. Paper mainline Stage 3; target Search and planning. Learner
sentence at stake: "because of ...Nb6", in two meanings: it can never be played
(BAN), or the second best move is much worse now (TWO). PAPER_CHEAPER_RULES
found that the two name different moves and that each is right by its own
meaning. This asks for something neither is built on: does another network and
search, asked by the same rule, name the same moves?

Data: the 250 separated pairs of two_lines.py (file SHA-256 below) with the reply
and the follow-up that SF16 proposed. In 17.1 gap, noise band, BAN and TWO are
measured anew at depths 12-15; TWO after the first move of SF16's own line.
Used: pairs in which 17.1 prefers the same move beyond its own noise.

Per rule X: J(X) = options named by both engines / named by at least one;
kept(X) = share of SF16's named options that 17.1 names too. D = J(BAN) - J(TWO),
pair bootstrap, 95%. BAN_CARRIES: low end > 0. TWO_CARRIES: high end < 0. EQUAL:
both ends within .10. Else UNCLEAR. Order: EQUAL first. Fewer than 100 pairs, or
fewer than 30 options named by SF16 under a rule: HOLD.
Reported without a rule: J expected if the pairs of 17.1 were dealt at random
(1000 shuffles within the kind of option), kept by kind, the cross terms.
Gates (failure -> HOLD): bench of patched and unpatched 17.1 is 2,030,154, probe
passed by the first and failed by the second; first five pairs repeated
identically.
Use fixed in advance: with BAN_CARRIES or TWO_CARRIES the paper leads with that
rule and shows the other beside it; with EQUAL or UNCLEAR both stand side by
side. The product is not changed here.
Scope: two versions of one program family; pairs chosen and moves proposed by
SF16; about 17.1's own proposals nothing is learned.
"""
import argparse
import hashlib
import json
import random
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import castling_claim_fresh as F
import c3x_reason_check as R
import fresh_silences as Q
import two_lines as T

DATA, BENCH = "42b57a3af8c0776a372b8778aef35d9b918eeacaf542dc3295bb17a2f79f3c42", 2030154


def run(make, item):
    """17.1's verdicts on SF16's options; no verdicts unless it prefers the same move."""
    own = T.separated(make, {k: item[k] for k in ("case", "group", "fen", "pair")})
    row = {"case": item["case"], "group": item["group"], "status": own["status"], "same": own.get("pair") == item["pair"], "options": []}
    if own["status"] != "SEPARATED" or not row["same"]:
        return row
    row["gap_cp"], row["bands_cp"] = own["gap_cp"], own["bands_cp"]
    for o in item["options"]:
        line = item["lines"][1 if o["kind"] == "REPLY" else 0]
        row["options"].append({"kind": o["kind"], "moves": o["moves"], "sf16": {x: o[x]["status"] for x in ("BAN", "TWO")},
                               "BAN": Q.ban(make, own, o["moves"]), "TWO": T.two(make, own, o["moves"], line, T.OPTIONS[o["kind"]])})
    return row


one, two = (lambda o, x: o["sf16"][x] == "EXPLAINS"), (lambda o, x: o[x]["status"] == "EXPLAINS")


def cells(rows, a, b):
    """Per pair: options named by rule a in SF16 and rule b in 17.1, by either, by SF16."""
    return [(sum(one(o, a) and two(o, b) for o in r["options"]), sum(one(o, a) or two(o, b) for o in r["options"]), sum(one(o, a) for o in r["options"])) for r in rows]


def share(c, k):
    n = sum(x[k] for x in c)
    return sum(x[0] for x in c) / n if n else None


def dealt(rows, x, draws=1000):
    """Mean J when 17.1's answers are shuffled among the pairs, within a kind."""
    rng, out = random.Random(0), []
    for _ in range(draws):
        both = either = 0
        for kind in T.OPTIONS:
            os = [o for r in rows for o in r["options"] if o["kind"] == kind]
            b = [two(o, x) for o in os]; rng.shuffle(b)
            both += sum(one(o, x) and y for o, y in zip(os, b)); either += sum(one(o, x) or y for o, y in zip(os, b))
        out.append(both / either if either else 0)
    return sum(out) / len(out)


def analyze(rows, gates, draws=10000):
    used = [r for r in rows if r["options"]]
    both = list(zip(cells(used, "BAN", "BAN"), cells(used, "TWO", "TWO")))
    side = lambda c, i: [x[i] for x in c]
    d = T.bootstrap(both, lambda c: None if None in (share(side(c, 0), 1), share(side(c, 1), 1)) else share(side(c, 0), 1) - share(side(c, 1), 1), draws) if both else {"mean": None, "low": None, "high": None}
    named = [sum(x[i][2] for x in both) for i in (0, 1)]
    ok = all(g["pass"] for g in gates.values()) and len(used) >= 100 and min(named) >= 30
    d["status"] = "HOLD" if not ok else "EQUAL" if -.10 < d["low"] and d["high"] < .10 else "BAN_CARRIES" if d["low"] > 0 else "TWO_CARRIES" if d["high"] < 0 else "UNCLEAR"
    out = {"gates": gates, "D": d, "pairs": {"all": len(rows), "same": len(used), "opposite": sum(r["status"] == "SEPARATED" and not r["same"] for r in rows),
                                              "noise": sum(r["status"] == "NOISE" for r in rows), "hold": sum(r["status"] == "HOLD" for r in rows)}, "rules": {}}
    for x in ("BAN", "TWO"):
        c = cells(used, x, x)
        out["rules"][x] = {"J": T.bootstrap(c, lambda s: share(s, 1), draws), "kept": T.bootstrap(c, lambda s: share(s, 2), draws), "both": sum(v[0] for v in c), "either": sum(v[1] for v in c), "sf16": sum(v[2] for v in c),
                           "J_if_dealt": dealt(used, x), "kinds": {k: [sum(one(o, x) and two(o, x) for r in used for o in r["options"] if o["kind"] == k), sum(one(o, x) for r in used for o in r["options"] if o["kind"] == k)] for k in T.OPTIONS}}
    out["cross"] = {"sf16 BAN kept by 17.1 TWO": share(cells(used, "BAN", "TWO"), 2), "sf16 TWO kept by 17.1 BAN": share(cells(used, "TWO", "BAN"), 2)}
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("result", "engine", "unpatched"):
        p.add_argument(name, type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--checkpoint", type=Path, required=True)
    a = p.parse_args()
    if hashlib.sha256(a.result.read_bytes()).hexdigest() != DATA:
        raise ValueError("SHA result")
    from build_reason_engine_171 import bench
    from c3x_explain_two_moves import evaluation_profile
    nodes = [bench(x.resolve()) for x in (a.engine, a.unpatched)]
    gates = {"engine": {"bench": nodes, "pass": nodes == [BENCH] * 2 and R.capability(a.engine)["pass"] and not R.capability(a.unpatched)["pass"]}}
    if not gates["engine"]["pass"]:
        raise ValueError("ENGINE_GATE")
    items = json.loads(a.result.read_text(encoding="utf-8"))["rows"]
    make = R.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))
    digest, lock = hashlib.sha256(a.engine.read_bytes()).hexdigest(), threading.Lock()
    saved = F.resume(a.checkpoint, digest)

    def kept(item):
        if (item["case"], "run") in saved:
            return saved[item["case"], "run"]
        row = json.loads(json.dumps(run(make, item)))
        with lock, a.checkpoint.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"engine": digest, "case": item["case"], "repeat": "run", "row": row}) + "\n")
        return row

    with ThreadPoolExecutor(2) as pool:
        rows = list(pool.map(kept, items))
        gates["repeat"] = {"pass": json.loads(json.dumps(list(pool.map(lambda x: run(make, x), items[:5])))) == rows[:5]}
    result = {"schema": "c3x-two-lines-171-v1", "engine_sha256": digest, **analyze(rows, gates)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": rows}, f, indent=1)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
