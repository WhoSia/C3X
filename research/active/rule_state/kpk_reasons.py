"""Are the reasons of `why` right where the truth is known?

Preregistered 2026-12-23 (Claude) before any engine search on these positions.
Target: Chess concepts (endgames, never studied here). Learner sentence at
stake: "Kd6 wins and Kd5 only draws, because of ...Kd7". So far every check of
such a sentence asked an engine. In king and pawn against king the game can be
solved exactly, also with one move forbidden (kpk_truth.py), so a named reason
is right or wrong.

Pairs: legal positions of the ending, either side to move, in order of
SHA-256(SEED | index), not over, with at least one move that keeps the best
result and one that spoils it (win to draw, or draw to loss); one of each kind
by hash. First 80 with White and 80 with Black to move.

Engine side: c3x_reason_check.check unchanged (SF16, depths 12-15), plus the
random reply and random follow-up of reason_coverage.py.
Exact side: a forbidden move explains if, with it forbidden to its side for the
whole line below the root, both moves lead to the same result.

  P  options labelled EXPLAINS that explain exactly / options labelled EXPLAINS,
     95% interval by pairs. Low end >= .8 TRUSTED; high end < .8 NOT_TRUSTED;
     else UNCLEAR. Fewer than 40 such options: HOLD.
  Q  options that explain exactly and are labelled EXPLAINS / options that
     explain exactly. Low end >= .8 COMPLETE; high end < .5 MISSES; else PARTIAL.
  N  pairs that the engine separates in the right direction without naming a
     reason: in how many is there a reply to the worse move that explains
     exactly? No rule; it says how often "no single move explains this" is true.
Gates (failure -> HOLD): bench 2,593,605 and capability probe; the number of
won states equals 2 x 111,282, the count of Stockfish's own table (checked state
by state in the test); first ten pairs repeated identically; exact labels taken
from the next pair with the same option kind must give a lower P than the true
ones (upper end of their interval below the true mean), else P only shows a
base rate.
Reported: pairs the engine does not separate or gets the wrong way round.

Scope: one tiny ending where one result is all that counts. A gap in
centipawns between two drawn or two won moves has no such truth. A high P here
does not carry over to middlegames; a low one would be a warning for them.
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
import kpk_truth as K

SEED, PER_SIDE, WINS = "C3X-kpk-reasons-20261223", 80, 2 * 111282
is_ = lambda x: x["status"] == "EXPLAINS"


def pairs():
    out, legal = {True: [], False: []}, K.graph()[0]
    truth = K.table()
    sha = lambda *x: hashlib.sha256("|".join(map(str, (SEED, *x))).encode()).hexdigest()
    states = [i for i in range(len(legal)) if legal[i]]
    for key, i in sorted((sha(i), i) for i in states):
        p, rest = i % 48 + 8, i // 48
        b = chess.Board(None)
        b.set_piece_at(rest // 64 % 64, chess.Piece(chess.KING, True)); b.set_piece_at(rest % 64, chess.Piece(chess.KING, False))
        b.set_piece_at(p, chess.Piece(chess.PAWN, True)); b.turn = rest // 4096 == 0
        if len(out[b.turn]) == PER_SIDE or b.is_check():
            continue
        results = {}
        for m in b.legal_moves:
            b.push(m); results[m.uci()] = truth.value(b) if b.turn == chess.BLACK else 1 - truth.value(b); b.pop()
        # results: 1 is good for the side to move
        good, bad = ([m for m, v in results.items() if v == x] for x in (1, 0))
        if good and bad:
            pick = lambda ms: min(ms, key=lambda m: sha(key, m))
            out[b.turn].append({"case": key, "fen": b.fen(), "pair": [pick(good), pick(bad)]})
        if all(len(v) == PER_SIDE for v in out.values()):
            break
    return out[True] + out[False]


def engine_side(make, item, depths=R.DEPTHS):
    r = R.check(make, item["fen"], item["pair"], depths)
    row = {**item, "status": r["status"], "right": r["better"] == item["pair"][0], "gap_cp": r["gap_cp"], "options": []}
    if r["status"] == "SEPARATED" and row["right"]:
        for f, x in r["reasons"].items():
            row["options"].append({"kind": f, "moves": x["moves"], "status": x["status"], "blocked_cp": x["blocked_cp"]})
        for f, moves in C.randoms(item["fen"], r["lines"], item["case"]).items():
            gaps = R.blocked_gaps(make, item["fen"], item["pair"], moves, depths)
            row["options"].append({"kind": f, "moves": moves, "status": R.judge(r["gap_cp"], gaps, r["bands_cp"])["status"], "blocked_cp": gaps})
    return row


def truth_side(row):
    """Exact labels; for pairs without a named reason also every reply."""
    a, b = row["pair"]
    for o in row["options"]:
        o["exact"] = K.explains(row["fen"], a, b, tuple(o["moves"]))
    if row["options"] and not any(is_(o) for o in row["options"] if o["kind"] in R.FAMILIES):
        board = chess.Board(row["fen"]); board.push_uci(b)
        replies = {tuple(R.option_moves(board, m)) for m in board.legal_moves}
        row["exact_replies"] = sorted(r[0] for r in replies if K.explains(row["fen"], a, b, r))
    return row


def ratio(groups, draws=10000):
    """[(hits, total)] per pair -> share with pairs resampled."""
    import random
    groups, rng = [g for g in groups if g[1]], random.Random(0)
    if not groups:
        return {"mean": None, "low": None, "high": None, "hits": 0, "of": 0}
    share = lambda gs: sum(h for h, _ in gs) / sum(n for _, n in gs)
    boot = sorted(share(rng.choices(groups, k=len(groups))) for _ in range(draws))
    return {"mean": share(groups), "low": boot[int(.025 * draws)], "high": boot[int(.975 * draws) - 1], "hits": sum(h for h, _ in groups), "of": sum(n for _, n in groups)}


def analyze(rows, gates, draws=10000):
    used = [r for r in rows if r["options"]]
    p = ratio([(sum(o["exact"] for o in r["options"] if is_(o)), sum(map(is_, r["options"]))) for r in used], draws)
    q = ratio([(sum(is_(o) for o in r["options"] if o["exact"]), sum(o["exact"] for o in r["options"])) for r in used], draws)
    other = []
    for i, r in enumerate(used):
        later = {}
        for s in used[i + 1:] + used[:i]:
            for o in s["options"]:
                later.setdefault(o["kind"], o["exact"])
        mine = [o for o in r["options"] if is_(o) and o["kind"] in later]
        other.append((sum(later[o["kind"]] for o in mine), len(mine)))
    swapped = ratio(other, draws)
    gates = {**gates, "swapped": {**swapped, "pass": p["mean"] is not None and swapped["high"] is not None and swapped["high"] < p["mean"]}}
    ok = all(g["pass"] for g in gates.values()) and p["of"] >= 40
    p["status"] = "HOLD" if not ok else "TRUSTED" if p["low"] >= .8 else "NOT_TRUSTED" if p["high"] < .8 else "UNCLEAR"
    q["status"] = "HOLD" if not ok else "COMPLETE" if q["low"] >= .8 else "MISSES" if q["high"] < .5 else "PARTIAL"
    kinds = sorted({o["kind"] for r in used for o in r["options"]})
    cell = lambda k: {f"{'says' if s else 'silent'}/{'true' if e else 'false'}": sum(is_(o) == s and o["exact"] == e for r in used for o in r["options"] if o["kind"] == k) for s in (True, False) for e in (True, False)}
    silent = [r for r in used if "exact_replies" in r]
    return {"gates": gates, "P": p, "Q": q, "N": {"without_reason": len(silent), "an_exact_reply_exists": sum(bool(r["exact_replies"]) for r in silent)}, "by_kind": {k: cell(k) for k in kinds},
            "pairs": {"all": len(rows), "used": len(used), "not_separated": sum(r["status"] == "NOT_SEPARATED" for r in rows), "hold": sum(r["status"] == "HOLD_INCOMPLETE" for r in rows),
                      "wrong_way": sum(r["status"] == "SEPARATED" and not r["right"] for r in rows)}}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("engine", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--searched", type=Path, required=True, help="engine rows, written once and reused")
    a = p.parse_args()
    from c3x_explain_two_moves import evaluation_profile
    nodes = int(re.search(r"Nodes searched\s*:\s*(\d+)", subprocess.run([str(a.engine), "bench"], capture_output=True, text=True).stderr).group(1))
    gates = {"engine": {"bench": nodes, "pass": nodes == 2593605 and R.capability(a.engine)["pass"]}, "table": {"wins": int(K.table().win.sum()), "pass": int(K.table().win.sum()) == WINS}}
    make = R.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))
    jobs = pairs()
    print("pairs", len(jobs), flush=True)
    if not a.searched.exists():
        with ThreadPoolExecutor(2) as pool:
            both = [list(pool.map(lambda x: engine_side(make, x), part)) for part in (jobs, jobs[:10])]
        a.searched.write_text(json.dumps(both), encoding="utf-8")
    rows, again = json.loads(a.searched.read_text(encoding="utf-8"))
    gates["repeat"] = {"pass": rows[:10] == again}
    print("searched", flush=True)
    with ProcessPoolExecutor(2) as pool:
        rows = list(pool.map(truth_side, rows))
    result = {"schema": "c3x-kpk-reasons-v1", **analyze(rows, gates)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": rows}, f, indent=1)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
