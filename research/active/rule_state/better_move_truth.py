"""Are the replies that c3x_better_move names true reasons in solved pawn endings?

Preregistered 2026-12-24 (Claude) before any of these pairs is searched. Target:
Chess concepts. Sentence at stake: "this king move only draws: ...Kd6 comes, and
after the right move the king guards d6". On other pairs `why`, which tries only
the first reply and the first follow-up, stayed silent 33 times although 17 had a
true reply (KPK_TRUTH_20261223). The new module tries up to four replies and the
opponent's answers to other good moves.

Pairs: kpk_reasons.py numbers 441 to 500 per side to move, 120 in all, never
searched. A pair is used if the engine separates it in the right direction.
Truth: a reply r is a reason if A and B have the same result when r is missing for
the whole line (kpk_truth.explains). Known for every legal reply to B.

  PRECISION over all named replies; over the one that is told.
  FOUND over pairs that have a true reply: the told reply is true. FIRST is the
  same for the engine's first reply alone, judged by the same ban.
Rules, 95%: TRUE if the lower Wilson end of the precision of told replies >= .90;
FALSE if the upper end < .90; else UNCLEAR. BETTER if FOUND minus FIRST, pair
bootstrap, has its low end > 0; NOT_BETTER if the high end < .05; else UNCLEAR.
Fewer than 40 told replies or 40 pairs with a true reply: HOLD.
Chance level reported: share of true replies among all legal replies.
How the better move stops the reply is a rule of chess and is not scored; its
kinds are counted. Gates (else HOLD): bench 2,593,605, capability.
Scope: one ending in which the engine knows the result.
"""
import argparse
import hashlib
import json
import random
import re
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import chess

import kpk_reasons as P
import c3x_better_move as B
import c3x_reason_check as R

FIRST, LAST = 440, 500


def pairs():
    P.PER_SIDE = LAST
    every = P.pairs()
    return every[FIRST:LAST] + every[LAST + FIRST:2 * LAST]


def ask(make, item):
    a, b = item["pair"]
    with make() as (engine, _):
        gaps, bands, lines = R.measure(engine, item["fen"], [a, b], R.DEPTHS)
        ok = R.judge(gaps, gaps, bands)["status"] not in ("HOLD_INCOMPLETE", "NOT_SEPARATED")
        options = B.wanted(engine, chess.Board(item["fen"]), chess.Move.from_uci(a), chess.Move.from_uci(b)) if ok else {}
    if not ok:
        return {**item, "status": "NOT_USED", "gap_cp": gaps}
    card = B.explain(make, item["fen"], a, b, {"gap_cp": gaps, "bands_cp": bands, "lines": lines}, candidates=options)
    return {**item, "status": "USED", "card": card, "text": B.words(card), "first": list(next(iter(options), ()))}


def truth(row):
    import kpk_truth as K
    at = chess.Board(row["fen"])
    at.push_uci(row["pair"][1])
    replies = {tuple(R.option_moves(at, m)) for m in at.legal_moves}
    row["replies"], row["true"] = len(replies), sorted(r[0] for r in replies if K.explains(row["fen"], *row["pair"], r))
    return row


def wilson(k, n, z=1.959964):
    if not n:
        return [0.0, 1.0]
    p, d = k / n, 1 + z * z / n
    m, w = p + z * z / (2 * n), z * ((p * (1 - p) + z * z / (4 * n)) / n) ** .5
    return [(m - w) / d, (m + w) / d]


def summary(rows, draws=10000):
    used = [r for r in rows if r["status"] == "USED"]
    is_true = lambda r, codes: codes[0] in r["true"]
    named = [(is_true(r, x["codes"])) for r in used for x in r["card"].get("reasons", [])]
    told = [is_true(r, r["card"]["reason"]["codes"]) for r in used if r["card"]["status"] == "EXPLAINED"]
    have = [r for r in used if r["true"]]
    cell = lambda r: (r["card"]["status"] == "EXPLAINED" and is_true(r, r["card"]["reason"]["codes"]),
                      any(x["codes"] == r["first"] and is_true(r, x["codes"]) for x in r["card"].get("reasons", [])))
    cells = [cell(r) for r in have]
    out = {"used": len(used), "named": [sum(named), len(named)], "told": [sum(told), len(told)], "told_wilson": wilson(sum(told), len(told)), "pairs_with_a_true_reply": len(have),
           "found": sum(x for x, _ in cells), "first": sum(y for _, y in cells), "chance": [sum(len(r["true"]) for r in used), sum(r["replies"] for r in used)]}
    if len(told) < 40 or len(have) < 40:
        return {**out, "precision": "HOLD", "search": "HOLD"}
    rng, got = random.Random(20261224), []
    for _ in range(draws):
        s = rng.choices(cells, k=len(cells))
        got.append(sum(x - y for x, y in s) / len(s))
    got.sort()
    low, high = got[int(.025 * draws)], got[int(.975 * draws) - 1]
    lo, hi = out["told_wilson"]
    return {**out, "gain": [low, high], "precision": "TRUE" if lo >= .90 else "FALSE" if hi < .90 else "UNCLEAR", "search": "BETTER" if low > 0 else "NOT_BETTER" if high < .05 else "UNCLEAR"}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("engine", type=Path)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    from c3x_explain_two_moves import evaluation_profile
    start = time.time()
    nodes = int(re.search(r"Nodes searched\s*:\s*(\d+)", subprocess.run([str(a.engine), "bench"], capture_output=True, text=True).stderr).group(1))
    gates = {"bench": nodes == 2593605, "can_forbid": R.capability(a.engine)["pass"]}
    make = R.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))
    with ThreadPoolExecutor(2) as pool:
        rows = list(pool.map(lambda i: ask(make, i), pairs()))
    done = [truth(r) if r["status"] == "USED" else r for r in rows]
    result = summary(done)
    if not all(gates.values()):
        result["precision"] = result["search"] = "HOLD"
    kinds = {}
    for r in done:
        if r["status"] == "USED" and r["card"]["status"] == "EXPLAINED":
            k = (r["card"]["reason"]["how"] or {"kind": "NOTHING_VISIBLE"})["kind"]
            kinds[k] = kinds.get(k, 0) + 1
    out = {"schema": "c3x-better-move-truth-v1", "engine_sha256": hashlib.sha256(a.engine.read_bytes()).hexdigest(), "gates": gates, "minutes": (time.time() - start) / 60, "main": result, "kinds": kinds, "rows": done}
    a.out.write_text(json.dumps(out))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
