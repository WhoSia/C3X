"""Does showing the engine's two lines help a language model name the real reason? (v2)

Preregistered 2026-12-30 (Claude) before any model answer was asked for and
before the engine reports of these 56 pairs were read by the author of this
file (only their status counts were printed). Target: Search and planning,
for the paper (XAI 2027 Sect. 6.8, the tackle "n = 30 has power 0.37 for the
observed +20 points"). Learner sentence at stake: "the commentary says
'because ...Bxh3'; forbid it and the advantage goes, so the reason holds", and
whether a reader who is shown the engine's lines names such reasons more often.

What v1 (llm_reasons.py, prereg c270e3f, result 1c9e2a54) left open: LINES -
BLIND was +20.0 points [0.0, 40.0] on 30 pairs, "no measurable difference";
exact McNemar p = 0.109 (b = 2, c = 8). With that discordance structure
(p10 = 0.0667, p01 = 0.2667) the exact two-sided McNemar test has power
0.365 at n = 30, 0.704 at n = 56 and 0.890 at n = 86 (computed with the
function `power` below before any v2 answer existed).

Sample (frozen, no new engine search): the same ACT-Eval critical200 file and
the same stored engine step of v1 (llm_reasons_20261228/engine_result.json,
data SHA-256 81b5f990...). Of 86 ELIGIBLE pairs (SEPARATED, engine still
prefers the file's best move), v1 used the first 30. v2 takes ALL remaining
eligible pairs in file order: n = 56. No pair is added or dropped after this
commit. No second source is used (the other ACT-Eval files have no
[best, bad] pairs; building new pairs needs Maia-2, not available here).

Answers: the same PROMPT and LINES_TEXT as v1, imported unchanged. Two fresh
general-purpose assistant sessions of the same model family as the author,
one per condition, each sees only its 56 prompts, no tools, no engine, no
answer key and no earlier result. Which model answered is recorded outside the
repository by the author, as in v1.

Grading: exactly as v1 (claim -> ban code -> c3x_reason_check.judge against the
stored gap and band; random-reply control with v1's seed rule). Gates
(failure -> HOLD): bench 2,593,605; capability probe; the first three sample
pairs graded twice give identical verdicts and blocked gaps.

Primary endpoint (fixed): on the 56 v2 pairs, exact two-sided McNemar test of
EXPLAINS under LINES against EXPLAINS under BLIND, alpha 0.05.
  "lines help"  p < 0.05 and LINES-only discordant > BLIND-only
  "lines hurt"  p < 0.05 and BLIND-only > LINES-only
  else          "no measurable difference"
Reported with it: LINES - BLIND in points with a paired bootstrap over pairs
(10,000, seed below), and Wilson intervals per condition.
Usability gate (same ratio as v1's 25 of 30): at least 47 of 56 claims per
condition get a verdict other than MALFORMED/HOLD_INCOMPLETE, and EXPLAINS and
NO_RESOLVED_EFFECT each occur at least 3 times over the 112 claims.
Control gate: random replies EXPLAINS at most 7 of 56 (v1: 4 of 30), else HOLD.
Secondary, labelled exploratory because v1 is exposed: the same McNemar test on
v1 + v2 pooled (86 pairs); descriptive: same_move, recapture, claims whose
named piece is not on its from-square at the root or after the worse move.
Stop rule: none; all 56 are graded once. A tool error is disclosed, the first
result kept, the tool fixed and rerun, and both kept.
Scope: one engine, one model, one prompt, casual online games; the test grades
a reason against this engine's gap, not against chess truth or an annotator.
No learner is tested.
"""
import argparse
import hashlib
import json
import random
import sys
from math import comb
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]

import chess  # noqa: E402

import llm_reasons as V1  # noqa: E402

R = V1.R
V1_DIR = HERE / "llm_reasons_20261228"
SEED, BOOT, CONTROL_MAX, GRADED_MIN, N = "C3X-llm-reasons-v2-20261230", 10000, 7, 47, 56
CONDITIONS = V1.CONDITIONS


def power(n, p10=2 / 30, p01=8 / 30, alpha=0.05):
    """Exact two-sided McNemar power for n pairs and fixed discordance rates."""
    pd, total = p10 + p01, 0.0
    for d in range(1, n + 1):
        pdd, q = comb(n, d) * pd ** d * (1 - pd) ** (n - d), p01 / pd
        for c in range(d + 1):
            if mcnemar(d - c, c) <= alpha:
                total += pdd * comb(d, c) * q ** c * (1 - q) ** (d - c)
    return total


def mcnemar(b, c):
    """Exact two-sided McNemar p from discordant counts b (BLIND only) and c (LINES only)."""
    d = b + c
    if d == 0:
        return 1.0
    return min(1.0, 2 * sum(comb(d, j) for j in range(min(b, c) + 1)) / 2 ** d)


def v2_sample(engine_result):
    """All eligible pairs after v1's 30, in file order, with their stored reports."""
    e = json.loads(Path(engine_result).read_text())
    used = set(e["sample"])
    out = [(it, rep) for it, rep in zip(e["items"], e["reports"]) if V1.eligible(rep, it) and it["id"] not in used]
    return e, out


def wrong_piece(fen, worse, claim_code):
    """Descriptive: the named piece of that side is not on its from-square at the root or after the worse move."""
    if not claim_code:
        return None
    side, piece, a = claim_code[0], claim_code[1], chess.parse_square(claim_code[2:4])
    want = chess.Piece(chess.PIECE_SYMBOLS.index(piece.lower()), side == "w")
    board = chess.Board(fen)
    if board.piece_at(a) == want:
        return False
    board.push_uci(worse)
    return board.piece_at(a) != want


def summarize(graded, seed=SEED):
    out = {}
    for cond in CONDITIONS:
        rows = [g[cond] for g in graded]
        n, k = len(rows), sum(r["status"] == "EXPLAINS" for r in rows)
        ref = sum(r["status"] == "NO_RESOLVED_EFFECT" for r in rows)
        bad = sum(r["status"] in ("MALFORMED", "HOLD_INCOMPLETE") for r in rows)
        out[cond] = {"n": n, "confirmed": k, "confirmed_ci": V1.wilson(k, n), "refuted": ref, "refuted_ci": V1.wilson(ref, n),
                     "ungraded": bad, "same_move": sum(r["same_move"] for r in rows), "recapture": sum(r["recapture"] for r in rows),
                     "wrong_piece": sum(bool(r.get("wrong_piece")) for r in rows),
                     "statuses": {s: sum(r["status"] == s for r in rows) for s in sorted({r["status"] for r in rows})}}
    ctl = sum(g["CONTROL"]["status"] == "EXPLAINS" for g in graded)
    out["CONTROL"] = {"n": len(graded), "explains": ctl, "ci": V1.wilson(ctl, len(graded))}
    pairs = [(g["BLIND"]["status"] == "EXPLAINS", g["LINES"]["status"] == "EXPLAINS") for g in graded]
    b = sum(x and not y for x, y in pairs)
    c = sum(y and not x for x, y in pairs)
    p = mcnemar(b, c)
    diff = [int(y) - int(x) for x, y in pairs]
    rng, boot = random.Random(seed), []
    for _ in range(BOOT):
        s = [diff[rng.randrange(len(diff))] for _ in diff]
        boot.append(sum(s) / len(s))
    boot.sort()
    out["LINES_minus_BLIND"] = {"points": round(100 * sum(diff) / len(diff), 1),
                                "ci": [round(100 * boot[int(.025 * BOOT)], 1), round(100 * boot[int(.975 * BOOT) - 1], 1)],
                                "both": sum(x and y for x, y in pairs), "blind_only": b, "lines_only": c,
                                "neither": sum(not x and not y for x, y in pairs), "mcnemar_p": round(p, 6)}
    out["reading"] = {
        "usable": all(out[k]["n"] - out[k]["ungraded"] >= GRADED_MIN for k in CONDITIONS)
        and sum(out[k]["confirmed"] for k in CONDITIONS) >= 3 and sum(out[k]["refuted"] for k in CONDITIONS) >= 3,
        "lines": ("helps" if c > b else "hurts") if p < 0.05 else "no measurable difference",
        "control_ok": ctl <= CONTROL_MAX}
    return out


def pooled(v1_rows, v2_rows):
    """Exploratory: McNemar on v1 + v2 (v1 is exposed)."""
    rows = [(g["BLIND"]["status"] == "EXPLAINS", g["LINES"]["status"] == "EXPLAINS") for g in v1_rows + v2_rows]
    b, c = sum(x and not y for x, y in rows), sum(y and not x for x, y in rows)
    return {"n": len(rows), "blind_only": b, "lines_only": c, "mcnemar_p": round(mcnemar(b, c), 6),
            "points": round(100 * (c - b) / len(rows), 1), "label": "exploratory: v1 is exposed"}


def prompts_step(a):
    _, sample = v2_sample(a.engine_result)
    if len(sample) != N:
        raise ValueError(f"SAMPLE_SIZE {len(sample)}")
    out = [{"id": it["id"], "condition": c, "prompt": V1.prompt(it, rep, c)} for it, rep in sample for c in CONDITIONS]
    with a.output.open("x", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print(len(out), "prompts")


def grade_step(a):
    from c3x_explain_two_moves import evaluation_profile
    e, sample = v2_sample(a.engine_result)
    answers = {(x["id"], x["condition"]): x["answer"] for x in json.loads(a.answers.read_text())}
    raw = subprocess_bench(a.engine)
    gates = {"G1": {"bench": raw, "pass": raw == 2593605}, "G2": R.capability(a.engine)}
    if not all(g["pass"] for g in gates.values()):
        raise ValueError("ENGINE_GATE")
    make = R.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))

    def judge(it, rep, code):
        blocked = R.blocked_gaps(make, it["fen"], it["pair"], [code], R.DEPTHS)
        return {"blocked_cp": blocked, **R.judge(rep["gap_cp"], blocked, rep["bands_cp"])}

    def grade(it, rep):
        board, own = chess.Board(it["fen"]), V1.first_explaining(rep)
        row = {"id": it["id"], "fen": it["fen"], "san": rep["san"], "engine_reason": own}
        for cond in CONDITIONS:
            ans = answers[it["id"], cond]
            code = V1.claim_code(board, ans)
            g = {"answer": ans, "code": code, "recapture": False, "same_move": False, "wrong_piece": None}
            if code is None:
                g["status"] = "MALFORMED"
            else:
                g.update(judge(it, rep, code))
                g["recapture"] = V1.is_recapture(it["fen"], it["pair"][1], code)
                g["same_move"] = bool(own and own["moves"] == [code])
                g["wrong_piece"] = wrong_piece(it["fen"], it["pair"][1], code)
            row[cond] = g
        reply = rep["reasons"].get("REPLY")
        ctl = V1.random_reply(it["fen"], it["pair"][1], set(reply["moves"]) if reply else set())
        row["CONTROL"] = {"code": ctl, **judge(it, rep, ctl)}
        return row

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(a.jobs) as pool:
        graded = list(pool.map(lambda x: grade(*x), sample))
        again = list(pool.map(lambda x: grade(*x), sample[:3]))
    gates["G3"] = {"pass": graded[:3] == again}
    v1_rows = json.loads((V1_DIR / "grade_result.json").read_text())["rows"]
    result = {"schema": "c3x-llm-reasons-v2-grade-v1", "data_sha256": V1.DATA_SHA, "engine_sha256": hashlib.sha256(a.engine.read_bytes()).hexdigest(),
              "gates": gates, **summarize(graded), "pooled_v1_v2": pooled(v1_rows, graded)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": graded}, f, indent=1, sort_keys=True)
        f.write("\n")
    print(json.dumps(result, indent=1))


def subprocess_bench(engine):
    import re
    import subprocess
    err = subprocess.run([str(engine), "bench"], capture_output=True, text=True).stderr
    return int(re.search(r"Nodes searched\s*:\s*(\d+)", err).group(1))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="step", required=True)
    s = sub.add_parser("prompts")
    s.add_argument("engine_result", type=Path)
    s.add_argument("--output", type=Path, required=True)
    s = sub.add_parser("grade")
    s.add_argument("engine_result", type=Path)
    s.add_argument("answers", type=Path)
    s.add_argument("engine", type=Path)
    s.add_argument("--output", type=Path, required=True)
    s.add_argument("--jobs", type=int, default=4)
    s = sub.add_parser("power")
    s.add_argument("n", type=int, nargs="+")
    a = p.parse_args()
    if a.step == "power":
        print({n: round(power(n), 3) for n in a.n})
        return
    {"prompts": prompts_step, "grade": grade_step}[a.step](a)


if __name__ == "__main__":
    main()
