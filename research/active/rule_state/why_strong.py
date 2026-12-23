"""Why is the named move strong: does it win, threaten or stop something?

Preregistered 2026-12-24 (Claude) before any search on these positions.
Target: Chess concepts. `why` can say "A is better than B because of the reply
Nxd4", and stops there. Learner sentences at stake, one per kind:
  WINS       "Nxd4 wins a pawn: without it the material stays level"
  THREATENS  "Nxd4 threatens Qxg2; if Qxg2 could not be played, most of the
             difference would be gone"
  STOPS      "Nxd4 stops your e5; without e5 the move Nxd4 is not needed"
Definitions and code: product/c3x_move_strength.py, not called by `why` yet.

Positions (frozen): rozim/ChessData aaadf90e, Chessopolis.com/{ITALY, IRISH,
SWEDEN-A}.pgn, national championships and club events, read by no earlier
study. Everything else as in fresh_silences.py: seed below, one position per
game, groups ERROR and CLOSE, batches of 40 and 40, separated at depths 12-15.
Used: pairs with a reason from the four families; the first that EXPLAINS, in
the order reply, then the rest. Stop after a batch with >= 240 such pairs, or
14 batches, or 60 minutes. The stop looks at no outcome below.

Controls, one per kind and pair, judged by the same rule:
  WINS       a random legal move at R's place is forbidden instead of R; the
             control also succeeds if R's own ban GAINS a pawn at every depth
             (lines wander, and that is as likely in either direction)
  THREATENS  a random legal move T' in the position after the pass
  STOPS      a random legal move P' in the position after the pass, not asked
             whether R stops it, so the control is the easier one
Reported, no rule: THREATENS with the second-best move after the pass (is T
special or is any good move enough?); STOPS where the gap returns but R does
not stop P; T already legal before R; the overlap of kinds; groups; family.

SOLVED: pawn endings of kpk_reasons.py, numbers 201 to 320 per side, never
searched; pairs named in the right direction. Truth by kpk_truth.py. THREATENS
is true if forbidding T alone makes the results of the two moves equal; STOPS
if forbidding R does and forbidding R and P does not.

Gates (failure -> HOLD): bench 2,593,605 and capability probe; first ten pairs
have the same verdict from c3x_reason_check.check; first five named pairs
repeated identically.
Verdict per kind over named pairs: share, D = share minus share of control,
pair bootstrap, 98.33% intervals (three kinds). ADDS: low end of D > 0 and
share >= .10. CLOSED: high end of the share < .10. Else INCONCLUSIVE. Fewer
than 80 named pairs: HOLD.
  S  controls that succeed / controls run at most .10.
  T  THREATENS and STOPS: said and true / said at least .90; fewer than 10
     said: HOLD. WINS is a fact about the two lines and has no T.
Use fixed in advance: `why` says a kind only if it ADDS and S (and T) pass.
If the second-best move after the pass closes the gap in at least half as many
pairs as T, the sentence may not call T the reason, only an example of what
follows.
Scope: SF16, no history, amateur and master games mixed. WINS compares two
lines, not all play. A share of k% means the other pairs keep a named move
without a stated purpose. No learner is tested. A timing run on eight exposed
Bundesliga pairs, whose named moves came from the second pass, went first (one
WINS, no other yes); it is in no count.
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
import c3x_move_strength as W
import c3x_reason_check as R
import castling_claim_fresh as F
import fresh_silences as Q

SEED, BATCH, WANT, BATCHES, MINUTES = "C3X-why-strong-20261224", 40, 240, 14, 60
FILES = {"ITALY.pgn": "2449a859c3aca75853d588e6ff857a7f1f7b46815ab8b428935da91e51a4f979",
         "IRISH.pgn": "333d9675a0d2f92e07dc182e6b16e0e66d769b6ce669b8432cb60f53a52c2213",
         "SWEDEN-A.pgn": "005cb414b7b3cdb6a406e41a72aeb14d07fa296b48c0a3d27880250be9ce7db9"}
KINDS, LEVEL, SPECIFIC = ("WINS", "THREATENS", "STOPS"), 1 - .05 / 3, .10


def games(folder):
    import chess.pgn
    out = {}
    for name, sha in FILES.items():
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != sha:
            raise ValueError(f"SHA {name}")
        with (folder / name).open(encoding="latin-1") as f:
            while (g := chess.pgn.read_game(f)) is not None:
                moves = [m.uci() for m in g.mainline_moves()]
                if not g.errors and "FEN" not in g.headers and len(moves) >= 30:
                    out[" ".join(moves)] = moves
    return list(out.values())


def explore(make, item, depths=R.DEPTHS):
    """strength() of the named move with one control per kind."""
    got, (before, after) = W.strength(make, item, depths), W.boards(item)
    named, case, controls = item["option"]["moves"], item["case"], {}
    m = Q.other(before, [named], f"wins|{case}")
    gain = W.won(got["free_points"], W.points(make, item, m, depths)) if m else 0
    controls["WINS"] = {"moves": m, "yes": gain >= W.POINT or got["WINS"]["points"] <= -W.POINT}
    after_pass, before_pass = W.passed(after), W.passed(before)
    t = after_pass and Q.other(after_pass, [named, got["THREATENS"].get("moves", [])], f"threat|{case}")
    controls["THREATENS"] = {"moves": t, **W.closes(make, item, t, depths)} if t else None
    p = before_pass and Q.other(before_pass, [got["STOPS"].get("moves", [])], f"stops|{case}")
    controls["STOPS"] = {"moves": p, **W.restores(make, item, p, depths)} if p else None
    second = None
    if "moves" in got["THREATENS"]:
        rest = [x for x in after_pass.legal_moves if not set(R.option_moves(after_pass, x)) & set(got["THREATENS"]["moves"] + named)]
        if rest:
            with make() as (engine, _):
                best = R.observe(engine, after_pass.fen(), rest, depths[-1])["best"]
            if best:
                moves = R.option_moves(after_pass, chess.Move.from_uci(best))
                second = {"moves": moves, **W.closes(make, item, moves, depths)}
        got["THREATENS"]["old"] = chess.Move.from_uci(got["THREATENS"]["uci"]) in before.legal_moves
    return {**item, **got, "controls": controls, "second": second}


def truth(row):
    import kpk_truth as K
    fen, pair, r = row["fen"], row["pair"], tuple(row["option"]["moves"])
    if "moves" in row["THREATENS"]:
        row["THREATENS"]["exact"] = K.explains(fen, *pair, tuple(row["THREATENS"]["moves"]))
    if "moves" in row["STOPS"]:
        row["STOPS"]["exact"] = K.explains(fen, *pair, r) and not K.explains(fen, *pair, r + tuple(row["STOPS"]["moves"]))
    return row


def analyze(rows, solved, gates, draws=10000):
    ok = all(g["pass"] for g in gates.values()) and len(rows) >= 80
    hit = lambda r, k: int(r[k]["yes"])
    ctrl = lambda r, k: int(bool(r["controls"][k]) and r["controls"][k]["yes"])
    out = {"gates": gates, "named": len(rows), "kinds": {}}
    for k in KINDS:
        share = Q.interval([hit(r, k) for r in rows], LEVEL, draws)
        d = Q.interval([hit(r, k) - ctrl(r, k) for r in rows], LEVEL, draws)
        run = sum(bool(r["controls"][k]) for r in rows)
        s = {"succeed": sum(ctrl(r, k) for r in rows), "controls": run}
        s["pass"] = run > 0 and s["succeed"] <= SPECIFIC * run
        said = [r[k]["exact"] for r in solved if hit(r, k)] if k != "WINS" else []
        t = {"said": len(said), "true": sum(said), "true_options": sum(bool(r[k].get("exact")) for r in solved), "options": sum("exact" in r[k] for r in solved)}
        t["status"] = "NOT_ASKED" if k == "WINS" else "HOLD" if len(said) < 10 else "PASS" if sum(said) >= .9 * len(said) else "FAIL"
        status = "HOLD" if not ok else "ADDS" if d["low"] > 0 and share["mean"] >= .1 else "CLOSED" if share["high"] < .1 else "INCONCLUSIVE"
        cell = lambda key, v: [sum(hit(r, k) for r in rows if key(r) == v), sum(key(r) == v for r in rows)]
        out["kinds"][k] = {"status": status, "yes": sum(hit(r, k) for r in rows), "asked": sum(k == "WINS" or "moves" in r[k] for r in rows), "share": share, "difference": d, "S": s, "T": t,
                           "offer": status == "ADDS" and s["pass"] and t["status"] in ("NOT_ASKED", "PASS"),
                           "groups": {g: cell(lambda r: r["group"], g) for g in C.GROUPS}, "lines": {x: cell(lambda r: r["option"]["line"], x) for x in ("worse", "better")}}
    seconds = [r for r in rows if r["second"]]
    out["second"] = {"asked": len(seconds), "yes": sum(r["second"]["yes"] for r in seconds), "threat_yes": sum(hit(r, "THREATENS") for r in seconds)}
    out["second"]["threat_is_special"] = out["second"]["yes"] < .5 * out["second"]["threat_yes"]
    out["restored_but_not_stopped"] = sum(bool(r["STOPS"].get("restored")) and not hit(r, "STOPS") for r in rows)
    out["threat_was_legal_before"] = sum(hit(r, "THREATENS") and bool(r["THREATENS"].get("old")) for r in rows)
    sets = ["+".join(k for k in KINDS if hit(r, k)) or "none" for r in rows]
    out["overlap"] = {s: sets.count(s) for s in sorted(set(sets))}
    out["solved"] = len(solved)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", type=Path, help="folder with the three files")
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
    digest, lock = hashlib.sha256(a.engine.read_bytes()).hexdigest(), threading.Lock()
    saved = F.resume(a.checkpoint, digest)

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

    roots, waiting, done, named, spent, first = stream(), {g: [] for g in C.GROUPS}, [], [], 0, None
    with ThreadPoolExecutor(2) as pool:
        for n in range(BATCHES):
            while min(map(len, waiting.values())) < BATCH and (r := next(roots, None)):
                waiting[r["group"]].append(r)
            batch = [r for g in C.GROUPS for r in waiting[g][:BATCH]]
            waiting = {g: v[BATCH:] for g, v in waiting.items()}
            first = first or batch[:5] + batch[BATCH:BATCH + 5]
            start = time.time()
            done += pool.map(lambda r: kept("reason", Q.silence, r), batch)
            spent += time.time() - start
            named = [x["item"] for x in done if x["status"] == "NAMED"]
            print("batch", n + 1, "pairs", len(done), "named", len(named), "minutes", round(spent / 60, 1), flush=True)
            if len(named) >= WANT or spent > 60 * MINUTES or len(batch) < 2 * BATCH:
                break
        full = list(pool.map(lambda r: kept("full", lambda mk, x: R.check(mk, x["fen"], x["pair"]), r), first))
        verdict = lambda x: {"NOT_SEPARATED": "NOISE", "HOLD_INCOMPLETE": "HOLD"}.get(x["status"]) or ("NAMED" if any(map(Q.explains, x["reasons"].values())) else "SILENT")
        quick = [kept("reason", Q.silence, r)["status"] for r in first]
        gates["same"] = {"quick": quick, "full": [verdict(x) for x in full]}
        gates["same"]["pass"] = all(q == f or {q, f} == {"NOISE", "HOLD"} for q, f in zip(quick, gates["same"]["full"]))
        rows = list(pool.map(lambda x: kept("strength", explore, x), named))
        gates["repeat"] = {"pass": rows[:5] == [json.loads(json.dumps(explore(make, x))) for x in named[:5]]}
        print("explored", len(rows), flush=True)
        K.PER_SIDE = 320
        every = K.pairs()
        fresh = every[200:320] + every[520:640]
        ended = list(pool.map(lambda r: kept("reason", Q.silence, r), fresh))
        right = [x["item"] for x, r in zip(ended, fresh) if x["status"] == "NAMED" and x["pair"] == r["pair"]]
        solved = list(pool.map(lambda x: kept("strength", explore, x), right))
    print("solved endings", len(fresh), "named", len(solved), flush=True)
    with ProcessPoolExecutor(2) as pool:
        solved = list(pool.map(truth, solved))
    count = lambda xs: {s: sum(x["status"] == s for x in xs) for s in ("NOISE", "HOLD", "NAMED", "SILENT")}
    result = {"schema": "c3x-why-strong-v1", "engine_sha256": digest, "pairs": count(done), "endings": count(ended), "minutes": spent / 60, **analyze(rows, solved, gates)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": rows, "solved": solved}, f, indent=1)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
