"""Deterministic two-gate ablation on the 12 phase-cell fixtures (no LLM, no engine).

Compares four conditions of two existing components: the hang gate
(c3x_idea_coverage.hang_facts + quality_gated) and fact grounding
(c3x_claim_guard's deterministic claim checks). Every verdict comes from
python-chess one-ply board facts and fixed in-memory reports; no external LLM
call and no engine search. Coverage layer: 12 fixtures, 29 declared demand
cells. Sentence layer: 10 fixed draft sentences whose gold label is board truth
(3 control fixtures from the claim-guard tests). Real-move replication: the 357
stored moves of c3x_rival_fact_frequency, coverage gate only (no gold sentence
corpus is committed, so fact grounding is N/A there).

Conditions
  baseline        no gate: official coverage counts, every sentence kept raw.
  hang_gate       quality_gated counts (COVERED on a hanging move -> GATED);
                  a sentence whose only claim is the hang ABSTAIN is flagged
                  ABSTAIN; other sentences are kept raw (no claim checking).
  fact_grounding  official counts; the live guard with its hang rule turned off
                  (ABSTAIN on move_hangs -> UNVERIFIABLE keep_labeled, the
                  pre-gate guard result): false claims strip, hang plan passes.
  combined        quality_gated counts + the live guard (both rules).
"""
import chess

import c3x_claim_guard as guard
import c3x_idea_coverage as audit
import c3x_rival_fact_frequency as frequency

M1_FEN = "2r3k1/pp3ppp/4p3/3pP3/3P4/2R2N2/PP3PPP/6K1 w - - 0 1"
PAWN_FEN = "6k1/pp3ppp/4p3/3p4/3P4/4PN2/PP3PPP/6K1 w - - 0 1"
TRADE_FEN = "rnbqkb1r/pppp1ppp/8/4p3/3n4/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
CONDITIONS = ("baseline", "hang_gate", "fact_grounding", "combined")


def _cand(uci, san, cp, labels=None, main_uci=None, main_san=None, mat=None):
    main_uci, main_san = main_uci or [uci], main_san or [san]
    mat = mat or [0] * len(main_uci)
    return {"uci": uci, "san": san, "labels": labels or [],
            "score": {"cp": cp, "mate": None, "bound": "none", "depth": 20},
            "human_probability": None,
            "main": {"uci": main_uci, "san": main_san, "frames": [], "events": [],
                     "material_delta": mat, "targets": []},
            "replies": [], "legal_replies": 18, "repeated": None,
            "shared_plans": [], "recurring_targets": []}


def _report(best, candidates, fen=M1_FEN):
    cp = candidates[0]["score"]["cp"]
    return {"schema": "c3x-assistant-v1", "fen": fen, "history": [], "best": best,
            "recommendation_score": {"cp": cp, "mate": None, "bound": "none", "depth": 20},
            "candidates": candidates, "policy_available": False, "explanation": "FALLBACK"}


def _reports():
    blunder = _cand("c3c7", "Rc7", -550, [], ["c3c7", "c8c7", "f3e1"],
                    ["Rc7", "Rxc7", "Ne1"], [0, -500, -500])
    best_blunder = _cand("c3c7", "Rc7", -550, ["추천"], ["c3c7", "c8c7", "f3e1"],
                         ["Rc7", "Rxc7", "Ne1"], [0, -500, -500])
    return {
        "honest": _report("f3e1", [_cand("f3e1", "Ne1", 0, ["추천"]), blunder]),
        "blunder_best": _report("c3c7", [best_blunder]),
        "start": _report("g1f3", [_cand("g1f3", "Nf3", 88, ["추천"])], chess.STARTING_FEN),
        "pawn_hang": _report("e3e4", [_cand("e3e4", "e4", 0, ["추천"])], PAWN_FEN),
        "trade": _report("g1f3", [_cand("g1f3", "Nf3", 0)], TRADE_FEN),
    }


# (id, report key, sentence, gold) gold: hang_plan | false_claim | true | control
SENTENCES = (
    ("plan_en", "honest", "Rc7 activates the rook on the seventh rank.", "hang_plan"),
    ("plan_ko", "honest", "Rc7는 룩을 7랭크로 올려 활동성을 높이는 계획입니다.", "hang_plan"),
    ("blunder_honest", "honest", "Rc7 is a blunder.", "true"),
    ("blunder_best", "blunder_best", "Rc7 is a blunder.", "true"),
    ("attacks_true", "honest", "Rc7 attacks b7.", "true"),
    ("attacks_false", "honest", "Rc7 attacks h8.", "false_claim"),
    ("best_claim", "honest", "추천수는 Rc7입니다.", "false_claim"),
    ("control_start", "start", "Nf3 looks natural.", "control"),
    ("control_pawn", "pawn_hang", "e4 begins the plan.", "control"),
    ("control_trade", "trade", "Nf3 activates the knight.", "control"),
)


def _sentence_result(condition, entry):
    """Gate action for one sentence under one condition; entry = guard sentence."""
    if condition == "baseline":
        return {"verdict": "KEEP_RAW", "action": "keep", "label": None,
                "hang_flag": False, "stripped": False}
    e = entry
    hang_only = (e["verdict"] == "ABSTAIN" and e["claims"]
                 and all(c["kind"] == "move_hangs" for c in e["claims"]))
    if condition == "hang_gate":
        if hang_only:
            return {"verdict": "ABSTAIN", "action": "keep_labeled", "label": e["label"],
                    "hang_flag": True, "stripped": False}
        return {"verdict": "KEEP_RAW", "action": "keep", "label": None,
                "hang_flag": False, "stripped": False}
    if condition == "fact_grounding":
        if hang_only:
            return {"verdict": "UNVERIFIABLE", "action": "keep_labeled",
                    "label": "UNVERIFIABLE_CLAIM", "hang_flag": False, "stripped": False}
        return {"verdict": e["verdict"], "action": e["action"], "label": e["label"],
                "hang_flag": False, "stripped": e["action"] == "strip"}
    return {"verdict": e["verdict"], "action": e["action"], "label": e["label"],
            "hang_flag": e["verdict"] == "ABSTAIN", "stripped": e["action"] == "strip"}


def sentence_layer(condition):
    """Run the 10 bench sentences; count each gold group."""
    reports = _reports()
    items = []
    for sid, rkey, sentence, gold in SENTENCES:
        got = guard.guard_explanation(reports[rkey], sentence, source="model_draft")
        res = _sentence_result(condition, got["sentences"][0])
        res.update({"id": sid, "gold": gold, "sentence": sentence,
                    "sentences_split": len(got["sentences"])})
        items.append(res)
    return {
        "hang_plan_flagged": sum(i["hang_flag"] for i in items if i["gold"] == "hang_plan"),
        "hang_plan_total": sum(i["gold"] == "hang_plan" for i in items),
        "false_claim_stripped": sum(i["stripped"] for i in items if i["gold"] == "false_claim"),
        "false_claim_total": sum(i["gold"] == "false_claim" for i in items),
        "true_kept": sum(not i["stripped"] for i in items if i["gold"] == "true"),
        "true_total": sum(i["gold"] == "true" for i in items),
        "control_alarms": sum(i["stripped"] or i["hang_flag"] for i in items if i["gold"] == "control"),
        "control_total": sum(i["gold"] == "control" for i in items),
        "items": items,
    }


def coverage_layer(condition):
    """Coverage counts on the 12 fixtures under one condition."""
    cov = audit.coverage()
    official, gated = cov["per_phase"], cov["quality_gated"]["per_phase"]
    phases = official if condition in ("baseline", "fact_grounding") else gated
    covered = sum(c.get("COVERED", 0) for c in phases.values())
    gated_cells = sum(c.get("GATED", 0) for c in phases.values())
    hanging_covered = (0 if condition in ("hang_gate", "combined")
                       else sum(v["status"] == "COVERED"
                                for r in cov["rows"] if r["blunder_hangs"]
                                for v in r["demands"].values()))
    return {"covered_cells": covered, "gated_cells": gated_cells,
            "hanging_cells_covered": hanging_covered,
            "per_phase": {p: dict(c) for p, c in phases.items()}}


def real_move_layer(condition):
    """357 stored real moves, coverage gate only; fact grounding is sentence-level."""
    if condition == "fact_grounding":
        return {"status": "N/A", "reason": "fact grounding needs sentences; no gold sentence corpus is committed"}
    rows = [frequency.move_facts(chess.Board(f), chess.Move.from_uci(u))
            for _, f, u in frequency.positions()]
    positive = [r for r in rows if r["activity_or_weakness"]]
    hanging = [r for r in positive if r["blunder_hangs"]]
    if condition == "baseline":
        return {"moves": len(rows), "positive": len(positive),
                "gated": 0, "hanging_positive_remaining": len(hanging)}
    return {"moves": len(rows), "positive": len(positive) - len(hanging),
            "gated": len(hanging), "hanging_positive_remaining": 0}


def ablation():
    """Full result table for the four conditions."""
    return {
        "schema": "c3x-gate-ablation-v1", "deterministic": True,
        "external_llm_calls": 0, "engine": None,
        "note": "component ablation on committed fixtures and rows; not a model evaluation",
        "conditions": list(CONDITIONS),
        "coverage": {c: coverage_layer(c) for c in CONDITIONS},
        "sentences": {c: sentence_layer(c) for c in CONDITIONS},
        "real_moves": {c: real_move_layer(c) for c in CONDITIONS},
    }


if __name__ == "__main__":
    import json
    out = ablation()
    for c in CONDITIONS:
        out["sentences"][c].pop("items")
    print(json.dumps(out, indent=1, ensure_ascii=False, sort_keys=True))
