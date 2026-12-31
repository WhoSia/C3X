"""Before/after verdicts of the claim guard on the same 172 stored sentences.

Frozen before the guard is changed. Baseline: product/ at c333dbf0. Candidate:
product/ of the working tree. Same input, context build_context(fen), report
{"fen"} only, no engine, no network, no model call.
Changes under test: a move in a sentence is judged at the ply it extends, not at
the root; the pin square is read next to the pin word.
Table: SUPPORTED / REFUTED / OVERCLAIMED / UNVERIFIABLE per set and condition.
UNVERIFIABLE is split: UNMEASURED = a claim that needs engine or report evidence
(none exists here); OTHER = the rest. No sentence has an engine evaluation, so
evaluative correctness is unmeasured for all of them.
Stop rule: if a sentence changes and no claim kind of it reads the board, report
HOLD instead of a table.
Limit: the rules were designed after reading failures from these sentences, so
the "after" numbers are not held out and are no accuracy estimate.
Learner sentence: none (tool defect).

Usage: python guard_before_after.py BASELINE_PRODUCT_DIR
"""
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEEDS_EVIDENCE = {"best_move", "evaluation_value", "evaluation_sign", "candidate_compare",
                  "material_change", "attack_target", "mate_score", "move_quality",
                  "coverage_universal", "reply_count", "superlative_claim", "engine_backing"}
BOARD = {"move_legal", "capture", "check", "mate", "fork", "pin", "file_opened",
         "piece_attacks", "center_control", "development"}
DUMP = """
import json, sys
sys.path[:0] = [sys.argv[1], sys.argv[2]]
import polywdl_guard_replay as r
from c3x_claim_guard import guard_explanation
from c3x_polywdl_bridge import build_context
for name in r.SETS:
    for item, cond, fen, text in r.load(name):
        if text:
            out = guard_explanation({"fen": fen}, text, polywdl=build_context(fen))
            for s in out["sentences"]:
                print(json.dumps([f"{name}:{cond}", item, s["index"], s["verdict"],
                                  [[c["kind"], c["status"], c["reason"]] for c in s["claims"]],
                                  out["error"]]))
"""


def rows(product):
    # polywdl_guard_replay prepends the tree's product/, so preload from `product`.
    code = DUMP.replace("import polywdl_guard_replay as r",
                        "import c3x_claim_guard, c3x_polywdl_bridge\nimport polywdl_guard_replay as r")
    out = subprocess.run([sys.executable, "-c", code, str(product), str(HERE)],
                         capture_output=True, text=True, check=True).stdout
    return [json.loads(line) for line in out.splitlines()]


def bucket(verdict, claims):
    if verdict != "UNVERIFIABLE":
        return verdict
    return "UNMEASURED" if any(k in NEEDS_EVIDENCE for k, _, _ in claims) else "OTHER"


def compare(baseline, candidate):
    table, moves, holds = {}, Counter(), []
    for old, new in zip(baseline, candidate, strict=True):
        assert old[:3] == new[:3] and not old[5] and not new[5], (old, new)
        group = table.setdefault(old[0], {"before": Counter(), "after": Counter()})
        group["before"][bucket(old[3], old[4])] += 1
        group["after"][bucket(new[3], new[4])] += 1
        if old[3] != new[3]:
            moves[f"{old[3]}->{new[3]}"] += 1
            if not any(k in BOARD for k, _, _ in old[4] + new[4]):
                holds.append(old[:3])
    return {"schema": "c3x-guard-before-after-v1", "sentences": len(candidate),
            "status": "HOLD" if holds else "OK", "holds": holds,
            "changed": dict(sorted(moves.items())), "groups": table}


if __name__ == "__main__":
    print(json.dumps(compare(rows(Path(sys.argv[1])), rows(HERE.parents[2] / "product")),
                     sort_keys=True, indent=1))
