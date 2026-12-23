"""Model-independent chess study tools around the existing application port."""
import hashlib
import json
from typing import Any
from c3x_request_contracts import legal_request

def _raw(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")

def evidence_id(context, evidence):
    """Content address of observed evidence and exact study context, not a proof."""
    payload = json.dumps({"context": context, "evidence": evidence},
                         ensure_ascii=False, allow_nan=False, sort_keys=True,
                         separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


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
            "strategic_digest": c.get("strategic_digest"),
        })
    context = {"fen": report["fen"], "history": report["history"],
               "history_supplied": report.get("history_supplied", False),
               "engine_provenance": report["engine_provenance"],
               "nodes_per_root": report["nodes_per_root"], "elo": report["elo"],
               "schema": "c3x-harness-evidence-v1"}
    for c in candidates:
        c["evidence_id"] = evidence_id(context, c)
    return {
        "schema": "c3x-harness-evidence-v1", "fen": report["fen"],
        "history": report["history"], "history_supplied": report.get("history_supplied", False),
        "best": report["best"],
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
        return compact_evidence(self._application.assistant_evidence(_raw(payload)))

    def study_plan(self,fen: str,candidate: str,history: list[str] | None=None) -> dict[str,Any]:
        payload={"fen":fen,"candidate":candidate}
        if history is not None:payload["history"]=history
        report=self._application.study_plan(_raw(payload))
        report["evidence_id"]=evidence_id({"schema":report["schema"]},report)
        return report

    def study_game(self,pgn: str,side: str="both",max_lessons: int=3) -> dict[str,Any]:
        report=self._application.study_game(_raw({"pgn":pgn,"side":side,"max_lessons":max_lessons}))
        for lesson in report["lessons"]:
            lesson["evidence_id"]=evidence_id({"schema":report["schema"],"engine":report["engine_provenance"]},lesson)
        report["evidence_id"]=evidence_id({"schema":report["schema"]},report)
        return report

    def tell_game(self,pgn: str,scenes: int=7) -> dict[str,Any]:
        report=self._application.story(_raw({"pgn":pgn,"scenes":scenes}))
        report["evidence_id"]=evidence_id({"schema":report["schema"]},report)
        return report

    def why_better(self,fen: str,candidate_a: str,candidate_b: str) -> dict[str,Any]:
        report=self._application.why(_raw({"fen":fen,"candidate_a":candidate_a,"candidate_b":candidate_b}))
        report["evidence_id"]=evidence_id({"schema":report["schema"]},report)
        return report

    def compare_moves(self,fen: str,candidate_a: str,candidate_b: str,
                      history: list[str] | None=None,nodes: int=40000) -> dict[str,Any]:
        payload={"fen":fen,"candidate_a":candidate_a,"candidate_b":candidate_b,"nodes":nodes}
        if history is not None:payload["history"]=history
        report=self._application.compare_moves(_raw(payload))
        report["evidence_id"]=evidence_id({"schema":report["schema"]},report)
        return report

    def probe_reply(self, fen: str, candidate: str, reply: str,
                    history: list[str] | None = None, nodes: int = 40000) -> dict[str, Any]:
        payload = {"fen": fen, "candidate": candidate, "reply": reply, "nodes": nodes}
        if history is not None:
            payload["history"] = history
        report = self._application.probe_reply(_raw(payload))
        report["evidence_id"] = evidence_id({"schema": report["schema"]}, report)
        return report

    def adaptive_reply(self, fen: str, candidate: str, reply: str,
                       history: list[str] | None = None) -> dict[str, Any]:
        payload={"fen":fen,"candidate":candidate,"reply":reply}
        if history is not None:payload["history"]=history
        report=self._application.adaptive_reply(_raw(payload))
        report["evidence_id"]=evidence_id({"schema":report["schema"]},report)
        return report

    def compare_policies(self, fen: str, candidate_a: str, candidate_b: str,
                         history: list[str] | None = None, elo: int = 1800) -> dict[str, Any]:
        payload={"fen":fen,"candidate_a":candidate_a,"candidate_b":candidate_b,"elo":elo}
        if history is not None:payload["history"]=history
        report=self._application.compare_policies(_raw(payload))
        report["evidence_id"]=evidence_id({"schema":report["schema"]},report)
        return report
