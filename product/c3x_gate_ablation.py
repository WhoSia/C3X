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


