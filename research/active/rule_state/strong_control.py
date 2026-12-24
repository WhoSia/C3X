"""Does forbidding any strong move close the gap, or only the named one?

Preregistered 2026-12-24 (Claude) before any search of this control. Target:
Search and planning. Learner sentence at stake: "a4 fails because of ...Ng4".
If another good move of the opponent closed the gap as easily, the sentence
would only say that Black has good moves.

The gap in the evidence: random bans hit bad moves, so they never answered this
(PAPER_DRAFT2_KO_20261224, section 8).

Pairs: the separated ones of two_lines.py (250) and aim_coverage.py (73), with
their stored gaps, bands and lines; the share explained by REPLY and FOLLOW_UP is
already known there, the control is not. No new selection.

Control. C is the engine's best root move other than A and B (MultiPV 4, depth
13). From C's own line at depth 15:
  STRONG_REPLY   the opponent's best reply to C;
  STRONG_FOLLOW  the mover's second move after C.
Each is really the engine's move in this position and matters for a comparison,
only not for this one. Skipped when its code equals the tested REPLY or
FOLLOW_UP of the pair (counted), or when it cannot be played after B (reply) or
after A and its reply (follow-up): then it could not act at the same place.
Strength: what the side loses without it where C's line plays it, MultiPV 2,
depth 13. MATCHED: strength >= half the mean gap of the pair, i.e. a move big
enough to close the gap if size were all. Judged by the product's judge().

Decision, on pairs with a MATCHED control, both kinds pooled, one row per
option: S = share explained by the named place's move (REPLY or FOLLOW_UP) minus
share explained by its control, pair bootstrap, 95%.
  SPECIFIC: low end of S > .10 and upper Wilson end of the control < .15.
  NOT_SPECIFIC: lower Wilson end of the control > .15.
  else UNCLEAR. Fewer than 60 matched options: HOLD.
Use fixed in advance: NOT_SPECIFIC means the paper and the product must say
"one of several strong moves" and the coverage share is corrected by the
control. SPECIFIC allows "this move, not just any good one".
Reported: all controls, by kind, unmatched, share equal to the tested move, how
often a control move that explains is a second real reason cannot be told.

Gates (else HOLD): bench 2,593,605; capability probe; the stored gaps of the first
five pairs of each source come out identical; a control that is illegal at the place is never
counted. Scope: SF16, exposed positions, no truth.
"""
import argparse
import hashlib
import json
import os
import random
import re
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import chess
import chess.engine

import reason_coverage  # sets the import paths
import c3x_reason_check as R

FILES = {"two_lines.json": "42b57a3af8c0776a372b8778aef35d9b918eeacaf542dc3295bb17a2f79f3c42", "aim.json": "2a4b0916895c377fa004517598cc8b309753a62f11d025d332c7ff4f1f42062b"}
SEED, ROOT_DEPTH, SHARE = 20261224, 13, .15


def items(folder):
    out = []
    for name, sha in FILES.items():
        raw = next(p for p in (folder / name, folder / "core" / name) if p.exists()).read_bytes()
        got = hashlib.sha256(raw).hexdigest()
        if got != sha:
            raise ValueError(f"SHA {name}")
        for r in json.loads(raw)["rows"]:
            if r["status"] == "SEPARATED":
                pair = r["pair"] if name.startswith("two") else [r["better"], r["worse"]]
                out.append({"source": name, "case": r["case"], "fen": r["fen"], "pair": pair, "gap_cp": r["gap_cp"], "bands_cp": r["bands_cp"], "lines": r["lines"]})
    return out


def playable(board, codes):
    return any(set(R.option_moves(board, m)) & set(codes) for m in board.legal_moves)


def after(fen, moves):
    b = chess.Board(fen)
    for m in moves:
        b.push_uci(m)
    return b


def cost(engine, board, codes, depth=ROOT_DEPTH):
    """What the side to move loses without these codes; None if unusable."""
    if board.legal_moves.count() < 2:
        return None
    rows = engine.analyse(board, chess.engine.Limit(depth=depth), multipv=2, game=object())
    v = [i["score"].pov(board.turn).score() for i in rows]
    if None in v or not set(R.option_moves(board, rows[0]["pv"][0])) & set(codes):
        return None if None in v else 0
    return v[0] - v[1]


def controls(engine, item):
    """{kind: option or reason for skipping it}"""
    board, (a, b), out = chess.Board(item["fen"]), item["pair"], {}
    found = R.proposals(board, *item["lines"])
    third = [i["pv"][0].uci() for i in engine.analyse(board, chess.engine.Limit(depth=ROOT_DEPTH), multipv=4, game=object()) if i["pv"][0].uci() not in (a, b)]
    if not third:
        return {"REPLY": "NO_THIRD", "FOLLOW_UP": "NO_THIRD"}, None
    line = R.observe(engine, item["fen"], [chess.Move.from_uci(third[0])], R.DEPTHS[-1])["pv"]
    for kind, ply, place in (("REPLY", 1, [b]), ("FOLLOW_UP", 2, item["lines"][0][:2])):
        if kind not in found or len(line) <= ply or len(place) < ply:
            out[kind] = "NO_LINE"
            continue
        at = after(item["fen"], line[:ply])
        codes = R.option_moves(at, chess.Move.from_uci(line[ply]))
        if set(codes) & set(found[kind]["moves"]):
            out[kind] = "SAME_MOVE"
        elif not playable(after(item["fen"], place), codes):
            out[kind] = "NOT_PLAYABLE"
        else:
            out[kind] = {"moves": codes, "san": at.san(chess.Move.from_uci(line[ply])), "strength_cp": cost(engine, at, codes)}
    return out, third[0]


def run(make, item):
    with make() as (engine, _):
        found, third = controls(engine, item)
    tested = R.proposals(chess.Board(item["fen"]), *item["lines"])
    out = {**{k: item[k] for k in ("source", "case", "fen", "pair", "gap_cp", "bands_cp")}, "third": third, "options": {}}
    for kind, c in found.items():
        if isinstance(c, str):
            out["options"][kind] = {"skipped": c}
            continue
        row = {"control": c, "san": tested[kind]["san"]}
        for name, moves in (("named", tested[kind]["moves"]), ("strong", c["moves"])):
            gaps = R.blocked_gaps(make, item["fen"], item["pair"], moves, R.DEPTHS)
            row[name] = {"blocked_cp": gaps, "status": R.judge(item["gap_cp"], gaps, item["bands_cp"])["status"]}
        mean = sum(item["gap_cp"]) / len(item["gap_cp"])
        row["matched"] = c["strength_cp"] is not None and c["strength_cp"] >= mean / 2
        out["options"][kind] = row
    return out


def wilson(k, n, z=1.959964):
    if not n:
        return [0.0, 1.0]
    p, d = k / n, 1 + z * z / n
    m, w = p + z * z / (2 * n), z * ((p * (1 - p) + z * z / (4 * n)) / n) ** .5
    return [(m - w) / d, (m + w) / d]


def summary(rows, pick, seed=SEED, draws=10000):
    """Shares and the paired difference over options that pick() accepts."""
    cells = [[(o["named"]["status"] == "EXPLAINS", o["strong"]["status"] == "EXPLAINS") for k, o in r["options"].items() if "skipped" not in o and pick(k, o)] for r in rows]
    cells = [c for c in cells if c]
    n = sum(map(len, cells))
    named, strong = (sum(x[i] for c in cells for x in c) for i in (0, 1))
    out = {"options": n, "pairs": len(cells), "named": named, "strong": strong, "strong_wilson": wilson(strong, n)}
    if n:
        rng, got = random.Random(seed), []
        for _ in range(draws):
            s = [x for c in rng.choices(cells, k=len(cells)) for x in c]
            got.append(sum(a - b for a, b in s) / len(s))
        got.sort()
        out.update(difference=(named - strong) / n, low=got[int(.025 * draws)], high=got[int(.975 * draws) - 1])
    return out


def verdict(s):
    if s["options"] < 60:
        return "HOLD"
    if s["low"] > .10 and s["strong_wilson"][1] < SHARE:
        return "SPECIFIC"
    return "NOT_SPECIFIC" if s["strong_wilson"][0] > SHARE else "UNCLEAR"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--engine", type=Path, default=os.environ.get("C3X_CASTLING_ENGINE"))
    p.add_argument("--threads", type=int, default=2)
    p.add_argument("--limit", type=int)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    from c3x_explain_two_moves import evaluation_profile
    start = time.time()
    make = R.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))
    work = items(a.folder)[:a.limit]
    bench = int(re.search(r"Nodes searched\s*:\s*(\d+)", subprocess.run([str(a.engine), "bench"], capture_output=True, text=True).stderr).group(1))
    gates = {"bench": bench == 2593605, "capability": R.capability(a.engine)["pass"]}
    gates["stored"] = all(R.blocked_gaps(make, i["fen"], i["pair"], [], R.DEPTHS) == i["gap_cp"] for f in FILES for i in [w for w in work if w["source"] == f][:5])
    with ThreadPoolExecutor(a.threads) as pool:
        rows = list(pool.map(lambda i: run(make, i), work))
    skipped = {}
    for r in rows:
        for k, o in r["options"].items():
            if "skipped" in o:
                skipped[f"{k}:{o['skipped']}"] = skipped.get(f"{k}:{o['skipped']}", 0) + 1
    tables = {"matched": summary(rows, lambda k, o: o["matched"]), "all": summary(rows, lambda k, o: True), "unmatched": summary(rows, lambda k, o: not o["matched"]),
              **{f"matched {x}": summary(rows, lambda k, o, x=x: o["matched"] and k == x) for x in ("REPLY", "FOLLOW_UP")}}
    out = {"schema": "c3x-strong-control-v1", "engine_sha256": hashlib.sha256(Path(a.engine).read_bytes()).hexdigest(), "gates": gates, "minutes": (time.time() - start) / 60,
           "skipped": skipped, "tables": tables, "verdict": verdict(tables["matched"]) if all(gates.values()) else "HOLD", "rows": rows}
    a.out.write_text(json.dumps(out))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
