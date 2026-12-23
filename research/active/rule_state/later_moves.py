"""Does a move deeper in the line explain what the first reply does not?

Preregistered 2026-12-23 (Claude) before any search with these moves forbidden.
Target: Product. Learner sentence at stake: "A is better than B because of h6,
two moves later", where `why` now says that none of the moves tried explains it.

In solved pawn endings (KPK_TRUTH_20261223) half of the silences of `why` missed
a reason, often a move that comes later in the line. `why` tries the first reply
to the worse move and the first follow-up of the better one, a pawn break and
castling. c3x_reason_check.later adds the opponent's moves at plies 3 and 5 of
the worse line and the mover's at plies 4 and 6 of the better line: at most
four, tried only when nothing else explains.

Data, only comparisons left without a reason by the corrected rule:
  MIDDLE  those of the 153 separated pairs of the two stored surveys (files,
          SHA-256 and private archive as in second_engine.py), with their
          stored gaps, bands and lines
  EXACT   those of the 160 pawn endings of kpk_reasons.py (result file SHA-256
          below), measured again to get bands and lines, truth by kpk_truth.py
Every option has a control: another legal move of the same position by hash,
judged alike. A move already tried by `why` is skipped, in options and
controls.

Gates (failure -> HOLD): bench 2,593,605 and capability probe; first five
MIDDLE pairs repeated identically; the EXACT pairs are again without a reason
when measured again (at least 90%).
  A  MIDDLE pairs with a later move that EXPLAINS minus pairs with a control
     that does, 95% pair bootstrap. ADDS: low end > 0 and share >= .10. CLOSED:
     high end of the share < .10. Else INCONCLUSIVE. Fewer than 40 pairs: HOLD.
  S  controls named, MIDDLE and EXACT together, at most .05 of those run.
  T  EXACT: later moves labelled EXPLAINS that explain exactly: at least .90 of
     them, and at least 10 labelled, else T fails (fewer than 10: HOLD).
Use fixed in advance: `why` tries later moves if A is ADDS and S and T pass,
says how many moves later the move comes, and otherwise stays as it is.
Reported: how many of the silences with an exact reason in the line are cured.
Scope: SF16, no history; the MIDDLE pairs were chosen because one method failed
on them, so the share says nothing about ordinary comparisons.
"""
import argparse
import hashlib
import json
import re
import subprocess
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import chess

import reason_coverage as C
import c3x_reason_check as R
from second_engine import SHAS, public, restore

KPK = "1aad304e0660248e7c9d7c6d0c5f9d69c82c4b89cda3f3790611059797006d3b"
is_ = lambda x: x["status"] == "EXPLAINS"


def unexplained(rows):
    """Separated survey rows without a reason under the present rule."""
    return [r for r in rows if r["status"] == "SEPARATED" and not any(is_(R.judge(r["gap_cp"], x["blocked_cp"], r["bands_cp"])) for x in r["reasons"].values())]


def options(fen, lines, tried, key):
    """[(family, ply, moves, control moves or None)] without moves already tried."""
    tried, out = {tuple(t) for t in tried}, []
    for (family, ply), o in R.later(chess.Board(fen), *lines).items():
        if tuple(o["moves"]) in tried:
            continue
        tried.add(tuple(o["moves"]))
        b = chess.Board(o["fen"])
        pool = sorted({tuple(R.option_moves(b, m)) for m in b.legal_moves} - tried)
        pick = pool[int(hashlib.sha256(f"later|{key}|{family}|{ply}".encode()).hexdigest(), 16) % len(pool)] if pool else None
        out.append((family, ply, o["moves"], list(pick) if pick else None))
    return out


def run(make, item, depths=R.DEPTHS):
    """item: {case, fen, pair, gap_cp, bands_cp, lines, tried}."""
    ban = lambda moves: R.judge(item["gap_cp"], R.blocked_gaps(make, item["fen"], item["pair"], moves, depths), item["bands_cp"])
    row = {k: item[k] for k in ("case", "source", "fen", "pair")} | {"options": []}
    for family, ply, moves, control in options(item["fen"], item["lines"], item["tried"], item["case"]):
        row["options"].append({"kind": family, "ply": ply, "moves": moves, **ban(moves), "control": control and {"moves": control, **ban(control)}})
    return row


def again(make, r, depths=R.DEPTHS):
    """A pawn ending measured anew: an item, or None if it now has a reason."""
    x = R.check(make, r["fen"], r["pair"], depths)
    if x["status"] != "SEPARATED" or x["better"] != r["pair"][0] or any(map(is_, x["reasons"].values())):
        return None
    return {"case": r["case"], "source": 3, "fen": r["fen"], "pair": r["pair"], "gap_cp": x["gap_cp"], "bands_cp": x["bands_cp"], "lines": x["lines"], "tried": [o["moves"] for o in x["reasons"].values()]}


def truth(row):
    import kpk_truth as K
    for o in row["options"]:
        o["exact"] = K.explains(row["fen"], *row["pair"], tuple(o["moves"]))
        if o["control"]:
            o["control"]["exact"] = K.explains(row["fen"], *row["pair"], tuple(o["control"]["moves"]))
    return row


def analyze(middle, exact, gates, draws=10000):
    any_ = lambda r: int(any(map(is_, r["options"])))
    ctrl = lambda r: int(any(o["control"] and is_(o["control"]) for o in r["options"]))
    share, d = C.interval([any_(r) for r in middle], draws), C.interval([any_(r) - ctrl(r) for r in middle], draws)
    runs = [o["control"] for r in middle + exact for o in r["options"] if o["control"]]
    s = {"named": sum(map(is_, runs)), "controls": len(runs)}
    s["pass"] = bool(runs) and s["named"] <= .05 * len(runs)
    said = [o for r in exact for o in r["options"] if is_(o)]
    t = {"named": len(said), "true": sum(o["exact"] for o in said)}
    t["status"] = "HOLD" if len(said) < 10 else "PASS" if t["true"] >= .9 * len(said) else "FAIL"
    ok = all(g["pass"] for g in gates.values())
    status = "HOLD" if not ok or len(middle) < 40 else "ADDS" if d["low"] > 0 and share["mean"] >= .1 else "CLOSED" if share["high"] < .1 else "INCONCLUSIVE"
    curable = [r for r in exact if any(o["exact"] for o in r["options"])]
    return {"gates": gates, "A": {"status": status, "pairs": len(middle), "explained": sum(map(any_, middle)), "by_control": sum(map(ctrl, middle)), "share": share, "difference": d}, "S": s, "T": t,
            "offer": status == "ADDS" and s["pass"] and t["status"] == "PASS",
            "exact": {"pairs": len(exact), "explained": sum(map(any_, exact)), "with_a_true_later_move": len(curable), "cured": sum(any(is_(o) and o["exact"] for o in r["options"]) for r in curable)},
            "by_place": {f"{k}@{p}": [sum(is_(o) for r in rs for o in r["options"] if (o["kind"], o["ply"]) == (k, p)), sum((o["kind"], o["ply"]) == (k, p) for r in rs for o in r["options"])] for rs in (middle,) for k, _, ps in R.LATER for p in ps}}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("first", "archive", "second", "kpk", "engine"):
        p.add_argument(name, type=Path)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    from c3x_explain_two_moves import evaluation_profile
    files = []
    for path, sha in ((a.first, SHAS[0]), (a.second, SHAS[1]), (a.kpk, KPK)):
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError(f"SHA {path.name}")
        files.append(json.loads(raw)["rows"])
    files[0] = restore(files[0], a.archive)
    nodes = int(re.search(r"Nodes searched\s*:\s*(\d+)", subprocess.run([str(a.engine), "bench"], capture_output=True, text=True).stderr).group(1))
    gates = {"engine": {"bench": nodes, "pass": nodes == 2593605 and R.capability(a.engine)["pass"]}}
    make = R.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))
    items = [{"case": r["case"], "source": n, "fen": r["fen"], "pair": [r["better"], r["worse"]], "gap_cp": r["gap_cp"], "bands_cp": r["bands_cp"], "lines": r["lines"], "tried": [x["moves"] for x in r["reasons"].values()]}
             for n, rows in enumerate(files[:2], 1) for r in unexplained(rows)]
    silent = [r for r in files[2] if "exact_replies" in r]
    print("middle", len(items), "exact", len(silent), flush=True)
    with ThreadPoolExecutor(2) as pool:
        middle = list(pool.map(lambda x: run(make, x), items))
        twice = list(pool.map(lambda x: run(make, x), items[:5]))
        anew = [x for x in pool.map(lambda r: again(make, r), silent) if x]
        exact = list(pool.map(lambda x: run(make, x), anew))
    gates["repeat"] = {"pass": middle[:5] == twice}
    gates["still_silent"] = {"pairs": len(anew), "of": len(silent), "pass": len(anew) >= .9 * len(silent)}
    with ProcessPoolExecutor(2) as pool:
        exact = list(pool.map(truth, exact))
    result = {"schema": "c3x-later-moves-v1", **analyze(middle, exact, gates)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": public(middle + exact)}, f, indent=1)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
