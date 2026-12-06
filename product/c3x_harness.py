"""Model-independent chess study tools around the existing application port."""
import json
from typing import Any
from c3x_request_contracts import legal_request

def _raw(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")

def _compact_line(line):
    return {k: line[k] for k in ("uci", "san", "events", "material_delta", "targets")}

def compact_evidence(report):
    """Project a fresh application report; omit frames and generated prose."""
    candidates = []
    for c in report["candidates"]:
        candidates.append({
            "uci": c["uci"], "san": c["san"], "labels": c["labels"],
            "forced_score": c["score"], "human_probability": c["human_probability"],
            "main": _compact_line(c["main"]),
            "replies": [{"reply": r["reply"], "reply_uci": r["reply_uci"],
                         "line": _compact_line(r["line"])} for r in c["replies"]],
            "legal_replies": c["legal_replies"], "sampled_replies": len(c["replies"]),
            "repeated": c["repeated"], "shared_plans": c["shared_plans"],
            "recurring_targets": c.get("recurring_targets", []),
        })
    return {
        "schema": "c3x-harness-evidence-v1", "fen": report["fen"],
        "history": report["history"], "best": report["best"],
        "recommendation_score": report["recommendation_score"],
        "engine_provenance": report["engine_provenance"],
        "nodes_per_root": report["nodes_per_root"],
        "reported_nodes": report["reported_nodes"], "engine_calls": report["engine_calls"],
        "policy_available": report["policy_available"], "elo": report["elo"],
        "question_answer": report["question_answer"], "candidates": candidates,
        "scope": {"score_pov": "root_side_to_move", "sampled_replies_only": True,
                  "causal_explanation_validated": False,
                  "learner_transfer_validated": False,
                  "geometric_attack_is_not_tactical_proof": True},
    }

class ChessStudyHarness:
    """Read-only study operations; no model, arbitrary file or network access."""
    def __init__(self, application):
        self._application = application

    def legal_moves(self, fen: str, history: list[str] | None = None) -> dict[str, Any]:
        payload = {"fen": fen}
        if history is not None:
            payload["history"] = history
        return legal_request(_raw(payload))

    def analyze_position(self, fen: str, history: list[str] | None = None,
                         manual: str | None = None, elo: int = 1800,
                         nodes: int = 40000, question: str = "") -> dict[str, Any]:
        payload = {"fen": fen, "elo": elo, "nodes": nodes, "question": question}
        if history is not None:
            payload["history"] = history
        if manual is not None:
            payload["manual"] = manual
        return compact_evidence(self._application.assistant(_raw(payload)))
