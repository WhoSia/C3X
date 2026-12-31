"""Offline replay of stored LLM reason sentences through the PolyWDL claim guard.

Frozen before running. Input: answers.json + prompts.json of llm_reasons_20261228
and llm_reasons_v2_20261230 (FEN read from each prompt). No engine, no network,
no new model call. No PolyWDL book or eval shard exists in the repository for
these positions, so the context is build_context(fen) with no evidence; nothing
is fabricated. The report given to the guard holds only the FEN.
Measured per set/condition: guard sentence verdicts, claim reasons,
TRACK_CONFUSION count, taxonomy tags (audit_commentary with empty evidence).
Fixed limits: with no engine report, evaluation claims cannot be checked; with no
cloud/book record TRACK_CONFUSION cannot occur; taxonomy cannot 'disagree'.
Sentences are judged against the ROOT position, so every REFUTED must be read by
hand before it is called a model error. Learner sentence: none (tool audit).
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import chess

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "product"))
from c3x_claim_guard import guard_explanation  # noqa: E402
from c3x_commentary_taxonomy import audit_commentary  # noqa: E402
from c3x_polywdl_bridge import build_context  # noqa: E402

SETS = ("llm_reasons_20261228", "llm_reasons_v2_20261230")
VERDICTS = ("SUPPORTED", "REFUTED", "OVERCLAIMED", "UNVERIFIABLE")


def load(name):
    fens = {}
    for row in json.loads((HERE / name / "prompts.json").read_text()):
        fens[row["id"]] = re.search(r"\(FEN\): (.+)", row["prompt"]).group(1).strip()
    for row in json.loads((HERE / name / "answers.json").read_text()):
        text = (row.get("answer") or {}).get("sentence")
        yield row["id"], row["condition"], fens[row["id"]], text


def replay():
    groups, refuted = {}, []
    for name in SETS:
        for item, condition, fen, text in load(name):
            g = groups.setdefault(f"{name}:{condition}", Counter())
            g["answers"] += 1
            if not text:
                g["no_sentence"] += 1
                continue
            out = guard_explanation({"fen": fen}, text, source="model_draft",
                                    polywdl=build_context(fen))
            if out["error"]:
                g["guard_error"] += 1
            for s in out["sentences"]:
                g["sentences"] += 1
                g[s["verdict"]] += 1
                for c in s["claims"]:
                    g[f"claim:{c['kind']}:{c['status']}"] += 1
                    g["TRACK_CONFUSION"] += c["reason"] == "TRACK_CONFUSION"
                    if c["status"] == "REFUTED":
                        refuted.append({"set": name, "id": item, "condition": condition,
                                        "fen": fen, "sentence": s["original"],
                                        "kind": c["kind"], "span": c["span"],
                                        "reason": c["reason"]})
            for tag in audit_commentary(text, {})["tags"]:
                g["tag:" + tag["category"]] += 1
    for g in groups.values():
        for key in VERDICTS + ("TRACK_CONFUSION", "guard_error"):
            g.setdefault(key, 0)
    return {"schema": "c3x-polywdl-guard-replay-v1", "refuted_claims": refuted,
            "groups": {k: dict(sorted(v.items())) for k, v in sorted(groups.items())}}


def later_legal(fen, san):
    """POST-HOC (added after first results): is SAN legal 1-2 plies after root?"""
    frontier = [chess.Board(fen)]
    for _ in range(2):
        nxt = []
        for board in frontier:
            for move in board.legal_moves:
                child = board.copy(stack=False)
                child.push(move)
                try:
                    child.parse_san(san)
                    return True
                except ValueError:
                    nxt.append(child)
        frontier = nxt
    return False


if __name__ == "__main__":
    result = replay()
    post = Counter()
    for r in result["refuted_claims"]:
        post["refuted_claims"] += 1
        if r["reason"] == "MOVE_NOT_LEGAL_OR_UNRESOLVED" and re.match(r"[KQRBNa-h]", r["span"]):
            if r["span"] not in ("takes", "capture", "check"):
                post["root_illegal_san"] += 1
                post["root_illegal_san_legal_within_2_plies"] += later_legal(r["fen"], r["span"])
    print("{\n \"schema\": " + json.dumps(result["schema"]) + ",")
    print(" \"posthoc\": " + json.dumps(post, sort_keys=True) + ",")
    print(" \"groups\": {")
    print(",\n".join("  " + json.dumps(k) + ": " + json.dumps(v, sort_keys=True)
                     for k, v in result["groups"].items()))
    print(" }\n}")
