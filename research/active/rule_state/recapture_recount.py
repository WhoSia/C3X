"""How many differences have a reason once recaptures no longer count?

Preregistered 2026-12-25 (Claude) before this rerun. Target: Search and planning.
It corrects a published number, 57 to 68% of the comparisons that differ. A learner
loses nothing but an empty sentence: "because of Qxd7, which takes back".

BETTER_MOVE_20261224 found that 41 of 252 told reasons of one sample are recaptures,
true but empty, and gave bounds only, because one reason per pair had been stored.
This repeats the selection and the silence test of the two largest samples, 998 of
the 1151 comparisons, by calling their own code, and changes one thing: a NAMED pair
whose reason is a recapture (c3x_reason_check.recapture) is asked for its other
proposals that are none.
  BUNDESLIGA  fresh_silences.py, 1120 pairs
  NATIONAL    why_strong.py, 800 pairs
The online sample needs a private file that is not here, and the tournament sample
is known (3 of 50 rested on a recapture only, first two families).

Gates (else HOLD, per sample): bench 2,593,605 and capability probe; the old rule gives
the published counts again: NAMED 331 and SILENT 225 of BUNDESLIGA, 252 and 190 of
NATIONAL.
Reported: NAMED without recaptures among separated pairs, Wilson 95%, per sample and
together; by group. Rule: the paper's 59% and the 57 to 68% of CURRENT_STATE are
replaced by the new numbers whatever they are.
A mate or a new kind of empty reason is not looked for here.
"""
import argparse
import hashlib
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import chess

import reason_coverage as C
import c3x_reason_check as R
import fresh_silences as Q
import why_strong as W

sys.path.append(str(Path(__file__).resolve().parents[1] / "dynamics"))

SAMPLES = {"BUNDESLIGA": (Q, 1120, {"NAMED": 331, "SILENT": 225}), "NATIONAL": (W, 800, {"NAMED": 252, "SILENT": 190})}


def empty(item, option):
    return R.recapture(chess.Board(item["fen"]), item["lines"][option["line"] == "worse"], option["ply"])


def recount(make, root):
    """The old verdict, and the verdict when no recapture may be the reason."""
    got = Q.silence(make, root)
    out = {"group": root["group"], "old": got["status"], "new": got["status"]}
    if got["status"] != "NAMED":
        return out
    item = got["item"]
    first = item["option"]
    out["first"] = {k: first[k] for k in ("san", "line", "ply")}
    if not empty(item, first):
        return out
    out["new"] = "SILENT"
    rest = {tuple(o["moves"]): o for o in R.proposals(chess.Board(item["fen"]), *item["lines"]).values()}
    for moves, o in rest.items():
        if o["moves"] != first["moves"] and not empty(item, o) and Q.explains(Q.ban(make, item, moves)):
            return {**out, "new": "NAMED", "other": {k: o[k] for k in ("san", "line", "ply")}}
    return out


def stream(make, module, folder):
    """The pairs of the old study in its order: as in main() of fresh_silences and why_strong."""
    seen = set()
    with make() as (engine, _):
        for key, moves in sorted((C.key_of(module.SEED, m), m) for m in module.games(folder)):
            found = C.candidate(moves, key)
            if found is None or found[0].rsplit(" ", 2)[0] in seen:
                continue
            seen.add(found[0].rsplit(" ", 2)[0])
            board, played = chess.Board(found[0]), found[1]
            top = engine.analyse(board, chess.engine.Limit(depth=C.DEPTH), multipv=2, game=object())
            best, second = ((i["pv"][0].uci(), i["score"].pov(board.turn).score()) for i in top)
            cp = best[1] if played == best[0] else R.observe(engine, found[0], [chess.Move.from_uci(played)], C.DEPTH)["cp"]
            got = C.classify(best, second, played, cp)
            if got:
                yield {"case": key, "group": got[0], "fen": found[0], "pair": got[1]}


def select(roots, n):
    """The first n/2 pairs of each group, which is what batches of 40 and 40 amount to."""
    kept = {g: [] for g in C.GROUPS}
    for r in roots:
        if len(kept[r["group"]]) < n // 2:
            kept[r["group"]].append(r)
        if all(len(v) == n // 2 for v in kept.values()):
            break
    return [r for g in C.GROUPS for r in kept[g]]


def analyze(rows, published):
    from refutation_words import wilson
    count = lambda key, part=rows: {s: sum(r[key] == s for r in part) for s in ("NAMED", "SILENT", "NOISE", "HOLD")}
    old, new = count("old"), count("new")
    share = lambda c: [c["NAMED"], c["NAMED"] + c["SILENT"], *wilson(c["NAMED"], c["NAMED"] + c["SILENT"])]
    return {"reproduced": all(old[k] == v for k, v in published.items()), "old": old, "new": new, "old_share": share(old), "new_share": share(new),
            "rested_on_recapture": old["NAMED"] - new["NAMED"], "other_reason_found": sum("other" in r for r in rows),
            "groups": {g: share(count("new", [r for r in rows if r["group"] == g])) for g in C.GROUPS}}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("sample", choices=SAMPLES)
    p.add_argument("source", type=Path)
    p.add_argument("engine", type=Path)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    from c3x_explain_two_moves import evaluation_profile
    from refutation_words import bench
    if bench(a.engine) != 2593605 or not R.capability(a.engine)["pass"]:
        raise ValueError("ENGINE_GATE")
    make = R.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))
    module, n, published = SAMPLES[a.sample]
    start, lock, check = time.time(), threading.Lock(), a.out.with_suffix(".jsonl")
    saved = {x["case"]: x for x in map(json.loads, check.read_text().splitlines())} if check.exists() else {}
    roots = select(stream(make, module, a.source), n)
    print("selected", len(roots), round((time.time() - start) / 60, 1), flush=True)

    def one(root):
        if root["case"] not in saved:
            row = {"case": root["case"], **recount(make, root)}
            with lock, check.open("a") as f:
                f.write(json.dumps(row) + "\n")
                saved[root["case"]] = row
                if len(saved) % 40 == 0:
                    print(len(saved), round((time.time() - start) / 60, 1), flush=True)
        return saved[root["case"]]

    with ThreadPoolExecutor(2) as pool:
        rows = list(pool.map(one, roots))
    text = json.dumps({"sample": a.sample, "minutes": (time.time() - start) / 60, "summary": analyze(rows, published), "rows": rows}, indent=1)
    a.out.write_text(text)
    print(json.dumps(analyze(rows, published), indent=1))
    print("sha256", hashlib.sha256(text.encode()).hexdigest())


if __name__ == "__main__":
    main()
