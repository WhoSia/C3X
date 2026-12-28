"""Can the ban test grade the reasons a language model gives? ("because X")

Preregistered 2026-12-28 (Claude) before any search on these positions and
before any model answer was asked for. Target: Search and planning, for the
paper (XAI 2027): is the test usable as a checker of LLM chess commentary?
Learner sentence at stake: "the commentary says 'because ...Ng4'; forbidding
...Ng4 removes the advantage, so the reason holds" (or "does not hold").

Positions (frozen): ACT-Eval critical200.jsonl (github.com/hebbarashwin/act_eval
at 4ffa8b37c58cfddc034f5a61bbc8ac18cd09f8bf, SHA-256 below; Lichess rated
games of January 2013, CC0; labels CC BY 4.0). Each position appears twice:
the engine-best move and a likely human mistake predicted by Maia-2. A pair is
[best, bad] in file order. No earlier C3X study used this file.

Step 1 `engine`: c3x_reason_check.check on every pair (SF16 with the ban,
depths 12-15, eight-clock noise band, families as in the paper). A pair is
ELIGIBLE if SEPARATED and the engine still prefers the file's best move. The
first 30 eligible pairs in file order form the sample; the others are counted
and not asked about.

Step 2 `prompts`: two conditions per sample pair, each answered once by a
general-purpose LLM assistant, with no tools, no engine and no answer key:
  BLIND  FEN, side to move, the two moves in SAN
  LINES  the same plus the engine's two lines at depth 15 (SAN), no scores
The model names ONE move as the reason the better move is better: side,
piece, from-square, to-square, SAN, and one sentence. The prompt text is
PROMPT below and is fixed with this commit. Which model answered is recorded
outside the repository by the author.

Step 3 `grade`: the named move becomes a ban code (side, piece, from, to;
castling as king takes rook) and is forbidden below the root exactly like a
paper reason; verdict by c3x_reason_check.judge against the pair's stored gap
and band. Outcomes per claim: EXPLAINS, CONTRIBUTES, NO_RESOLVED_EFFECT,
MALFORMED (not a move code), HOLD_INCOMPLETE. RECAPTURE: the claim is a legal
reply to the worse move that captures on its square after it captured.
Control per pair: one random legal reply to the worse move (seed below; not
the engine's own REPLY option), judged the same way.

Reported, with Wilson 95% intervals over claims (n = 30 per condition):
  confirmed     EXPLAINS share per condition, and recapture-free
  refuted       NO_RESOLVED_EFFECT share per condition
  same_move     claim equals the engine's own first explaining option
  control       EXPLAINS share of the random replies
  LINES - BLIND confirmed share, paired bootstrap over the 30 pairs, 10,000.
Reading fixed in advance:
  - USABLE if at least 25 of 30 claims per condition get a verdict other than
    MALFORMED/HOLD and both EXPLAINS and NO_RESOLVED_EFFECT occur at least 3
    times in the pooled 60: the test then sorts model reasons into confirmed
    and refuted ones.
  - "Seeing the lines helps" only if the bootstrap interval of LINES - BLIND
    lies above 0; "hurts" only if below; else "no measurable difference".
  - The control must stay at or below 4 of 30, else the run is HOLD.
Gates (failure -> HOLD): bench 2,593,605; capability probe; the first three
pairs repeated give identical reports.
Exposure: before this commit a smoke run of the check on the first pair
(critical200-000, Nxd4+ against Qf8) was made to time it, and its result was
seen: SEPARATED, the follow-up Nf5+ EXPLAINS. That pair stays in the sample by
the file-order rule; no model answer had been asked for.
Scope: one engine, one model, one prompt, 30 positions from casual online
games; the test grades the reason against this engine's gap, not against
chess truth or a human annotator. No learner is tested.
"""
import argparse
import hashlib
import json
import random
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT), str(ROOT / "product"), str(ROOT / "research/active/inspector")]

import chess  # noqa: E402

import c3x_reason_check as R  # noqa: E402

DATA_SHA = "81b5f990f82a3811fa3a4dcc065747f7ac961e462f57e8fc2d7a70cd8c8b4577"
SEED, SAMPLE, CONTROL_MAX, BOOT = "C3X-llm-reasons-20261228", 30, 4, 10000
CONDITIONS = ("BLIND", "LINES")
PROMPT = """You are a strong chess coach. Position (FEN): {fen}
{side} to move. Two candidate moves: {better} and {worse}.
{better} is better than {worse}.{lines}
Explain why in one sentence, and name the ONE concrete move that is the reason:
either the opponent's reply that {worse} allows, or a later move by {side_lower}
that {better} makes possible. Do not use any tool or engine.
Answer with JSON only: {{"side": "white" or "black" (who plays the reason move),
"piece": one of P N B R Q K, "from": square, "to": square, "san": the move in
SAN, "sentence": your one-sentence explanation}}"""
LINES_TEXT = "\nEngine line after {better}: {lb}\nEngine line after {worse}: {lw}"


def pairs(rows):
    """[best, bad] per position in file order."""
    by_fen = {}
    for r in rows:
        by_fen.setdefault(r["fen"], {})[r["source"]["pair_role"]] = r
    out = []
    for fen, d in by_fen.items():
        if "best" in d and "bad" in d:
            out.append({"id": d["best"]["id"], "fen": fen, "pair": [d["best"]["move_uci"], d["bad"]["move_uci"]], "quality": d["bad"]["quality"]})
    return out


def san_line(fen, line):
    board, out = chess.Board(fen), []
    for uci in line:
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            break
        num = f"{board.fullmove_number}." if board.turn else (f"{board.fullmove_number}..." if not out else "")
        out.append(num + board.san(move))
        board.push(move)
    return " ".join(out)


def eligible(report, item):
    return report["status"] == "SEPARATED" and report["better"] == item["pair"][0]


def first_explaining(report):
    for family in R.FAMILIES:
        r = report["reasons"].get(family)
        if r and r["status"] == "EXPLAINS" and not r["recapture"]:
            return {"family": family, "san": r["san"], "moves": r["moves"]}
    return None


def prompt(item, report, condition):
    board = chess.Board(item["fen"])
    side = "White" if board.turn else "Black"
    better, worse = report["san"]
    lines = LINES_TEXT.format(better=better, worse=worse, lb=san_line(item["fen"], report["lines"][0]),
                              lw=san_line(item["fen"], report["lines"][1])) if condition == "LINES" else ""
    return PROMPT.format(fen=item["fen"], side=side, side_lower=side.lower(), better=better, worse=worse, lines=lines)


SQUARE = re.compile(r"^[a-h][1-8]$")


def claim_code(board, claim):
    """Ban code of a named move, or None if the answer is not a move code."""
    side, piece = str(claim.get("side", "")).lower(), str(claim.get("piece", "")).upper()
    a, b = str(claim.get("from", "")).lower(), str(claim.get("to", "")).lower()
    if side not in ("white", "black") or piece not in "PNBRQK" or len(piece) != 1 or not SQUARE.match(a) or not SQUARE.match(b) or a == b:
        return None
    if piece == "K" and a[0] == "e" and b[0] in "cg" and a[1] == b[1] and a[1] in "18":
        b = ("h" if b[0] == "g" else "a") + b[1]
    return ("w" if side == "white" else "b") + piece + a + b


def is_recapture(fen, worse, code):
    board = chess.Board(fen)
    w = chess.Move.from_uci(worse)
    took = board.is_capture(w)
    board.push(w)
    for m in board.legal_moves:
        if R.code(board, m) == code:
            return took and board.is_capture(m) and m.to_square == w.to_square
    return False


def random_reply(fen, worse, avoid):
    board = chess.Board(fen)
    board.push_uci(worse)
    pool = sorted(R.code(board, m) for m in board.legal_moves)
    pool = [c for c in pool if c not in avoid] or pool
    rng = random.Random(hashlib.sha256(f"{SEED}|{fen}|{worse}".encode()).hexdigest())
    return rng.choice(pool)


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) + z * z / (4 * n)) / n) ** .5 / d
    return [round(100 * (c - h), 1), round(100 * (c + h), 1)]


def summarize(graded):
    out = {}
    for cond in CONDITIONS:
        rows = [g[cond] for g in graded]
        n = len(rows)
        k = sum(r["status"] == "EXPLAINS" for r in rows)
        kf = sum(r["status"] == "EXPLAINS" and not r["recapture"] for r in rows)
        ref = sum(r["status"] == "NO_RESOLVED_EFFECT" for r in rows)
        bad = sum(r["status"] in ("MALFORMED", "HOLD_INCOMPLETE") for r in rows)
        same = sum(r["same_move"] for r in rows)
        out[cond] = {"n": n, "confirmed": k, "confirmed_ci": wilson(k, n), "confirmed_recapture_free": kf, "refuted": ref,
                     "refuted_ci": wilson(ref, n), "ungraded": bad, "same_move": same,
                     "statuses": {s: sum(r["status"] == s for r in rows) for s in sorted({r["status"] for r in rows})}}
    c = sum(g["CONTROL"]["status"] == "EXPLAINS" for g in graded)
    out["CONTROL"] = {"n": len(graded), "explains": c, "ci": wilson(c, len(graded))}
    diff = [int(g["LINES"]["status"] == "EXPLAINS") - int(g["BLIND"]["status"] == "EXPLAINS") for g in graded]
    rng, boot = random.Random(SEED), []
    for _ in range(BOOT):
        s = [diff[rng.randrange(len(diff))] for _ in diff]
        boot.append(sum(s) / len(s))
    boot.sort()
    out["LINES_minus_BLIND"] = {"points": round(100 * sum(diff) / len(diff), 1),
                                "ci": [round(100 * boot[int(.025 * BOOT)], 1), round(100 * boot[int(.975 * BOOT) - 1], 1)]}
    lo, hi = out["LINES_minus_BLIND"]["ci"]
    out["reading"] = {
        "usable": all(out[c]["n"] - out[c]["ungraded"] >= 25 for c in CONDITIONS)
        and sum(out[c]["confirmed"] for c in CONDITIONS) >= 3 and sum(out[c]["refuted"] for c in CONDITIONS) >= 3,
        "lines": "helps" if lo > 0 else "hurts" if hi < 0 else "no measurable difference",
        "control_ok": c <= CONTROL_MAX}
    return out


def engine_step(a):
    from c3x_explain_two_moves import evaluation_profile
    raw = a.data.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DATA_SHA:
        raise ValueError("DATA_SHA")
    items = pairs([json.loads(l) for l in raw.decode().splitlines() if l.strip()])
    nodes = int(re.search(r"Nodes searched\s*:\s*(\d+)", subprocess.run([str(a.engine), "bench"], capture_output=True, text=True).stderr).group(1))
    gates = {"G1": {"bench": nodes, "pass": nodes == 2593605}, "G2": R.capability(a.engine)}
    if not all(g["pass"] for g in gates.values()):
        raise ValueError("ENGINE_GATE")
    make = R.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(a.jobs) as pool:
        reports = list(pool.map(lambda it: R.check(make, it["fen"], it["pair"]), items))
        again = list(pool.map(lambda it: R.check(make, it["fen"], it["pair"]), items[:3]))
    strip = lambda r: {k: v for k, v in r.items() if k != "engine"}
    gates["G3"] = {"pass": [strip(r) for r in reports[:3]] == [strip(r) for r in again]}
    sample = []
    for it, rep in zip(items, reports):
        it["status"] = rep["status"] if rep["better"] == it["pair"][0] else "REVERSED"
        if eligible(rep, it) and len(sample) < SAMPLE:
            sample.append(it["id"])
    counts = {s: sum(i["status"] == s for i in items) for s in sorted({i["status"] for i in items})}
    out = {"schema": "c3x-llm-reasons-engine-v1", "data_sha256": DATA_SHA, "engine_sha256": hashlib.sha256(a.engine.read_bytes()).hexdigest(),
           "gates": gates, "counts": counts, "sample": sample, "items": items, "reports": [strip(r) for r in reports]}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    print(json.dumps({"gates": gates, "counts": counts, "sample": len(sample)}, indent=1))


def load_sample(path):
    e = json.loads(Path(path).read_text())
    by = {it["id"]: (it, rep) for it, rep in zip(e["items"], e["reports"])}
    return e, [by[i] for i in e["sample"]]


def prompts_step(a):
    _, sample = load_sample(a.engine_result)
    out = [{"id": it["id"], "condition": c, "prompt": prompt(it, rep, c)} for it, rep in sample for c in CONDITIONS]
    with a.output.open("x", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print(len(out), "prompts")


def grade_step(a):
    from c3x_explain_two_moves import evaluation_profile
    e, sample = load_sample(a.engine_result)
    answers = {(x["id"], x["condition"]): x["answer"] for x in json.loads(a.answers.read_text())}
    make = R.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))
    if not R.capability(a.engine)["pass"]:
        raise ValueError("ENGINE_GATE")
    graded = []
    for it, rep in sample:
        board, own = chess.Board(it["fen"]), first_explaining(rep)
        row = {"id": it["id"], "fen": it["fen"], "san": rep["san"], "engine_reason": own}

        def judge(code):
            blocked = R.blocked_gaps(make, it["fen"], it["pair"], [code], R.DEPTHS)
            return {"blocked_cp": blocked, **R.judge(rep["gap_cp"], blocked, rep["bands_cp"])}
        for cond in CONDITIONS:
            ans = answers[it["id"], cond]
            code = claim_code(board, ans)
            g = {"answer": ans, "code": code, "recapture": False, "same_move": False}
            if code is None:
                g["status"] = "MALFORMED"
            else:
                g.update(judge(code))
                g["recapture"] = is_recapture(it["fen"], it["pair"][1], code)
                g["same_move"] = bool(own and own["moves"] == [code])
            row[cond] = g
        reply = rep["reasons"].get("REPLY")
        ctl = random_reply(it["fen"], it["pair"][1], set(reply["moves"]) if reply else set())
        row["CONTROL"] = {"code": ctl, **judge(ctl)}
        graded.append(row)
    result = {"schema": "c3x-llm-reasons-grade-v1", "data_sha256": DATA_SHA, "engine_sha256": e["engine_sha256"], **summarize(graded)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": graded}, f, indent=1, sort_keys=True)
        f.write("\n")
    print(json.dumps(result, indent=1))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="step", required=True)
    s = sub.add_parser("engine")
    s.add_argument("data", type=Path)
    s.add_argument("engine", type=Path)
    s.add_argument("--output", type=Path, required=True)
    s.add_argument("--jobs", type=int, default=4)
    s = sub.add_parser("prompts")
    s.add_argument("engine_result", type=Path)
    s.add_argument("--output", type=Path, required=True)
    s = sub.add_parser("grade")
    s.add_argument("engine_result", type=Path)
    s.add_argument("answers", type=Path)
    s.add_argument("engine", type=Path)
    s.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    {"engine": engine_step, "prompts": prompts_step, "grade": grade_step}[a.step](a)


if __name__ == "__main__":
    main()
