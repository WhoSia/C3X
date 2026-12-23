"""When no single move explains the difference: a later move, two moves, two replies?

Preregistered 2026-12-24 (Claude) before any search on these positions.
Target: Search and planning. Learner sentences at stake, each where `why` now
says that none of the moves tried explains the difference:
  A LATER     "A is better because of h6, two moves later"
  B TOGETHER  "it takes both: the reply Nf6 and your own follow-up d4"
  C TWO_REPLIES  "after B there are two good answers, Nf6 and Qd7"

LATER_MOVES_20261223 left A open: +13 points [0, 26] on 53 pairs. This is the
fresh cohort it asked for, with its rule unchanged. B and C are new. C comes
from the solved pawn endings, where half of the silences had another reply.

Positions (frozen): rozim/ChessData aaadf90e, Bundesliga/bl*.pgn, read by no
earlier study. Standard start, no errors, >= 30 plies, each game once, order by
SHA-256(SEED | moves); position, groups ERROR and CLOSE, depth 11 and windows as
in reason_coverage.py. Batches of 40 ERROR and 40 CLOSE pairs until a batch ends
with >= 220 silences, or 18 batches, or 90 minutes of searching pairs. The
stop looks at no outcome of A, B or C.
Silence: separated beyond noise at depths 12-15 and none of the four families
of `why` EXPLAINS. Work stops at the first depth that already decides against a
pair or a ban; that cannot change a verdict, and gate "same" checks it.

Bans, judged by the product rule (at most half the gap left and a shift beyond
noise at every depth):
  A  up to four moves of c3x_reason_check.later; control per move: another legal
     move of the same position by hash
  B  REPLY and FOLLOW_UP forbidden together; controls: each of them with a
     random legal move at the place of the other. One success is enough for the
     control, so it has two chances against one
  C  REPLY and the reply the engine chooses when REPLY is forbidden (depth 15);
     control: REPLY and a random third reply
SOLVED: pawn endings of kpk_reasons.py in the same order, numbers 81 to 200 per
side (never searched), silent ones only; truth by kpk_truth.py.

Gates (failure -> HOLD): bench 2,593,605 and capability probe; first ten pairs
of the first batch give the same silence verdict as c3x_reason_check.check;
first five silences repeated identically.
Verdict for each of A, B, C over silences: share = pairs explained, D = share
minus share of the control, pair bootstrap. ADDS: low end of D > 0 and share >=
.10. CLOSED: high end of the share < .10. Else INCONCLUSIVE. A keeps its 95%
interval; B and C, both new, use 97.5%. Fewer than 80 silences: HOLD.
  S  controls that EXPLAIN / controls run: at most .05 for A, .10 for B and C.
  T  SOLVED: options of the kind labelled EXPLAINS that explain exactly: at
     least .90; fewer than 10 labelled: HOLD.
Use fixed in advance: `why` tries a kind only if it ADDS and S and T pass, and
only when nothing else explains. Otherwise the kind stays out; CLOSED kinds are
not tried again.
Reported: A pooled with the 53 exposed pairs; overlap of the kinds; share of
silences left when all three are tried; both groups.
Scope: SF16, no history. Silences are chosen because one method failed on
them; shares say nothing about ordinary comparisons. A timing run on 24 exposed
Tilburg pairs (5 silences) came first; it is not part of any count.
"""
import argparse
import hashlib
import json
import re
import subprocess
import threading
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import chess

import reason_coverage as C
import c3x_reason_check as R
import castling_claim_fresh as F
import later_moves as M

SEED, BATCH, WANT, BATCHES, MINUTES = "C3X-fresh-silences-20261224", 40, 220, 18, 90
KINDS = {"A": .95, "B": .975, "C": .975}
SPECIFIC = {"A": .05, "B": .10, "C": .10}
explains = lambda x: bool(x) and x["status"] == "EXPLAINS"


def games(folder):
    import chess.pgn
    out = {}
    for path in sorted(folder.glob("bl*.pgn")):
        with path.open(encoding="latin-1") as f:
            while (g := chess.pgn.read_game(f)) is not None:
                moves = [m.uci() for m in g.mainline_moves()]
                if not g.errors and "FEN" not in g.headers and len(moves) >= 30:
                    out[" ".join(moves)] = moves
    return list(out.values())


def ban(make, item, moves, depths=R.DEPTHS):
    """Product verdict on a ban; stops at the first depth that rules EXPLAINS out."""
    pair, got = [chess.Move.from_uci(m) for m in item["pair"]], []
    with make(moves) as (engine, _):
        for i, d in enumerate(depths):
            a, b = (R.observe(engine, item["fen"], [m], d) for m in pair)
            got.append(R.gap(a, b))
            if got[-1] is None or got[-1] > R.HALF * item["gap_cp"][i]:
                return {"status": "NO", "blocked_cp": got}
    status = R.judge(item["gap_cp"], got, item["bands_cp"])["status"]
    return {"status": status if status == "EXPLAINS" else "NO", "blocked_cp": got}


def silence(make, root, depths=R.DEPTHS):
    """{"status": NOISE | HOLD | NAMED | SILENT}, with an item when SILENT."""
    fen, pair = root["fen"], list(root["pair"])
    gaps, bands = [], []
    with make() as (engine, _):
        for d in depths:
            g, b, lines = R.measure(engine, fen, pair, (d,))
            if g[0] is None or b[0] is None:
                return {"status": "HOLD"}
            if abs(g[0]) <= b[0]:
                return {"status": "NOISE"}
            gaps += g; bands += b
    if sum(gaps) < 0:
        pair, gaps, lines = pair[::-1], [-g for g in gaps], lines[::-1]
    if R.judge(gaps, gaps, bands)["status"] == "NOT_SEPARATED":
        return {"status": "NOISE"}
    item = {"case": root["case"], "group": root.get("group"), "fen": fen, "pair": pair, "gap_cp": gaps, "bands_cp": bands, "lines": lines}
    found = R.proposals(chess.Board(fen), *lines)
    for moves, o in {tuple(o["moves"]): o for o in reversed(found.values())}.items():
        got = ban(make, item, moves, depths)
        if explains(got):
            return {"status": "NAMED", "pair": pair, "item": {**item, "option": {**o, "blocked_cp": got["blocked_cp"]}}}
    return {"status": "SILENT", **item, "tried": {k: o["moves"] for k, o in found.items()}}


def at(fen, line, ply):
    b = chess.Board(fen)
    for m in line[:ply]:
        b.push_uci(m)
    return b


def other(board, taken, key):
    """Another legal move by hash, as codes, or None."""
    pool = sorted({tuple(R.option_moves(board, m)) for m in board.legal_moves} - {tuple(t) for t in taken})
    return list(pool[int(hashlib.sha256(key.encode()).hexdigest(), 16) % len(pool)]) if pool else None


def second_reply(make, item, reply, depth):
    """The engine's answer to the worse move when its first answer is forbidden."""
    with make(reply) as (engine, _):
        line = R.observe(engine, item["fen"], [chess.Move.from_uci(item["pair"][1])], depth)["pv"]
    board = at(item["fen"], item["pair"][1:], 1)
    if len(line) < 2 or chess.Move.from_uci(line[1]) not in board.legal_moves:
        return None
    moves = R.option_moves(board, chess.Move.from_uci(line[1]))
    return None if set(moves) & set(reply) else moves


def explore(make, item, depths=R.DEPTHS):
    """Every option and control of one silence: {kind: [{moves, status, controls}]}."""
    fen, case, (better, worse) = item["fen"], item["case"], item["lines"]
    reply, follow = item["tried"].get("REPLY"), item["tried"].get("FOLLOW_UP")
    test = lambda moves: moves and {"moves": moves, **ban(make, item, moves, depths)}
    out = {"A": [], "B": [], "C": []}
    for family, ply, moves, control in M.options(fen, item["lines"], item["tried"].values(), case):
        out["A"].append({"place": f"{family}@{ply}", **test(moves), "controls": [c for c in [test(control)] if c]})
    if reply and follow:
        r = other(at(fen, worse, 1), [reply], f"together|{case}|reply")
        f = other(at(fen, better, 2), [follow], f"together|{case}|follow")
        out["B"].append({**test(reply + follow), "controls": [test(m) for m in (r and r + follow, f and reply + f) if m]})
    if reply:
        two = second_reply(make, item, reply, depths[-1])
        if two:
            third = other(at(fen, worse, 1), [reply, two], f"replies|{case}")
            out["C"].append({**test(reply + two), "controls": [test(reply + third)] if third else []})
    return {**item, "options": out}


def truth(row):
    import kpk_truth as K
    for group in row["options"].values():
        for o in group:
            o["exact"] = K.explains(row["fen"], *row["pair"], tuple(o["moves"]))
    return row


def interval(values, level, draws):
    import random
    if not values:
        return {"mean": None, "low": None, "high": None}
    rng, tail = random.Random(0), (1 - level) / 2
    means = sorted(sum(rng.choices(values, k=len(values))) / len(values) for _ in range(draws))
    return {"mean": sum(values) / len(values), "low": means[int(tail * draws)], "high": means[int((1 - tail) * draws) - 1]}


def analyze(rows, solved, gates, draws=10000):
    ok = all(g["pass"] for g in gates.values()) and len(rows) >= 80
    hit = lambda r, k: int(any(map(explains, r["options"][k])))
    ctrl = lambda r, k: int(any(explains(c) for o in r["options"][k] for c in o["controls"]))
    out = {"gates": gates, "silences": len(rows), "kinds": {}}
    for k, level in KINDS.items():
        share, d = interval([hit(r, k) for r in rows], level, draws), interval([hit(r, k) - ctrl(r, k) for r in rows], level, draws)
        runs = [c for r in rows for o in r["options"][k] for c in o["controls"]]
        said = [o for r in solved for o in r["options"][k] if explains(o)]
        s = {"named": sum(map(explains, runs)), "controls": len(runs)}
        s["pass"] = bool(runs) and s["named"] <= SPECIFIC[k] * len(runs)
        t = {"named": len(said), "true": sum(o["exact"] for o in said), "true_options": sum(o["exact"] for r in solved for o in r["options"][k])}
        t["status"] = "HOLD" if len(said) < 10 else "PASS" if t["true"] >= .9 * len(said) else "FAIL"
        status = "HOLD" if not ok else "ADDS" if d["low"] > 0 and share["mean"] >= .1 else "CLOSED" if share["high"] < .1 else "INCONCLUSIVE"
        out["kinds"][k] = {"status": status, "tested": sum(bool(r["options"][k]) for r in rows), "explained": sum(hit(r, k) for r in rows), "by_control": sum(ctrl(r, k) for r in rows),
                           "share": share, "difference": d, "S": s, "T": t, "offer": status == "ADDS" and s["pass"] and t["status"] == "PASS",
                           "groups": {g: [sum(hit(r, k) for r in rows if r["group"] == g), sum(ctrl(r, k) for r in rows if r["group"] == g), sum(r["group"] == g for r in rows)] for g in C.GROUPS}}
    sets = ["".join(k for k in KINDS if hit(r, k)) or "none" for r in rows]
    out["overlap"] = {s: sets.count(s) for s in sorted(set(sets))}
    out["solved_silences"] = len(solved)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", type=Path, help="folder with bl*.pgn")
    p.add_argument("engine", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--checkpoint", type=Path, required=True)
    a = p.parse_args()
    from c3x_explain_two_moves import evaluation_profile
    import kpk_reasons as K
    nodes = int(re.search(r"Nodes searched\s*:\s*(\d+)", subprocess.run([str(a.engine), "bench"], capture_output=True, text=True).stderr).group(1))
    gates = {"engine": {"bench": nodes, "pass": nodes == 2593605 and R.capability(a.engine)["pass"]}}
    if not gates["engine"]["pass"]:
        raise ValueError("ENGINE_GATE")
    make = R.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))
    digest, lock, saved = hashlib.sha256(a.engine.read_bytes()).hexdigest(), threading.Lock(), F.resume(a.checkpoint, hashlib.sha256(a.engine.read_bytes()).hexdigest())

    def kept(step, fn, root):
        if (root["case"], step) in saved:
            return saved[root["case"], step]
        row = json.loads(json.dumps(fn(make, root)))
        with lock, a.checkpoint.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"engine": digest, "case": root["case"], "repeat": step, "row": row}) + "\n")
        return row

    def stream():
        seen = set()
        with make() as (engine, _):
            for key, moves in sorted((C.key_of(SEED, m), m) for m in games(a.source)):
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

    roots, waiting, done, silent, spent = stream(), {g: [] for g in C.GROUPS}, [], [], 0
    first = None
    with ThreadPoolExecutor(2) as pool:
        for n in range(BATCHES):
            while min(map(len, waiting.values())) < BATCH and (r := next(roots, None)):
                waiting[r["group"]].append(r)
            batch = [r for g in C.GROUPS for r in waiting[g][:BATCH]]
            waiting = {g: v[BATCH:] for g, v in waiting.items()}
            first = first or batch[:5] + batch[BATCH:BATCH + 5]
            start = time.time()
            done += pool.map(lambda r: kept("silence", silence, r), batch)
            spent += time.time() - start
            silent = [x for x in done if x["status"] == "SILENT"]
            print("batch", n + 1, "pairs", len(done), "silent", len(silent), "minutes", round(spent / 60, 1), flush=True)
            if len(silent) >= WANT or spent > 60 * MINUTES or len(batch) < 2 * BATCH:
                break
        full = list(pool.map(lambda r: kept("full", lambda mk, x: R.check(mk, x["fen"], x["pair"]), r), first))
        verdict = lambda x: {"NOT_SEPARATED": "NOISE", "HOLD_INCOMPLETE": "HOLD"}.get(x["status"]) or ("NAMED" if any(map(explains, x["reasons"].values())) else "SILENT")
        quick = {json.dumps(r["case"]): kept("silence", silence, r)["status"] for r in first}
        gates["same"] = {"quick": list(quick.values()), "full": [verdict(x) for x in full]}
        # the quick pass may stop at noise before it meets a missing score
        gates["same"]["pass"] = all(q == f or {q, f} == {"NOISE", "HOLD"} for q, f in zip(gates["same"]["quick"], gates["same"]["full"]))
        rows = list(pool.map(lambda x: kept("explore", explore, x), silent))
        gates["repeat"] = {"pass": rows[:5] == [json.loads(json.dumps(explore(make, x))) for x in silent[:5]]}
        print("explored", len(rows), flush=True)
        K.PER_SIDE = 200
        every = K.pairs()
        fresh = every[80:200] + every[280:400]
        ended = [x for x in pool.map(lambda r: kept("silence", silence, r), fresh)]
        right = [x for x, r in zip(ended, fresh) if x["status"] == "SILENT" and x["pair"] == r["pair"]]
        solved = list(pool.map(lambda x: kept("explore", explore, x), right))
    print("solved endings", len(fresh), "silent", len(solved), flush=True)
    with ProcessPoolExecutor(2) as pool:
        solved = list(pool.map(truth, solved))
    count = lambda xs: {s: sum(x["status"] == s for x in xs) for s in ("NOISE", "HOLD", "NAMED", "SILENT")}
    result = {"schema": "c3x-fresh-silences-v1", "engine_sha256": digest, "pairs": count(done), "endings": count(ended), "minutes": spent / 60, **analyze(rows, solved, gates)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": rows, "solved": solved}, f, indent=1)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
