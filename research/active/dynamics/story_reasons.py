"""Can a game story say why an error without a refuting move was an error?

Preregistered 2026-12-24 (Claude) before any search on these games.
Target: Product. `story` names the overlooked reply when there is one. For the
other errors it only says "not lost at once, but if it goes ... the position is
...". Learner sentence at stake there: "the difference is made by the reply Nb6
to Rh4; if nothing is done about it, Nxd5 follows, for example".

`why` finds such moves at depths 12 to 15, a story reads its errors to depth 20.
So this also asks, for the first time, whether reasons found at 12-15 hold at
18-20. A reason enters the story only if they do (reason_for, then in c3x_game_story).

Games (frozen): rozim/ChessData aaadf90e, PgnDownloads, files below, read by no
earlier study; a game may also occur in a player file used for static studies.
Standard start, no errors, 50 to 120 plies, first 24 by SHA-256(SEED | moves).
Scenes: tell_game with seven scenes; used are errors without an oversight whose
line does not end in mate. Engine: the patched SF16, bench 2,593,605.

  S  share of used scenes with a confirmed reason, 95% interval by games
  C  control: at the place of each reason that `why` names, another legal move
     by hash is forbidden instead and asked the same question at depths 18-20;
     share that passes
  X  `why` prefers the played move beyond noise / used scenes
  M  median extra seconds per game, two games at a time
Gates (failure -> HOLD): engine; first two games told twice give the same
reasons; at least 40 used scenes.
OFFER: low end of S >= .20, C <= .10, X <= .05, M <= 90. Otherwise KEEP_OUT, and
reason_for is removed from the product again.
Reported, no rule: H, share of the named reasons that hold at depths 18-20;
scenes within the noise of `why`; reasons by family; how many carry a gain or
threat.
Scope: master games of 2008 to 2010, one engine. S counts sentences whose content
was checked, not whether a reader finds them helpful.
Tool error, fixed before any reason was computed: the first launch stopped at a
scene without the key "oversight". The rules are unchanged. A smoke run on one
published classical game (four scenes, no confirmed reason) is in no count.
After the result (HOLD) the three functions were moved here from the product.
"""
import argparse
import hashlib
import json
import random
import re
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "product")]
import chess
import chess.pgn

import c3x_game_story as G
import c3x_reason_check as R

SEED, GAMES = "C3X-story-reasons-20261224", 24
FILES = ("2008_Biel", "2008_BilbaoMasters", "2008_Tal_Memorial", "2009_Bazna", "2009_Biel", "2009_London", "2009_Tal_Memorial", "2010_Bazna", "2010_Biel", "2010_London", "2010_Tal_Memorial")
sha = lambda *x: int(hashlib.sha256("|".join(map(str, x)).encode()).hexdigest(), 16)


def games(folder):
    out = {}
    for name in FILES:
        with (folder / f"{name}.pgn").open(encoding="latin-1") as f:
            while (g := chess.pgn.read_game(f)) is not None:
                moves = " ".join(m.uci() for m in g.mainline_moves())
                if not g.errors and "FEN" not in g.headers and 50 <= moves.count(" ") + 1 <= 120:
                    out[moves] = str(g)
    return [out[m] for m in sorted(out, key=lambda m: sha(SEED, m))[:GAMES]]


def used(s):
    return s["kind"] in G.ERRORS and not s.get("oversight") and not s["outcome"]["mate_by"]


def random_ban(s, option, key):
    """As many other moves at the place of the option, or None."""
    board = chess.Board(s["fen"])
    line = option["line_uci"]
    for m in line[:option["ply"]]:
        board.push_uci(m)
    pool = sorted({tuple(R.option_moves(board, m)) for m in board.legal_moves if not set(R.option_moves(board, m)) & set(option["moves"])})
    width = 2 if option["family"] == "TWO_REPLIES" else 1
    if len(pool) < width:
        return None
    return [c for group in random.Random(sha(SEED, key, s["fen"])).sample(pool, width) for c in group]


def reason_for(make, s):
    """A checked reason for an error without a refuting move: what `why` names.

    The scene was read to depth 20 and `why` works at 12 to 15, so the reason is
    kept only if the better move is the same and forbidding the named move
    leaves at most half of the gap at depths 18 to 20 as well.
    """
    board = chess.Board(s["fen"])
    pair = [board.parse_san(x).uci() for x in (s["best_other_san"], s["san"])]
    report = R.check(make, s["fen"], pair, deeper=True)
    out = {"status": report["status"], "same_order": report["better"] == pair[0], "option": None}
    if report["status"] != "SEPARATED" or not out["same_order"]:
        return out
    found = [{**o, "family": o.get("family", f)} for f, o in [*report["reasons"].items(), *((None, o) for o in report.get("further", ()))] if o["status"] == "EXPLAINS"]
    found.sort(key=lambda o: o["family"] != "REPLY")
    if found:
        out["full_late_cp"] = R.blocked_gaps(make, s["fen"], pair, (), G.LATE)
    for o in found:
        o["late_cp"] = R.blocked_gaps(make, s["fen"], pair, o["moves"], G.LATE)
        o["late"] = holds_late(out["full_late_cp"], o["late_cp"])
    out["tried"] = [{k: o[k] for k in ("san", "moves", "late", "ply", "family")} | {"line_uci": report["lines"][o["line"] == "worse"][:o["ply"]]} for o in found]
    out["option"] = next((o for o in found if o["late"]), None)
    return out


def holds_late(full, left):
    return None not in full and None not in left and all(g > 0 and x <= g / 2 for g, x in zip(full, left))


def reason_words(s):
    """Korean sentences for reason_for(); empty without a confirmed reason."""
    from c3x_move_strength import words
    o = (s.get("reason") or {}).get("option")
    if not o:
        return ""
    if o["family"] == "TWO_REPLIES":
        return f"차이를 만드는 것은 상대의 두 가지 응수 **{o['san']}**와 **{o['second']['san']}**입니다. 하나만 막아서는 다른 하나가 남습니다."
    mine, line = o["ply"] % 2 == 0, s["san"] if o["line"] == "worse" else s["best_other_san"]
    n = o["ply"] // 2 + 1 if mine else (o["ply"] + 1) // 2
    place = f"{line} 뒤 " + ("상대의 응수" if o["ply"] == 1 else f"{'이쪽' if mine else '상대'}의 {n}번째 수")
    more = words(o["strength"]) if o.get("strength") else ""
    return f"차이를 만드는 수는 {place} **{o['san']}**입니다. 이 수를 둘 수 없다면 차이의 절반 이상이 사라집니다." + (" " + more if more else "")


def study(exe, make, pgn):
    start = time.time()
    told = G.tell_game(exe, pgn)["scenes"]
    middle, rows = time.time(), []
    for s in filter(used, told):
        s["reason"] = reason_for(make, s)
        rows.append({k: s[k] for k in ("number", "san", "fen", "kind", "loss_cp", "best_other_san", "reason")} | {"text": reason_words(s)})
    extra = time.time() - middle
    for s in rows:
        board, r = chess.Board(s["fen"]), s["reason"]
        pair = [board.parse_san(x).uci() for x in (s["best_other_san"], s["san"])]
        r["controls"] = []
        for o in r.get("tried", ()):
            moves = random_ban(s, o, "control")
            if moves:
                r["controls"].append(holds_late(r["full_late_cp"], R.blocked_gaps(make, s["fen"], pair, moves, G.LATE)))
    return {"scenes": len(told), "errors": sum(s["kind"] in G.ERRORS for s in told), "seconds": middle - start, "extra": extra, "rows": rows}


def analyze(told, gates, draws=10000):
    rows = [r for g in told for r in g["rows"]]
    hit = lambda r: bool(r["reason"]["option"])
    groups, rng = [[hit(r) for r in g["rows"]] for g in told if g["rows"]], random.Random(0)
    share = lambda gs: sum(map(sum, gs)) / sum(map(len, gs))
    boot = sorted(share(rng.choices(groups, k=len(groups))) for _ in range(draws)) if groups else []
    s = {"used": len(rows), "with_reason": sum(map(hit, rows)), "share": share(groups) if groups else None, "low": boot[int(.025 * draws)] if boot else None, "high": boot[int(.975 * draws) - 1] if boot else None}
    controls = [c for r in rows for c in r["reason"].get("controls", ())]
    c = {"pass_late": sum(controls), "of": len(controls), "share": sum(controls) / len(controls) if controls else 1.0}
    x = sum(r["reason"]["status"] == "SEPARATED" and not r["reason"]["same_order"] for r in rows)
    extra = statistics.median(g["extra"] for g in told)
    ok = all(g["pass"] for g in gates.values()) and len(rows) >= 40
    status = "HOLD" if not ok else "OFFER" if s["low"] >= .2 and c["share"] <= .1 and x <= .05 * len(rows) and extra <= 90 else "KEEP_OUT"
    tried = [t["late"] for r in rows for t in r["reason"].get("tried", ())]
    options = [r["reason"]["option"] for r in rows if hit(r)]
    purpose = lambda o: any(v["yes"] for v in (o.get("strength") or {}).values())
    return {"status": status, "gates": gates, "S": s, "C": c, "X": x, "M": extra, "H": {"hold_late": sum(tried), "named": len(tried)},
            "within_noise": sum(r["reason"]["status"] == "NOT_SEPARATED" for r in rows), "families": {f: sum(o["family"] == f for o in options) for f in sorted({o["family"] for o in options})},
            "with_purpose": sum(map(purpose, options)), "games": len(told), "scenes": sum(g["scenes"] for g in told), "errors": sum(g["errors"] for g in told), "story_seconds": statistics.median(g["seconds"] for g in told)}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", type=Path)
    p.add_argument("engine", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--checkpoint", type=Path, required=True, help="folder, one file per game")
    a = p.parse_args()
    from c3x_explain_two_moves import evaluation_profile
    nodes = int(re.search(r"Nodes searched\s*:\s*(\d+)", subprocess.run([str(a.engine), "bench"], capture_output=True, text=True).stderr).group(1))
    gates = {"engine": {"bench": nodes, "pass": nodes == 2593605 and R.capability(a.engine)["pass"]}}
    if not gates["engine"]["pass"]:
        raise ValueError("ENGINE_GATE")
    make = R.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))
    pgns = games(a.source)
    a.checkpoint.mkdir(exist_ok=True)

    def one(job):
        i, again = job
        path = a.checkpoint / f"{i}-{again}.json"
        if not path.exists():
            text = json.dumps(study(str(a.engine), make, pgns[i]))
            path.write_text(text, encoding="utf-8")
            print("game", i, again, flush=True)
        return json.loads(path.read_text(encoding="utf-8"))
    with ThreadPoolExecutor(2) as pool:
        told = list(pool.map(one, [(i, 0) for i in range(len(pgns))]))
        twice = list(pool.map(one, [(i, 1) for i in range(2)]))
    gates["repeat"] = {"pass": [g["rows"] for g in told[:2]] == [g["rows"] for g in twice]}
    result = {"schema": "c3x-story-reasons-v1", "engine_sha256": hashlib.sha256(a.engine.read_bytes()).hexdigest(), **analyze(told, gates)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "told": told}, f, indent=1)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
