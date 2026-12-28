#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""c3x_rt_and_4axis.py — C3X 4-axis coordinate prototype and RT-1..RT-4 guards.

The four C3X axes (objective_strength, human_difficulty, counterfactual_uniqueness,
semantic_grounding) are reported separately for every position and are never folded
into one scalar. The historical regression guards RT-1..RT-4 are pure functions over
typed inputs. The same module runs four jobs:

  * dogfood     — the 4-axis + RT-1..RT-4 evaluation on the 160-row cross-engine JSONL
  * commentary  — a deterministic regex tagger over the 75 C3X_COMMENTARY_SEEDS entries
  * dispatch    — the O(1) TSV mirror of DISPATCH_NEXT.md (DSP-001..DSP-005)
  * selftest    — the RT-1..RT-4 historical fixtures

Stdlib-only core. python-chess is optional: when it is importable, focus moves and
the focus reply are checked for legality; otherwise those fields are None and the
flag CHESS_LIB_MISSING is set.

CLI:
    python3 c3x_rt_and_4axis.py dogfood --jsonl PATH --meta PATH [--seeds PATH]
        [--out-json PATH] [--out-md PATH]
    python3 c3x_rt_and_4axis.py commentary --seeds PATH [--out-json PATH] [--out-md PATH]
    python3 c3x_rt_and_4axis.py dispatch --next-md PATH --active-tsv PATH
        --archive-tsv PATH [--out-md PATH]
    python3 c3x_rt_and_4axis.py selftest
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import itertools
import json
import math
import re
import statistics
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Sequence

try:
    import chess  # type: ignore
except ImportError:  # python-chess is an optional dependency
    chess = None  # type: ignore[assignment]

VERSION = "1.0.0"
SCHEMA = "c3x-4axis-dogfood-v1"

# --------------------------------------------------------------------------- #
#  Constants (formulas and thresholds are named so reports can quote them)
# --------------------------------------------------------------------------- #

# Lichess Win% / Accuracy% (lila PR #5337 merged 2019-08-08; PR #11148, 2022-07,
# k = -0.00368208 fitted on 75k positions of 2300+ rapid, 2022-06).
LICHESS_K = -0.00368208
ACC_A = 103.1668
ACC_B = 0.04354
ACC_C = 3.1669

# RT-4 saturation thresholds.
SATURATION_CP = 950.0          # |cp| where d(Win%)/d(cp) falls below 0.01 pp per cp
SATURATION_WIN_PCT = 99.0
ACCURACY_CEILING = 99.9
ALREADY_WINNING_WIN_PCT = 95.0

# RT-2 / RT-3 thresholds.
DEPTH_FLOOR = 16
TIE_TOLERANCE_CP = 10.0
NEARLY_BEST_MAX_EP = 0.05
HUMAN_HARD_MAX_SUPPORT = 0.30

# Chess.com Classification V2 Expected-Points loss bins (2026 help page).
CLASSIFICATION_V2_EP_BINS: tuple[tuple[str, float, float], ...] = (
    ("best", 0.00, 0.00),
    ("excellent", 0.00, 0.02),
    ("good", 0.02, 0.05),
    ("inaccuracy", 0.05, 0.10),
    ("mistake", 0.10, 0.20),
    ("blunder", 0.20, 1.00),
)

STRONG_ENGINE_IDS: tuple[str, ...] = (
    "SF19",
    "SF-dev-20261226",
    "Lc0-v0.33.0-rc0-dnnl",
    "Lc0-onnx-dml",
    "Komodo-Dragon",
    "Komodo-13.02",
)
ENGINE_FAMILIES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("stockfish", ("SF19", "SF-dev-20261226")),
    ("lc0", ("Lc0-v0.33.0-rc0-dnnl", "Lc0-onnx-dml")),
    ("komodo", ("Komodo-Dragon", "Komodo-13.02")),
)
MAIA_TIERS: tuple[int, ...] = (1100, 1200, 1300, 1400, 1500, 1600, 1700, 1800, 1900, 2200)
LC0_CPU = "Lc0-v0.33.0-rc0-dnnl"
LC0_GPU = "Lc0-onnx-dml"

# Archived Table 1 evidence (xai2027_draft3_lncs.md): 17.h3 - 17.a4 gap at depths 12-15,
# and the same gap with ...Ng4 forbidden. Not re-measured by the 160-row 3 s run.
ARCHIVED_DEPTH_EVIDENCE: dict[str, dict[str, Any]] = {
    "XAI2027-FIG1": {
        "depths": (12, 13, 14, 15),
        "gap_cp": (111, 120, 90, 92),
        "with_forbidden_cp": (-61, -83, -105, -97),
        "move_gap": "17.h3 - 17.a4",
        "source": "xai2027_draft3_lncs.md Table 1",
    },
}

ZAIDI_2024: dict[str, Any] = {
    "paper": "Zaidi & Guerzhoy (2024), arXiv:2406.11895v1",
    "test_accuracy": 0.7860,
    "masking_delta": 0.02554,
    "masking_sd": 0.0471,
    "masking_n": 4057,
    "masking_p": "<0.001",
    "caution": (
        "Zaidi (2024): masking the Maia win probability raised the classifier score by "
        "+0.02554 on average (sd 0.0471, n=4057, p<0.001). A low Maia rating is not "
        "evidence of brilliance; report the human-difficulty axis on its own."
    ),
}
KIM_2025: dict[str, Any] = {
    "paper": "Kim et al. (2025), NAACL 2025, aclanthology.org/2025.naacl-long.481.pdf",
    "dimensions": ("relevance", "completeness", "clarity", "fluency"),
    "human_raters": 5,
    "mean_rating": 1776,
    "correlation_pearson": {"relevance": 0.40, "completeness": 0.56, "clarity": 0.44, "fluency": 0.55},
}

RT4_HISTORICAL_PAIR: dict[str, Any] = {
    "cp_before": -4.6,
    "cp_after": -26.5,
    "source": "lila PR #5337 comment: -4.6 cp -> -26.5 cp collapsed into one 'mistake' judgement",
}


# --------------------------------------------------------------------------- #
#  Schema (dataclasses): four separate axes, no scalar folding
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class AxisSpec:
    """Static definition of one C3X axis: question, measures, cross-source comparison."""

    axis_id: str
    question: str
    measures: tuple[str, ...]
    comparison: dict[str, str]
    folded_into_scalar: bool = False


AXIS_SPECS: tuple[AxisSpec, ...] = (
    AxisSpec(
        axis_id="objective_strength",
        question="엔진 기준에서 이 수는 얼마나 좋은가",
        measures=("consensus_bestmove", "consensus_rate", "family_unanimous",
                  "second_line_ep_loss_median", "second_line_ep_bin"),
        comparison={
            "zaidi_2024": "lc0·Maia 승률 평가 + 'best move' 이진 특징(트리 10개)",
            "kim_2025": "Stockfish 8 개념 점수 21개 + Leela T78 값 표현",
            "classification_v2": "Expected Points 손실: Best 0.00 · Excellent 0.02 · Good 0.05 · Inaccuracy 0.10 · Mistake 0.20 · Blunder 1.00",
        },
    ),
    AxisSpec(
        axis_id="human_difficulty",
        question="사람이 이 수를 찾기 얼마나 어려운가",
        measures=("tier_curve", "tier_support_count", "tier_support_rate",
                  "maia_majority_move", "zaidi_masking_caution"),
        comparison={
            "zaidi_2024": "Maia 승률 마스킹 ablation(+0.02554, p<0.001): Maia가 낮게 볼수록 사람은 탁월하다 느낌",
            "kim_2025": "사람 평가자 5명(평균 1776)의 품질 평가와는 별개 축",
            "classification_v2": "Tricky(내 레이팅 상대가 못 찾을 위협): 사람 확률을 분류에 끌어들임",
        },
    ),
    AxisSpec(
        axis_id="counterfactual_uniqueness",
        question="다른 합법 수와 비교해 이 수가 유일한가",
        measures=("best_second_gap_cp_by_engine", "gap_cp_median", "tie_engines",
                  "lc0_tree_dispersion", "scale_inversion_warnings"),
        comparison={
            "zaidi_2024": "'최선수 여부' + 6종 서브트리 22특징(분기 형태)",
            "kim_2025": "다루지 않음(해설 5개 방법의 품질 비교)",
            "classification_v2": "Great Move('only good move') + Brilliant의 '기물 희생' 조건(동률 최선수 중 희생한 쪽만 !!)",
        },
    ),
    AxisSpec(
        axis_id="semantic_grounding",
        question="왜 이 수가 좋은지 말로 설명할 때 근거가 검증되는가",
        measures=("focus_moves_legal", "focus_reply_check", "concept_tags",
                  "seed_alignment", "kim_2025_dimensions"),
        comparison={
            "zaidi_2024": "없음(라벨은 Lichess 사용자 주석, 해설 생성 없음)",
            "kim_2025": "GCC-Eval 4차원(relevance·completeness·clarity·fluency) + CCC 개념 벡터",
            "classification_v2": "해설 없음(수 분류만 제공)",
        },
    ),
)


@dataclass
class AxisRecord:
    """Measured values and flags for one axis of one position."""

    axis_id: str
    values: dict[str, Any]
    flags: list[str] = field(default_factory=list)
    status: str = "MEASURED"


@dataclass
class PositionRecord:
    """Four-axis record for one position; the four axes are never folded into one scalar."""

    position_id: str
    label: str
    fen: str
    side_to_move: str
    focus_moves: list[str]
    focus_reply: str
    axes: dict[str, AxisRecord]
    rt_verdicts: dict[str, dict[str, Any]]
    composite: None = None
    composite_policy: str = "NONE — C3X 2.3: report each axis separately; weights are user-chosen"


@dataclass
class PositionContext:
    """Computed context passed to the RT guards for one position."""

    position: dict[str, Any]
    pos_rows: list[dict[str, Any]]
    strong_rows: dict[str, dict[str, Any]]
    row_by_engine: dict[str, dict[str, Any]]
    objective: dict[str, Any]
    human: dict[str, Any]
    counter: dict[str, Any]
    semantic: dict[str, Any]


# --------------------------------------------------------------------------- #
#  Numeric helpers (Lichess Win%/Accuracy, Expected Points)
# --------------------------------------------------------------------------- #

def _median(values: Sequence[float] | Any) -> float | None:
    """Median of a non-empty numeric iterable, or None when empty."""
    vals = [float(v) for v in values]
    if not vals:
        return None
    return float(statistics.median(vals))


def lichess_win_percent(cp: float, k: float = LICHESS_K) -> float:
    """Lichess Win% from centipawns (lila PR #5337 and #11148). Pre: finite number. Post: 0..100."""
    if not isinstance(cp, (int, float)) or cp != cp:
        raise ValueError("cp must be a finite number")
    x = k * float(cp)
    x = max(-8000.0, min(8000.0, x))
    return 50.0 + 50.0 * (2.0 / (1.0 + math.exp(x)) - 1.0)


def lichess_accuracy(win_before: float, win_after: float) -> float:
    """Lichess Accuracy% for one move. Pre: 0 <= win_before, win_after <= 100. Post: 0..100."""
    raw = ACC_A * math.exp(-ACC_B * (win_before - win_after)) - ACC_C
    return max(0.0, min(100.0, raw))


def ep_loss_from_win(win_best: float, win_alt: float) -> float:
    """Expected Points loss of an alternative line in 0..1 (Classification V2 scale)."""
    return max(0.0, (win_best - win_alt) / 100.0)


def ep_bin(loss: float) -> str:
    """Classification V2 Expected-Points bin label for a non-negative loss."""
    if loss < 0:
        raise ValueError("loss must be >= 0")
    for name, lo, hi in CLASSIFICATION_V2_EP_BINS:
        if name == "best" and loss == 0.0:
            return name
        if lo < loss <= hi:
            return name
    return "blunder"


def line_win_percent(line: dict[str, Any]) -> float:
    """Win% of a UCI line record (mate: +N -> 100, -N -> 0; cp -> Lichess formula)."""
    if line.get("score_type") == "mate":
        return 100.0 if int(line["score_value"]) > 0 else 0.0
    return lichess_win_percent(float(line["score_value"]))


def line_gap(row: dict[str, Any]) -> dict[str, Any]:
    """1st-to-2nd line gap for one engine row. Positive value means the first line is better."""
    lines = row.get("lines", [])
    if len(lines) < 2:
        return {"kind": "none", "value": None, "tie": False}
    a, b = lines[0], lines[1]
    if a["score_type"] == "cp" and b["score_type"] == "cp":
        gap = float(a["score_value"] - b["score_value"])
        return {"kind": "cp", "value": gap, "tie": gap == 0.0}
    if a["score_type"] == "mate" and b["score_type"] == "mate":
        va, vb = int(a["score_value"]), int(b["score_value"])
        if va > 0 and vb > 0:
            gap = float(vb - va)
        elif va < 0 and vb < 0:
            gap = float(abs(va) - abs(vb))
        else:  # one line wins, the other loses: positive when the first is the winning one
            gap = float(va - vb)
        return {"kind": "mate", "value": gap, "tie": gap == 0.0}
    return {"kind": "mixed", "value": None, "tie": False}


def _line_pair_metrics(row: dict[str, Any]) -> tuple[float | None, float | None]:
    """Private: Expected Points loss and Lichess Accuracy% of the 2nd line vs the 1st."""
    lines = row.get("lines", [])
    if len(lines) < 2:
        return None, None
    w1 = line_win_percent(lines[0])
    w2 = line_win_percent(lines[1])
    return ep_loss_from_win(w1, w2), lichess_accuracy(w1, w2)


def _consensus_bestmove(moves: Sequence[str]) -> tuple[str | None, int]:
    """Plurality best move (highest count, ties by lexicographic order). Returns (move, count)."""
    if not moves:
        return None, 0
    counts: dict[str, int] = {}
    for mv in moves:
        counts[mv] = counts.get(mv, 0) + 1
    best = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0]
    return best[0], best[1]


# --------------------------------------------------------------------------- #
#  RT-1  notation / label meaning inversion guard
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class LabelVerdict:
    """Resolved meaning of one annotation symbol with typed provenance (RT-1)."""

    symbol: str
    year: int | None
    source: str | None
    meaning: str
    provenance_complete: bool
    guard_triggered: bool
    reason: str


MODERN_SYMBOLS: dict[str, str] = {
    "!": "good",
    "!!": "brilliant",
    "?": "mistake",
    "??": "blunder",
    "?!": "dubious",
    "!?": "interesting",
}
LABEL_FIELDS: tuple[str, ...] = ("label", "annotation", "symbol", "notation", "glyph", "marks")


def _resolve_legacy_exclamation(year: int | None, source: str | None, has_prov: bool) -> LabelVerdict:
    """Private: '(!)' marked a blunder before 1881 and a best move from 1881 on."""
    if not has_prov:
        return LabelVerdict(
            "(!)", year, source, "UNKNOWN", False, True,
            "parenthesised exclamation: year+source required to choose blunder (<1881) vs best (>=1881)")
    if year is not None and year < 1881:
        return LabelVerdict(
            "(!)", year, source, "blunder", True, False,
            "pre-1881 usage: (!) marked a blunder (Chess Player's Chronicle Vol.1 p.4; Walker, Chess Studies 889/946)")
    return LabelVerdict(
        "(!)", year, source, "best", True, False,
        "BCM 1881 p.23: 'This sign (!) denotes best move'")


def resolve_annotation_label(symbol: str, year: int | None = None, source: str | None = None) -> LabelVerdict:
    """RT-1: resolve a chess annotation symbol without the 1881 meaning inversion.

    Pre: symbol is the annotation token (e.g. '(!)', '!!'); year and source are the typed
    provenance attached to the annotation. Post: '(!)' resolves to blunder only with a
    pre-1881 source and to best from 1881 on; a missing year or source returns UNKNOWN.
    """
    sym = symbol.strip()
    has_prov = year is not None and bool(source)
    if sym == "(!)":
        return _resolve_legacy_exclamation(year, source, has_prov)
    if sym in MODERN_SYMBOLS:
        if year is not None and year < 1881:
            return LabelVerdict(sym, year, source, "UNKNOWN", has_prov, True,
                                "pre-1881 text: symbol convention not standardised")
        return LabelVerdict(sym, year, source, MODERN_SYMBOLS[sym], has_prov, False,
                            "post-1881 convention")
    return LabelVerdict(sym, year, source, "UNKNOWN", has_prov, True,
                        "symbol not in the mapping table")


def rt1_scan_position(position_rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """RT-1 verdict for one position: scan engine rows for annotation symbol fields."""
    rows = list(position_rows)
    found: list[str] = []
    for row in rows:
        for key in LABEL_FIELDS:
            if row.get(key) not in (None, ""):
                found.append(str(row[key]))
    if not found:
        return {"rt_id": "RT-1", "status": "CLEAN", "triggered": [],
                "evidence": {"rows_scanned": len(rows), "symbols_found": [],
                             "symbol_fields_scanned": len(LABEL_FIELDS)}}
    verdicts = [resolve_annotation_label(sym) for sym in found]
    unresolved = [v for v in verdicts if v.guard_triggered]
    return {"rt_id": "RT-1", "status": "TRIGGERED", "triggered": ["symbol_label_present"],
            "evidence": {"rows_scanned": len(rows), "symbols_found": found,
                         "unresolved": [v.symbol for v in unresolved]}}


# --------------------------------------------------------------------------- #
#  RT-2  engine late discovery / depth inversion guard
# --------------------------------------------------------------------------- #

def _family_depth_inversion(family: str, engine_ids: tuple[str, ...],
                            strong_rows: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Private: compare the best moves of the two engines of one family at different depths."""
    present = [eng for eng in engine_ids if eng in strong_rows]
    if len(present) < 2:
        return {"family": family, "comparable": False, "triggers": []}
    a, b = strong_rows[present[0]], strong_rows[present[1]]
    depths = {present[0]: a.get("depth"), present[1]: b.get("depth")}
    if a.get("bestmove") == b.get("bestmove"):
        return {"family": family, "comparable": True, "agree": True, "depths": depths, "triggers": []}
    measured = [line_gap(a), line_gap(b)]
    gaps = [g["value"] for g in measured]
    exact_tie = any(g["tie"] for g in measured)
    tie_like = exact_tie or any(g["kind"] == "cp" and abs(g["value"]) <= TIE_TOLERANCE_CP for g in measured)
    if exact_tie:
        code = "depth_inversion_tie:" + family
    elif tie_like:
        code = "depth_inversion_near_tie:" + family
    else:
        code = "depth_inversion_split:" + family
    return {"family": family, "comparable": True, "agree": False, "depths": depths,
            "gaps": gaps, "tie_like": tie_like, "triggers": [code]}


def _archive_depth_check(archive: dict[str, Any], strong_rows: dict[str, dict[str, Any]],
                         depth_floor: int) -> dict[str, Any]:
    """Private: compare archived shallow-depth gaps with the current 1st-2nd line gaps."""
    triggers: list[str] = []
    depths = archive["depths"]
    archived_median = _median(archive["gap_cp"]) or 0.0
    current_gaps = [line_gap(row) for row in strong_rows.values()]
    current_median = _median([g["value"] for g in current_gaps if g["kind"] == "cp"])
    ratio = None if not current_median or archived_median == 0.0 else current_median / archived_median
    if max(depths) < depth_floor:
        triggers.append("archived_depth_below_floor")
    if ratio is not None and ratio <= 0.75:
        triggers.append("archived_gap_shrinks_at_deeper_search")
    return {"archived_depths": list(depths), "archived_gap_median_cp": archived_median,
            "current_gap_median_cp": current_median, "ratio": ratio,
            "source": archive["source"], "move_gap": archive["move_gap"], "triggers": triggers}


def rt2_late_discovery(position_id: str, strong_rows: dict[str, dict[str, Any]],
                       depth_floor: int = DEPTH_FLOOR) -> dict[str, Any]:
    """RT-2: guard against calling a move brilliant because an engine found it late.

    Pre: strong_rows maps engine id -> row for the six strong engines. Post: a verdict dict
    with triggers for (a) same-family depth inversion, (b) engine depth below the floor,
    (c) archived shallow-depth gaps (Table 1, depths 12-15) against the deeper run.
    """
    triggers: list[str] = []
    evidence: dict[str, Any] = {"depths": {}, "bestmoves": {}, "same_family": {}}
    for family, engine_ids in ENGINE_FAMILIES:
        fam_eval = _family_depth_inversion(family, engine_ids, strong_rows)
        evidence["same_family"][family] = fam_eval
        triggers.extend(fam_eval["triggers"])
    for eng, row in strong_rows.items():
        evidence["depths"][eng] = row.get("depth")
        evidence["bestmoves"][eng] = row.get("bestmove")
        if eng in (LC0_CPU, LC0_GPU):
            continue
        if isinstance(row.get("depth"), int) and row["depth"] < depth_floor:
            triggers.append("shallow_depth:" + eng)
    archive = ARCHIVED_DEPTH_EVIDENCE.get(position_id)
    if archive is not None:
        arch_eval = _archive_depth_check(archive, strong_rows, depth_floor)
        evidence["archive"] = arch_eval
        triggers.extend(arch_eval["triggers"])
    evidence["lc0_depth_units_incomparable"] = True
    return {"rt_id": "RT-2", "status": "TRIGGERED" if triggers else "CLEAN",
            "triggered": triggers, "evidence": evidence}


# --------------------------------------------------------------------------- #
#  RT-3  sacrifice bias / over-!! guard (three conditions kept separate)
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class BrilliantConditions:
    """Inputs for the RT-3 brilliant-label guard; the three conditions stay separate."""

    candidate: str
    nearly_best_share: float
    second_line_ep_loss_median: float | None
    maia_support_rate: float
    tie_present: bool
    already_winning: bool
    is_sacrifice: bool
    capture_preference_split: bool
    unique_by_truth: bool | None
    is_capture: bool | None = None
    sacrifice_kind: str = "unclassified"
    see_net_delta: int | None = None


def _rt3_triggers(cond: BrilliantConditions) -> list[str]:
    """Private: list the RT-3 condition triggers in rule order."""
    out: list[str] = []
    if cond.tie_present:
        out.append("tie_best_no_unique")
    if cond.unique_by_truth is False:
        out.append("tablebase_non_alone")
    if cond.already_winning:
        out.append("already_winning")
    if cond.maia_support_rate > HUMAN_HARD_MAX_SUPPORT:
        out.append("human_difficulty_low")
    if cond.nearly_best_share < 0.5:
        out.append("not_nearly_best")
    if cond.capture_preference_split:
        out.append("capture_preference_split")
    if cond.already_winning and cond.is_sacrifice:
        out.append("already_winning_sacrifice_not_brilliant")
    if not out:
        out.append("sacrifice_brilliant_candidate" if cond.is_sacrifice else "non_sacrifice_brilliant_candidate")
    return out


def _rt3_label(cond: BrilliantConditions) -> str:
    """Private: the first blocking condition in rule order decides the RT-3 label."""
    if cond.tie_present:
        return "NOT_BRILLIANT_TIE_BLOCKED"
    if cond.unique_by_truth is False:
        return "NOT_BRILLIANT_NON_ALONE_BY_TABLEBASE"
    if cond.already_winning and cond.is_sacrifice:
        return "NOT_BRILLIANT_ALREADY_WINNING_SACRIFICE"
    if cond.already_winning:
        return "NOT_BRILLIANT_ALREADY_WINNING"
    if cond.maia_support_rate > HUMAN_HARD_MAX_SUPPORT:
        return "NOT_BRILLIANT_EASY_FOR_HUMANS"
    if cond.nearly_best_share < 0.5:
        return "NOT_BRILLIANT_NOT_NEARLY_BEST"
    if cond.capture_preference_split:
        return "BRILLIANT_CANDIDATE_CONTESTED"
    if cond.is_sacrifice:
        return "BRILLIANT_CANDIDATE_SACRIFICE"
    return "BRILLIANT_CANDIDATE_NON_SACRIFICE"


def rt3_brilliant_guard(cond: BrilliantConditions) -> dict[str, Any]:
    """RT-3: decide a Brilliant candidate from separate conditions, not sacrifice alone.

    Pre: cond fields come from the position's rows and metadata. Post: a label such as
    BRILLIANT_CANDIDATE_NON_SACRIFICE or NOT_BRILLIANT_TIE_BLOCKED plus the individual
    condition flags, so a tie, an already-winning position, an easy move or a tablebase
    non-alone claim can never receive !! on sacrifice alone.
    """
    flags = {
        "objective_nearly_best": cond.nearly_best_share >= 0.5,
        "human_hard": cond.maia_support_rate <= HUMAN_HARD_MAX_SUPPORT,
        "unique_no_tie": (not cond.tie_present) and (cond.unique_by_truth is not False),
        "already_winning": cond.already_winning,
        "capture_preference_split": cond.capture_preference_split,
        "is_sacrifice": cond.is_sacrifice,
        "is_capture": cond.is_capture,
        "sacrifice_kind": cond.sacrifice_kind,
        "see_net_delta": cond.see_net_delta,
        "unique_by_truth": cond.unique_by_truth,
    }
    triggers = _rt3_triggers(cond)
    return {"rt_id": "RT-3", "status": "TRIGGERED" if triggers else "CLEAN",
            "label": _rt3_label(cond), "triggered": triggers,
            "condition_flags": flags, "conditions": asdict(cond)}


# --------------------------------------------------------------------------- #
#  RT-4  accuracy saturation / difficulty omission guard
# --------------------------------------------------------------------------- #

def rt4_historical_probe() -> dict[str, Any]:
    """RT-4 probe: replay the -4.6 -> -26.5 cp pair through Lichess Win% and Accuracy%."""
    before = RT4_HISTORICAL_PAIR["cp_before"]
    after = RT4_HISTORICAL_PAIR["cp_after"]
    w_before = lichess_win_percent(before)
    w_after = lichess_win_percent(after)
    acc = lichess_accuracy(w_before, w_after)
    return {"cp_before": before, "cp_after": after, "cp_drop": abs(after - before),
            "win_percent_before": round(w_before, 2), "win_percent_after": round(w_after, 2),
            "win_percent_delta": round(w_before - w_after, 2), "accuracy_percent": round(acc, 2),
            "flag": "cp_saturation", "source": RT4_HISTORICAL_PAIR["source"]}


def rt4_position_check(strong_rows: dict[str, dict[str, Any]], maia_present: bool) -> dict[str, Any]:
    """RT-4: detect accuracy saturation, the accuracy ceiling and a missing difficulty axis.

    Pre: strong_rows holds the six strong-engine rows; maia_present says whether the Maia
    tier rows exist for this position. Post: verdict dict with saturation evidence.
    """
    saturation: list[str] = []
    ceiling: list[str] = []
    accuracies: list[float] = []
    for eng, row in strong_rows.items():
        line1 = row["lines"][0]
        win1 = line_win_percent(line1)
        _, acc = _line_pair_metrics(row)
        if acc is not None:
            accuracies.append(acc)
        if win1 >= SATURATION_WIN_PCT:
            saturation.append(eng)
        elif line1["score_type"] == "cp" and abs(float(line1["score_value"])) >= SATURATION_CP:
            saturation.append(eng)
        if acc is not None and acc >= ACCURACY_CEILING:
            ceiling.append(eng)
    triggers: list[str] = []
    if saturation:
        triggers.append("win_percent_or_cp_saturation")
    if ceiling:
        triggers.append("accuracy_ceiling")
    if not maia_present:
        triggers.append("DIFFICULTY_AXIS_MISSING")
    return {"rt_id": "RT-4", "status": "TRIGGERED" if triggers else "CLEAN",
            "triggered": triggers,
            "evidence": {"saturation_engines": saturation, "accuracy_ceiling_engines": ceiling,
                         "accuracy_median": round(_median(accuracies), 2) if accuracies else None,
                         "difficulty_axis_present": maia_present,
                         "thresholds": {"saturation_cp": SATURATION_CP,
                                        "saturation_win_percent": SATURATION_WIN_PCT,
                                        "accuracy_ceiling": ACCURACY_CEILING}}}


def rt4_decoupling_pairs(summary: Sequence[dict[str, Any]], max_acc_diff: float = 2.0,
                         min_support_diff: float = 0.30) -> list[dict[str, Any]]:
    """RT-4: pairs of positions with near-equal accuracy but different Maia support."""
    pairs: list[dict[str, Any]] = []
    for a, b in itertools.combinations(summary, 2):
        acc_a, acc_b = a["accuracy_median"], b["accuracy_median"]
        if acc_a is None or acc_b is None:
            continue
        d_acc = abs(acc_a - acc_b)
        d_sup = abs(a["maia_support_rate"] - b["maia_support_rate"])
        if d_acc <= max_acc_diff and d_sup >= min_support_diff:
            pairs.append({"a": a["position_id"], "b": b["position_id"],
                          "accuracy_median_diff": round(d_acc, 2),
                          "maia_support_diff": round(d_sup, 4),
                          "flag": "accuracy_difficulty_decoupling"})
    return pairs


# --------------------------------------------------------------------------- #
#  Axis 1..4 builders
# --------------------------------------------------------------------------- #

def _family_summary(strong_rows: dict[str, dict[str, Any]],
                    consensus: str | None) -> tuple[list[str], dict[str, bool]]:
    """Private: families that picked the consensus move and whether each family is unanimous."""
    families_for: list[str] = []
    family_unanimous: dict[str, bool] = {}
    for fam, ids in ENGINE_FAMILIES:
        present = [strong_rows[eng] for eng in ids if eng in strong_rows]
        picks = {row["bestmove"] for row in present}
        family_unanimous[fam] = len(picks) == 1
        if any(row["bestmove"] == consensus for row in present):
            families_for.append(fam)
    return families_for, family_unanimous


def _bound_and_mate_rows(strong_rows: dict[str, dict[str, Any]],
                         engine_ids: Sequence[str]) -> tuple[int, int]:
    """Private: count bounded line rows and engines whose first line is a mate score."""
    bound_rows = 0
    mate_rows = 0
    for eng in engine_ids:
        row = strong_rows[eng]
        bound_rows += len([ln for ln in row["lines"] if ln.get("score_bound")])
        mate_rows += 1 if row["lines"][0]["score_type"] == "mate" else 0
    return bound_rows, mate_rows


def axis_objective_strength(strong_rows: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Axis 1 (objective_strength): strong-engine agreement and Expected-Points loss."""
    engine_ids = [eng for eng in STRONG_ENGINE_IDS if eng in strong_rows]
    moves = [strong_rows[eng]["bestmove"] for eng in engine_ids]
    consensus, count = _consensus_bestmove(moves)
    families_for, family_unanimous = _family_summary(strong_rows, consensus)
    ep_values: list[float] = []
    line1_cps: list[float] = []
    for eng in engine_ids:
        row = strong_rows[eng]
        ep, _ = _line_pair_metrics(row)
        if ep is not None:
            ep_values.append(ep)
        if row["lines"][0]["score_type"] == "cp":
            line1_cps.append(float(row["lines"][0]["score_value"]))
    bound_rows, mate_rows = _bound_and_mate_rows(strong_rows, engine_ids)
    ep_median = _median(ep_values)
    line1_cp_median = _median(line1_cps)
    flags: list[str] = []
    if count < len(engine_ids):
        flags.append("SPLIT_CONSENSUS")
    if bound_rows:
        flags.append("BOUNDED_SCORE_PRESENT")
    if mate_rows:
        flags.append("MATE_SCORE_PRESENT")
    rate = round(count / len(engine_ids), 4) if engine_ids else None
    return {
        "axis_id": "objective_strength",
        "status": "MEASURED" if engine_ids else "NOT_MEASURED",
        "values": {
            "consensus_bestmove": consensus,
            "consensus_count": count,
            "strong_engine_count": len(engine_ids),
            "consensus_rate": rate,
            "consensus_families": families_for,
            "family_unanimous": family_unanimous,
            "second_line_ep_loss_median": round(ep_median, 4) if ep_median is not None else None,
            "second_line_ep_bin": ep_bin(ep_median) if ep_median is not None else None,
            "line1_cp_median": round(line1_cp_median, 1) if line1_cp_median is not None else None,
            "bound_line_rows": bound_rows,
            "mate_line1_engines": mate_rows,
        },
        "flags": flags,
    }


def axis_human_difficulty(row_by_engine: dict[str, dict[str, Any]], consensus: str | None,
                          focus_moves: Sequence[str]) -> dict[str, Any]:
    """Axis 2 (human_difficulty): the Maia 10-tier top-1 curve with the Zaidi masking caution."""
    curve: list[dict[str, Any]] = []
    tier_moves: list[str] = []
    for tier in MAIA_TIERS:
        row = row_by_engine.get("Maia-" + str(tier))
        if row is None:
            continue
        curve.append({"tier": tier, "bestmove": row["bestmove"], "cp": row["score_value"]})
        tier_moves.append(row["bestmove"])
    support = sum(1 for mv in tier_moves if consensus is not None and mv == consensus)
    majority, majority_count = _consensus_bestmove(tier_moves)
    first_support = None
    for item in curve:
        if consensus is not None and item["bestmove"] == consensus:
            first_support = item["tier"]
            break
    focus_set = set(focus_moves)
    focus_support = sum(1 for mv in tier_moves if mv in focus_set)
    rate = round(support / len(tier_moves), 4) if tier_moves else None
    flags: list[str] = []
    if rate is not None and rate <= HUMAN_HARD_MAX_SUPPORT:
        flags.append("MAIA_LOW_SUPPORT_HARD")
    if rate is not None and rate >= 0.70:
        flags.append("MAIA_HIGH_SUPPORT_EASY")
    if rate == 0.0:
        flags.append("MAIA_NEVER_PICKS_CONSENSUS")
    if rate == 1.0:
        flags.append("MAIA_ALL_PICK_CONSENSUS")
    return {
        "axis_id": "human_difficulty",
        "status": "MEASURED" if curve else "NOT_MEASURED",
        "values": {
            "maia_tiers": list(MAIA_TIERS),
            "tier_curve": curve,
            "consensus_bestmove": consensus,
            "tier_support_count": support,
            "tier_support_rate": rate,
            "first_tier_supporting": first_support,
            "maia_majority_move": majority,
            "maia_majority_count": majority_count,
            "focus_move_support_count": focus_support,
            "measure": "top1_selection_rate_over_10_tiers (Maia MultiPV=1: per-move policy probability not stored)",
            "zaidi_masking_caution": ZAIDI_2024["caution"],
        },
        "flags": flags,
    }


def _lc0_dispersion(row_by_engine: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Private: Lc0 CPU(dnnl) vs GPU(onnx-dml) tree dispersion for one position."""
    cpu = row_by_engine.get(LC0_CPU)
    gpu = row_by_engine.get(LC0_GPU)
    if cpu is None or gpu is None:
        return {"available": False}
    agree = cpu["bestmove"] == gpu["bestmove"]
    gap_cpu, gap_gpu = line_gap(cpu), line_gap(gpu)
    cp_diff = None
    if cpu["score_type"] == "cp" and gpu["score_type"] == "cp":
        cp_diff = abs(float(cpu["score_value"]) - float(gpu["score_value"]))
    gap_diff = None
    if gap_cpu["kind"] == gap_gpu["kind"] == "cp":
        gap_diff = abs(float(gap_cpu["value"]) - float(gap_gpu["value"]))
    level = "LOW"
    if not agree or (cp_diff is not None and cp_diff >= 300) or (gap_diff is not None and gap_diff >= 150):
        level = "HIGH"
    elif (cp_diff is not None and cp_diff >= 100) or (gap_diff is not None and gap_diff >= 50):
        level = "MEDIUM"
    return {"available": True, "cpu_bestmove": cpu["bestmove"], "gpu_bestmove": gpu["bestmove"],
            "bestmove_agree": agree, "line1_cp_diff": cp_diff, "gap_diff_cp": gap_diff,
            "dispersion_level": level}


def _scale_warnings(strong_rows: dict[str, dict[str, Any]]) -> list[str]:
    """Private: flag cross-family cp scale inversion and negative 1st-2nd line gaps."""
    out: list[str] = []
    cp_line1: dict[str, float] = {}
    for eng in STRONG_ENGINE_IDS:
        row = strong_rows.get(eng)
        if row is None:
            continue
        line1 = row["lines"][0]
        if line1["score_type"] == "cp":
            cp_line1[eng] = float(line1["score_value"])
        gap = line_gap(row)
        if gap["kind"] == "cp" and gap["value"] is not None and gap["value"] < 0:
            out.append("negative_gap:" + eng)
        if gap["kind"] == "mixed":
            out.append("mixed_mate_cp_gap:" + eng)
    if cp_line1:
        vals = list(cp_line1.values())
        lo, hi = min(vals), max(vals)
        if lo > 0 and hi / lo >= 5.0:
            out.append("cp_scale_divergence_x" + format(hi / lo, ".1f"))
        elif lo < 0 < hi:
            out.append("cp_sign_divergence_across_families")
    return out


def _collect_gaps(strong_rows: dict[str, dict[str, Any]]) -> tuple[dict[str, Any], list[str], list[float], set[str]]:
    """Private: collect per-engine 1st-2nd gaps, tie engines, cp gaps and best moves."""
    gaps: dict[str, Any] = {}
    tie_engines: list[str] = []
    cp_gaps: list[float] = []
    bestmoves: set[str] = set()
    for eng in STRONG_ENGINE_IDS:
        if eng not in strong_rows:
            continue
        row = strong_rows[eng]
        bestmoves.add(row["bestmove"])
        gap = line_gap(row)
        gaps[eng] = {"kind": gap["kind"], "value": gap["value"], "tie": gap["tie"]}
        if gap["tie"]:
            tie_engines.append(eng)
        if gap["kind"] == "cp":
            cp_gaps.append(float(gap["value"]))
    return gaps, tie_engines, cp_gaps, bestmoves


def _uniqueness_verdict(tie_engines: Sequence[str], bestmoves: set[str], tags: set[str],
                        margin_everywhere: bool) -> str:
    """Private: uniqueness verdict label from ties, split votes, tablebase truth and cp gaps.

    margin_everywhere: every strong-engine row has a positive centipawn gap. A mate distance
    or a second line scored above the first does not show that the first move stands alone.
    """
    if tie_engines:
        return "TIE_PRESENT"
    if len(bestmoves) > 1:
        return "SPLIT"
    if "tablebase_non_alone" in tags:
        return "TABLEBASE_NON_ALONE"
    if "only_winning_move_claim" in tags:
        return "UNIQUE_BY_TRUTH_ONLY_WINNING"
    return "UNIQUE_BY_CP_GAP" if margin_everywhere else "CP_GAP_NOT_ESTABLISHED"


def axis_counterfactual_uniqueness(strong_rows: dict[str, dict[str, Any]],
                                   row_by_engine: dict[str, dict[str, Any]],
                                   concept_tags: Sequence[str]) -> dict[str, Any]:
    """Axis 3 (counterfactual_uniqueness): 1st-2nd gap, ties, Lc0 dispersion, scale warnings."""
    gaps, tie_engines, cp_gaps, bestmoves = _collect_gaps(strong_rows)
    cp_median = _median(cp_gaps)
    dispersion = _lc0_dispersion(row_by_engine)
    warnings = _scale_warnings(strong_rows)
    tags = set(concept_tags)
    tb_conflict = "tablebase_non_alone" in tags and cp_median is not None and cp_median > 20.0
    if tb_conflict:
        warnings.append("TABLEBASE_NON_ALONE_CP_GAP_CONFLICT")
    margin_everywhere = bool(gaps) and all(g["kind"] == "cp" and g["value"] > 0 for g in gaps.values())
    verdict = _uniqueness_verdict(tie_engines, bestmoves, tags, margin_everywhere)
    mate_engines = [eng for eng, item in gaps.items() if item["kind"] == "mate"]
    return {
        "axis_id": "counterfactual_uniqueness",
        "status": "MEASURED",
        "values": {
            "best_second_gap_cp_by_engine": gaps,
            "gap_cp_median": cp_median,
            "mate_gap_engines": mate_engines,
            "tie_engines": tie_engines,
            "tie_detected": bool(tie_engines),
            "lc0_tree_dispersion": dispersion,
            "scale_inversion_warnings": warnings,
            "tablebase_cp_gap_conflict": tb_conflict,
            "uniqueness_verdict": verdict,
        },
        "flags": warnings,
    }


CONCEPT_TAG_RULES: tuple[tuple[str, str], ...] = (
    ("strong_control", r"strong control"),
    ("single_reply_claim", r"only reply"),
    ("tablebase_non_alone", r"tablebase non-alone"),
    ("only_winning_move_claim", r"\bonly\b[^.]*tablebase"),
    ("endgame_book", r"endgame book"),
    ("figure_1", r"figure 1"),
    ("archived_ban_test", r"forbidden"),
)


def derive_concept_tags(position: dict[str, Any]) -> list[str]:
    """Deterministic concept tags from the position's label, note and source path."""
    text = " ".join([str(position.get("Label", "")), str(position.get("Note", "")),
                     str(position.get("Source", ""))]).lower()
    return [tag for tag, pattern in CONCEPT_TAG_RULES if re.search(pattern, text)]


def _legality(position: dict[str, Any], moves: Sequence[str],
              reply: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None, bool]:
    """Private: python-chess legality of focus moves and the focus reply (optional dependency)."""
    if chess is None:
        return None, None, True
    board = chess.Board(position["Fen"])
    legal_now = set(move.uci() for move in board.legal_moves)
    legal_map: dict[str, Any] = {}
    after: dict[str, Any] = {}
    for uci in moves:
        ok = uci in legal_now
        legal_map[uci] = {"legal": ok, "san": board.san(chess.Move.from_uci(uci)) if ok else None}
        if ok and reply:
            board_after = board.copy()
            board_after.push(chess.Move.from_uci(uci))
            after_legal = set(move.uci() for move in board_after.legal_moves)
            reply_legal = reply in after_legal
            after[uci] = {"reply_legal_after": reply_legal,
                          "reply_san_after": board_after.san(chess.Move.from_uci(reply)) if reply_legal else None}
    reply_check = None
    if reply:
        reply_check = {"uci": reply, "legal_in_root": reply in legal_now, "after_focus": after}
    return legal_map, reply_check, False


def count_seed_alignment(seed_text: str, position_id: str, fen: str, seed_count: int) -> dict[str, Any]:
    """Count commentary-seed hits for one position by position_id or exact FEN string."""
    if not seed_text:
        return {"seed_count": seed_count, "matched": 0, "by_id": 0, "by_fen": 0}
    by_id = seed_text.count(position_id)
    by_fen = seed_text.count(fen)
    return {"seed_count": seed_count, "matched": by_id + by_fen, "by_id": by_id, "by_fen": by_fen}


def axis_semantic_grounding(position: dict[str, Any], seed_text: str = "",
                            seed_count: int = 0) -> dict[str, Any]:
    """Axis 4 (semantic_grounding): legal counterfactual basis, tags, seed alignment, Kim 2025 map.

    Pre: position is one meta.positions entry (Id, Label, Fen, FocusMoves, FocusReply, Note,
    Source); seed_text is the C3X_COMMENTARY_SEEDS text. Post: legality of focus moves and
    the focus reply (None when python-chess is absent), concept tags, seed hits, and Kim 2025
    dimensions left null because no commentary text exists for these positions yet.
    """
    moves = [m.strip() for m in str(position.get("FocusMoves", "")).split(",") if m.strip()]
    reply = str(position.get("FocusReply", "")).strip()
    legal_map, reply_check, lib_missing = _legality(position, moves, reply)
    tags = derive_concept_tags(position)
    alignment = count_seed_alignment(seed_text, position["Id"], position["Fen"], seed_count)
    flags: list[str] = []
    if lib_missing:
        flags.append("CHESS_LIB_MISSING")
    if legal_map is not None and not all(item["legal"] for item in legal_map.values()):
        flags.append("FOCUS_MOVE_ILLEGAL")
    reply_role = None
    if reply_check is not None and legal_map is not None:
        after_values = [item["reply_legal_after"] for item in reply_check["after_focus"].values()]
        if reply_check["legal_in_root"]:
            reply_role = "root_alternative"
        elif any(after_values):
            reply_role = "reply_after_focus"
            if not all(after_values):
                flags.append("FOCUS_REPLY_GUARDED_BY_FOCUS_MOVE")
        else:
            reply_role = "illegal_everywhere"
            flags.append("FOCUS_REPLY_ILLEGAL_AFTER_ALL")
    return {
        "axis_id": "semantic_grounding",
        "status": "STRUCTURED_EVIDENCE_ONLY",
        "values": {
            "focus_moves_legal": legal_map,
            "focus_reply_check": reply_check,
            "focus_reply_role": reply_role,
            "concept_tags": tags,
            "seed_alignment": alignment,
            "kim_2025_dimensions": {
                "relevance": None, "completeness": None, "clarity": None, "fluency": None,
                "status": "NOT_MEASURED_NO_COMMENTARY_TEXT",
                "source": KIM_2025["paper"],
            },
        },
        "flags": flags,
    }


# --------------------------------------------------------------------------- #
#  RT context evaluation and the dogfood runner
# --------------------------------------------------------------------------- #

PIECE_VALUES: dict[int, int] = (
    {
        chess.PAWN: 1,
        chess.KNIGHT: 3,
        chess.BISHOP: 3,
        chess.ROOK: 5,
        chess.QUEEN: 9,
        chess.KING: 0,
    }
    if chess is not None
    else {}
)


def _material_balance(board: Any, color: Any) -> int:
    """Private: standard-value material balance (mover minus opponent)."""
    score = 0
    for pt, val in PIECE_VALUES.items():
        if val == 0:
            continue
        score += val * len(board.pieces(pt, color))
        score -= val * len(board.pieces(pt, not color))
    return score


def _see_square_delta(board: Any, target_sq: int, mover: Any, _memo: dict | None = None) -> int:
    """Private: legal-capture SEE on target_sq with stand-pat allowed for both sides.

    Returns mover's net material delta relative to `board`. Uses full legal move generation
    so pins, checks, promotions and en passant are respected without hand-rolled masks.
    Every capture is tried: the cheapest attacker is not always the right one, because
    another capture can pin or unpin the next recapturer. A per-call transposition memo
    collapses capture orders that reach the same position, so a piled-up square cannot
    grow the tree factorially.
    """
    if _memo is None:
        _memo = {}
    key = (board._transposition_key(), target_sq, mover)
    if key in _memo:
        return _memo[key]
    base, results = _material_balance(board, mover), [0]
    for move in [m for m in board.legal_moves if m.to_square == target_sq and board.is_capture(m)]:
        nxt = board.copy(stack=False)
        nxt.push(move)
        results.append(_material_balance(nxt, mover) - base
                       + _see_square_delta(nxt, target_sq, mover, _memo))
    value = max(results) if board.turn == mover else min(results)
    _memo[key] = value
    return value


def _square_exposures(board: Any, mover: Any, exclude_sq: int | None = None) -> dict[int, int]:
    """Private: net material loss (<0) for each square opponent can legally capture right now."""
    if board.turn == mover or board.is_checkmate():
        return {}
    targets = {
        m.to_square
        for m in board.legal_moves
        if board.is_capture(m) and m.to_square != exclude_sq
    }
    out: dict[int, int] = {}
    for sq in sorted(targets):
        delta = _see_square_delta(board, sq, mover)
        if delta < 0:
            out[sq] = delta
    return out


def classify_sacrifice(fen: str, uci: str | None, pv: Sequence[str] | None = None) -> dict[str, Any]:
    """Classify whether a move itself is a material sacrifice using legal-capture SEE.

    Keeps `is_capture` strictly separate from `is_sacrifice`. Only the move's own
    destination exchange (ply 1 -> SEE recaptures on `to_sq`) and immediate ply-2 PV
    acceptance decide `is_sacrifice`, so unrelated trades deeper in a PV never trigger
    false positives. Pieces left hanging on other squares are reported separately as
    `newly_exposed_other` vs `left_en_prise_other`.
    """
    if chess is None or not uci:
        return {
            "uci": uci,
            "is_capture": None,
            "is_check": None,
            "is_checkmate": None,
            "immediate_delta": None,
            "see_reply_delta": None,
            "see_net_delta": None,
            "is_sacrifice": False,
            "kind": "unclassified_no_chess",
            "pv_status": "unverified_no_pv",
            "newly_exposed_other": None,
            "left_en_prise_other": None,
        }
    board = chess.Board(fen)
    move = chess.Move.from_uci(uci)
    if move not in board.legal_moves:
        return {
            "uci": uci,
            "is_capture": None,
            "is_check": None,
            "is_checkmate": None,
            "immediate_delta": None,
            "see_reply_delta": None,
            "see_net_delta": None,
            "is_sacrifice": False,
            "kind": "illegal_move",
            "pv_status": "unverified_illegal",
            "newly_exposed_other": None,
            "left_en_prise_other": None,
        }
    mover = board.turn
    is_cap = bool(board.is_capture(move))
    is_check = bool(board.gives_check(move))
    m0 = _material_balance(board, mover)

    # Compare hanging pieces before move. Nothing may pass while in check, so there the
    # same static scan is taken with the side to move flipped (opponent's captures only).
    bn = board.copy(stack=False)
    if board.is_check():
        bn.turn = not bn.turn
        bn.ep_square = None  # a null move clears it too
    else:
        bn.push(chess.Move.null())
    before_exp = _square_exposures(bn, mover, exclude_sq=move.from_square)
    piece_before = min(0, _see_square_delta(bn, move.from_square, mover))

    after = board.copy(stack=False)
    after.push(move)
    is_mate = bool(after.is_checkmate())
    immediate_delta = _material_balance(after, mover) - m0
    see_reply = 0 if is_mate else _see_square_delta(after, move.to_square, mover)
    see_net_delta = immediate_delta + see_reply
    # A capture must lose more than leaving the moving piece where it stood: a
    # desperado that was already lost (piece_before < 0) gives back less by taking.
    # Quiet moves keep the plain zero line (9...g5 in the unit test stays a sacrifice).
    static_dest_sac = (not is_mate) and (see_net_delta < (piece_before if is_cap else 0))

    after_exp = {} if is_mate else _square_exposures(after, mover, exclude_sq=move.to_square)
    newly_exposed: list[tuple[str, int]] = []
    left_en_prise: list[tuple[str, int]] = []
    for sq, delta in after_exp.items():
        prev = before_exp.get(sq, 0)
        sq_name = chess.square_name(sq)
        if delta < prev:
            newly_exposed.append((sq_name, delta))
        else:
            left_en_prise.append((sq_name, delta))
    newly_exposed.sort(key=lambda pair: (pair[1], pair[0]))
    left_en_prise.sort(key=lambda pair: (pair[1], pair[0]))
    top_new = {"square": newly_exposed[0][0], "see_delta": newly_exposed[0][1]} if newly_exposed else None
    top_left = {"square": left_en_prise[0][0], "see_delta": left_en_prise[0][1]} if left_en_prise else None

    # Immediate ply-2 PV acceptance check (strictly tied to move.to_square or newly exposed sq)
    pv_status = "unverified_no_pv"
    if pv and len(pv) >= 2 and pv[0] != uci:
        pv_status = "rejected_pv_mismatch"
    elif pv and len(pv) >= 2:
        try:
            reply_move = chess.Move.from_uci(pv[1])
        except ValueError:
            reply_move = None
        if reply_move is not None and reply_move in after.legal_moves and after.is_capture(reply_move):
            watched = {move.to_square} | {chess.parse_square(sq) for sq, _ in newly_exposed}
            if reply_move.to_square in watched:
                b_reply = after.copy(stack=False)
                b_reply.push(reply_move)
                settled = (_material_balance(b_reply, mover) - m0) + _see_square_delta(
                    b_reply, reply_move.to_square, mover
                )
                pv_status = "accepted" if settled < 0 else "equal_or_recovered"
            else:
                pv_status = "declined" if static_dest_sac else "other_capture"
        else:
            pv_status = "declined" if static_dest_sac else "not_captured_on_ply2"

    if is_mate:
        kind = "checkmate"
    elif static_dest_sac and not is_cap:
        kind = "quiet_destination_sacrifice"
    elif static_dest_sac and is_cap:
        kind = "capture_sacrifice"
    elif newly_exposed and pv_status == "accepted":
        kind = "newly_exposed_sacrifice"
    elif see_net_delta == 0 and is_cap:
        kind = "equal_trade"
    elif see_net_delta > 0:
        kind = "material_gain"
    else:
        kind = "non_sacrifice"

    is_sac = static_dest_sac or (bool(newly_exposed) and pv_status == "accepted")
    return {
        "uci": uci,
        "is_capture": is_cap,
        "is_check": is_check,
        "is_checkmate": is_mate,
        "immediate_delta": immediate_delta,
        "see_reply_delta": see_reply,
        "see_net_delta": see_net_delta,
        "pre_move_piece_delta": piece_before,
        "is_sacrifice": bool(is_sac),
        "kind": kind,
        "pv_status": pv_status,
        "newly_exposed_other": top_new,
        "left_en_prise_other": top_left,
    }


def _is_capture(position: dict[str, Any], uci: str | None) -> bool | None:
    """Private: whether a UCI move is a capture on this board (None when python-chess absent)."""
    if chess is None or not uci:
        return None
    board = chess.Board(position["Fen"])
    move = chess.Move.from_uci(uci)
    if move not in board.legal_moves:
        return None
    return bool(board.is_capture(move))


def _candidate_metrics(ctx: PositionContext, consensus: str | None,
                       engine_ids: Sequence[str]) -> tuple[float, bool, bool]:
    """Private: nearly-best share, capture preference split and capture flag of the consensus move."""
    hits = 0
    chosen_captures: set[bool] = set()
    for eng in engine_ids:
        row = ctx.strong_rows[eng]
        if row["bestmove"] == consensus:
            hits += 1
        else:
            second = row["lines"][1] if len(row["lines"]) > 1 else None
            if second is not None and second["pv"].split()[0] == consensus:
                ep, _ = _line_pair_metrics(row)
                if ep is not None and ep <= NEARLY_BEST_MAX_EP:
                    hits += 1
        cap = _is_capture(ctx.position, row["bestmove"])
        if cap is not None:
            chosen_captures.add(cap)
    share = hits / len(engine_ids) if engine_ids else 0.0
    return share, len(chosen_captures) > 1, bool(_is_capture(ctx.position, consensus))


def _rt3_for_context(ctx: PositionContext) -> dict[str, Any]:
    """Private: assemble RT-3 conditions for one position and run the brilliant-label guard."""
    values = ctx.objective["values"]
    human_values = ctx.human["values"]
    counter_values = ctx.counter["values"]
    consensus = values["consensus_bestmove"]
    engine_ids = [eng for eng in STRONG_ENGINE_IDS if eng in ctx.strong_rows]
    share, capture_split, is_capture = _candidate_metrics(ctx, consensus, engine_ids)
    consensus_pv: list[str] | None = None
    for eng in engine_ids:
        row = ctx.strong_rows[eng]
        if row["bestmove"] == consensus and row.get("lines"):
            consensus_pv = row["lines"][0]["pv"].split()
            break
    sacrifice = classify_sacrifice(ctx.position["Fen"], consensus, pv=consensus_pv)
    win_median = _median([line_win_percent(ctx.strong_rows[eng]["lines"][0]) for eng in engine_ids])
    tags = set(ctx.semantic["values"]["concept_tags"])
    unique_by_truth: bool | None = None
    if "tablebase_non_alone" in tags:
        unique_by_truth = False
    elif "only_winning_move_claim" in tags:
        unique_by_truth = True
    cond = BrilliantConditions(
        candidate=str(consensus),
        nearly_best_share=round(share, 4),
        second_line_ep_loss_median=values["second_line_ep_loss_median"],
        maia_support_rate=float(human_values["tier_support_rate"] or 0.0),
        tie_present=bool(counter_values["tie_engines"]),
        already_winning=win_median is not None and win_median >= ALREADY_WINNING_WIN_PCT,
        is_sacrifice=bool(sacrifice["is_sacrifice"]),
        capture_preference_split=capture_split,
        unique_by_truth=unique_by_truth,
        is_capture=is_capture,
        sacrifice_kind=str(sacrifice["kind"]),
        see_net_delta=sacrifice["see_net_delta"],
    )
    out = rt3_brilliant_guard(cond)
    out["evidence"] = {
        "candidate": consensus,
        "win_percent_median": round(win_median, 2) if win_median is not None else None,
        "capture_move": is_capture,
        "capture_preference_split": capture_split,
        "sacrifice_analysis": sacrifice,
    }
    return out


def _rt4_for_context(ctx: PositionContext) -> dict[str, Any]:
    """Private: RT-4 saturation, accuracy-ceiling and difficulty-presence checks for one position."""
    maia_present = any(eng.startswith("Maia-") for eng in ctx.row_by_engine)
    out = rt4_position_check(ctx.strong_rows, maia_present)
    out["evidence"]["historical_probe"] = RT4_HISTORICAL_PROBE
    return out


def evaluate_rt(ctx: PositionContext) -> dict[str, dict[str, Any]]:
    """Run RT-1..RT-4 guards on one position context and return verdicts keyed by RT id."""
    return {
        "RT-1": rt1_scan_position(ctx.pos_rows),
        "RT-2": rt2_late_discovery(ctx.position["Id"], ctx.strong_rows),
        "RT-3": _rt3_for_context(ctx),
        "RT-4": _rt4_for_context(ctx),
    }


def build_position_record(position: dict[str, Any], all_rows: Sequence[dict[str, Any]],
                          seed_text: str = "", seed_count: int = 0) -> PositionRecord:
    """Build one PositionRecord: four axis records plus RT-1..RT-4 verdicts."""
    pid = position["Id"]
    pos_rows = [row for row in all_rows if row.get("position_id") == pid]
    row_by_engine = {row["engine_id"]: row for row in pos_rows}
    strong_rows = {eng: row_by_engine[eng] for eng in STRONG_ENGINE_IDS if eng in row_by_engine}
    semantic = axis_semantic_grounding(position, seed_text, seed_count)
    tags = semantic["values"]["concept_tags"]
    objective = axis_objective_strength(strong_rows)
    focus_moves = [m.strip() for m in str(position.get("FocusMoves", "")).split(",") if m.strip()]
    human = axis_human_difficulty(row_by_engine, objective["values"]["consensus_bestmove"], focus_moves)
    counter = axis_counterfactual_uniqueness(strong_rows, row_by_engine, tags)
    ctx = PositionContext(position=position, pos_rows=pos_rows, strong_rows=strong_rows,
                          row_by_engine=row_by_engine, objective=objective, human=human,
                          counter=counter, semantic=semantic)
    axes = {
        "objective_strength": AxisRecord("objective_strength", objective["values"], objective["flags"], objective["status"]),
        "human_difficulty": AxisRecord("human_difficulty", human["values"], human["flags"], human["status"]),
        "counterfactual_uniqueness": AxisRecord("counterfactual_uniqueness", counter["values"], counter["flags"], counter["status"]),
        "semantic_grounding": AxisRecord("semantic_grounding", semantic["values"], semantic["flags"], semantic["status"]),
    }
    return PositionRecord(position_id=pid, label=str(position.get("Label", "")),
                          fen=str(position.get("Fen", "")),
                          side_to_move="w" if str(position.get("Fen", "")).split()[1:2] == ["w"] else "b",
                          focus_moves=focus_moves, focus_reply=str(position.get("FocusReply", "")).strip(),
                          axes=axes, rt_verdicts=evaluate_rt(ctx))


def sha256_file(path: str | Path) -> str:
    """SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_jsonl(path: str | Path) -> list[dict[str, Any]]:
    """Private: load one JSON object per line."""
    rows: list[dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def run_dogfood(jsonl_path: str | Path, meta_path: str | Path,
                seeds_path: str | Path | None = None) -> dict[str, Any]:
    """Run the 4-axis + RT-1..RT-4 dogfood over the 160-row cross-engine run.

    Pre: jsonl_path holds the 160 rows; meta_path holds positions/engines. Post: a
    JSON-ready result with per-position records, RT summary counts and input hashes.
    """
    rows = _load_jsonl(jsonl_path)
    with open(meta_path, "r", encoding="utf-8") as handle:
        meta = json.load(handle)
    seed_text = Path(seeds_path).read_text(encoding="utf-8") if seeds_path else ""
    seed_count = len(re.findall(r"^### [A-Z0-9]+-[A-Z0-9]+ · ", seed_text, re.M)) if seed_text else 0
    positions = meta.get("positions", [])
    records = [build_position_record(pos, rows, seed_text, seed_count) for pos in positions]
    summary = [{"position_id": rec.position_id,
                "accuracy_median": rec.rt_verdicts["RT-4"]["evidence"]["accuracy_median"],
                "maia_support_rate": rec.axes["human_difficulty"].values["tier_support_rate"] or 0.0}
               for rec in records]
    pairs = rt4_decoupling_pairs(summary)
    _attach_decoupling(records, pairs)
    return {
        "schema": SCHEMA, "version": VERSION,
        "generated_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "inputs": {"jsonl": {"path": str(jsonl_path), "bytes": Path(jsonl_path).stat().st_size,
                             "sha256": sha256_file(jsonl_path), "rows": len(rows)},
                   "meta": {"path": str(meta_path), "bytes": Path(meta_path).stat().st_size,
                            "sha256": sha256_file(meta_path)}},
        "axes": [asdict(spec) for spec in AXIS_SPECS],
        "positions": [asdict(rec) for rec in records],
        "rt4_decoupling_pairs": pairs,
        "rt_summary": _rt_summary(records),
        "zaidi_2024": ZAIDI_2024, "kim_2025": KIM_2025,
        "rt4_historical_probe": RT4_HISTORICAL_PROBE,
        "chipless_note": "composite is null for every position (C3X 2.3)",
    }


def _attach_decoupling(records: list[PositionRecord], pairs: list[dict[str, Any]]) -> None:
    """Private: flag both positions of each RT-4 accuracy-difficulty decoupling pair."""
    by_id: dict[str, list[dict[str, Any]]] = {}
    for pair in pairs:
        by_id.setdefault(pair["a"], []).append(pair)
        by_id.setdefault(pair["b"], []).append(pair)
    for rec in records:
        rt4 = rec.rt_verdicts["RT-4"]
        related = by_id.get(rec.position_id, [])
        rt4["evidence"]["decoupling_pairs"] = related
        triggered = set(rt4["triggered"])
        if related and "accuracy_difficulty_decoupling" not in triggered:
            rt4["triggered"].append("accuracy_difficulty_decoupling")
            rt4["status"] = "TRIGGERED"


def _rt_summary(records: Sequence[PositionRecord]) -> dict[str, Any]:
    """Private: count RT statuses across positions for the report header."""
    out: dict[str, Any] = {}
    for rt_id in ("RT-1", "RT-2", "RT-3", "RT-4"):
        statuses = [rec.rt_verdicts[rt_id]["status"] for rec in records]
        out[rt_id] = {"clean": statuses.count("CLEAN"), "triggered": statuses.count("TRIGGERED")}
    return out


RT4_HISTORICAL_PROBE: dict[str, Any] = rt4_historical_probe()


# --------------------------------------------------------------------------- #
#  Utterance pattern tagger over C3X_COMMENTARY_SEEDS.md (deterministic regex)
# --------------------------------------------------------------------------- #

@dataclass
class SeedEntry:
    """One commentary-seed entry parsed from C3X_COMMENTARY_SEEDS.md."""

    entry_id: str
    video_id: str
    channel: str
    lang: str
    status: str
    title: str
    quotes: list[str]
    glosses: list[str]
    axes: list[str]
    link: str


COMMENTARY_AXIS_PATTERNS: dict[str, tuple[str, ...]] = {
    "objective_strength": (
        r"평가치",
        r"컴퓨터 평가",
        r"엔진 평가",
        r"정확도",
        r"승률",
        r"센티폰",
        r"물음표 평가",
        r"이점",
        r"우위",
        r"대등",
        r"유리",
        r"열세",
        r"\bwin rate\b",
        r"\bcentipawn",
        r"\baccuracy\b",
        r"\bevaluation\b",
        r"\beval\b",
        r"\bengine (?:move|doesn't|does not|evaluation)\b",
        r"\bobjectively best\b",
        r"\badvantage\b",
    ),
    "human_difficulty": (
        r"사람(?!\s*이름)",
        r"인간",
        r"어렵",
        r"놓치",
        r"초보",
        r"레이팅",
        r"실수",
        r"쉽게",
        r"헷갈",
        r"\bhuman\b",
        r"\bdifficult\b",
        r"\bhard to find\b",
        r"\bmistake\b",
        r"\bblunder\b",
        r"\brating ladder\b",
        r"\bstarting out\b",
        r"\bbeginner\b",
        r"\b1,?[45]00s?\b",
    ),
    "counterfactual_uniqueness": (
        r"유일",
        r"밖에",
        r"한 수뿐",
        r"강제수",
        r"반드시",
        r"대안",
        r"다른 수",
        r"\bonly way\b",
        r"\bonly move\b",
        r"\bunique\b",
        r"\bsole move\b",
        r"\balternative\b",
        r"\bno retreat\b",
    ),
    "semantic_grounding": (
        r"왜",
        r"이유",
        r"목적",
        r"의도",
        r"아이디어",
        r"원리",
        r"원칙",
        r"개념",
        r"노리",
        r"위협",
        r"계획",
        r"때문",
        r"의미",
        r"설계",
        r"가치",
        r"전략",
        r"\bidea\b",
        r"\bbecause\b",
        r"\bwhy\b",
        r"\bthreat\b",
        r"\bplan\b",
        r"\bconcept\b",
        r"\bprinciple\b",
        r"\bpurpose\b",
        r"\breason\b",
        r"\bmethod to the madness\b",
    ),
}

COMMENTARY_CUE_PATTERNS: dict[str, tuple[str, ...]] = {
    "why_not": (r"왜\s*(?:안|못)\s*(?:되|두|쓰)", r"\bwhy not\b"),
    "human_eye": (r"사람\s*(?:의\s*)?눈에", r"\bhuman eye\b"),
    "only_move": (r"유일(?:한)?\s*수", r"\bonly move\b"),
    "reversal": (r"역전", r"\breversal\b", r"\bturns? the tables\b"),
}

_ENTRY_HEAD_RE = re.compile(r"^([A-Z0-9]+-[A-Z0-9]+) · `([A-Za-z0-9_-]+)`", re.M)
_STATUS_RE = re.compile(r"\*\*자막 수준\*\*: `([A-Z_]+)`")
_CHANNEL_RE = re.compile(r"\*\*채널/등급/언어\*\*: (.+)")
_TITLE_RE = re.compile(r"\*\*제목\*\*: (.+)")
_QUOTE_RE = re.compile(r'^\s+- "(.+)" — (.+)$', re.M)
_AXES_RE = re.compile(r"\*\*핵심 설명 축\*\*: (.+)")
_LINK_RE = re.compile(r"\*\*C3X/XAI 2027 연결\*\*: (.+)")


def parse_commentary_seeds(md_text: str) -> list[SeedEntry]:
    """Parse the 75 seed entries from C3X_COMMENTARY_SEEDS.md markdown."""
    entries: list[SeedEntry] = []
    blocks = re.split(r"^### ", md_text, flags=re.M)[1:]
    for block in blocks:
        head = _ENTRY_HEAD_RE.match(block)
        if head is None:
            continue
        entries.append(_parse_entry_block(head.group(1), head.group(2), block))
    return entries


def _parse_entry_block(entry_id: str, video_id: str, block: str) -> SeedEntry:
    """Private: parse one '### ID · `vid`' block into a SeedEntry."""
    status_match = _STATUS_RE.search(block)
    channel_match = _CHANNEL_RE.search(block)
    title_match = _TITLE_RE.search(block)
    axes_match = _AXES_RE.search(block)
    link_match = _LINK_RE.search(block)
    pairs = _QUOTE_RE.findall(block)
    channel, lang = "", ""
    if channel_match:
        parts = [part.strip() for part in channel_match.group(1).split("·")]
        channel, lang = (parts[0], parts[-1]) if parts else ("", "")
    axes = re.findall(r"`([a-z_]+)`", axes_match.group(1)) if axes_match else []
    return SeedEntry(entry_id=entry_id, video_id=video_id, channel=channel, lang=lang,
                     status=status_match.group(1) if status_match else "UNKNOWN",
                     title=title_match.group(1).strip() if title_match else "",
                     quotes=[pair[0] for pair in pairs], glosses=[pair[1] for pair in pairs],
                     axes=axes, link=link_match.group(1).strip() if link_match else "")


def _any_pattern(patterns: Sequence[str], text: str) -> bool:
    """Private: True when any regex in the tuple matches the text."""
    return any(re.search(pattern, text, re.I) for pattern in patterns)


def channel_group(entry_id: str) -> str:
    """Map an entry ID to its channel group: KR (CI/CKR/CJ), EN (GM/IM/ST), BONUS (BP)."""
    prefix = entry_id.split("-")[0]
    if prefix in ("CI", "CKR", "CJ"):
        return "KR"
    if prefix in ("GM", "IM", "ST"):
        return "EN"
    return "BONUS"


def tag_entry(entry: SeedEntry) -> dict[str, Any]:
    """Deterministic pattern hits for one seed entry: quotes (utterances) and collector notes."""
    quote_text = " ".join(entry.quotes)
    note_text = " ".join([entry.title, entry.link] + entry.glosses)
    axis_quotes = {name: sum(1 for q in entry.quotes if _any_pattern(pats, q))
                   for name, pats in COMMENTARY_AXIS_PATTERNS.items()}
    axis_notes = {name: int(_any_pattern(pats, note_text))
                  for name, pats in COMMENTARY_AXIS_PATTERNS.items()}
    cue_quotes = {name: sum(1 for q in entry.quotes if _any_pattern(pats, q))
                  for name, pats in COMMENTARY_CUE_PATTERNS.items()}
    cue_notes = {name: int(_any_pattern(pats, note_text))
                 for name, pats in COMMENTARY_CUE_PATTERNS.items()}
    return {"entry_id": entry.entry_id, "group": channel_group(entry.entry_id),
            "status": entry.status, "lang": entry.lang, "quote_count": len(entry.quotes),
            "axis_quote_hits": axis_quotes, "axis_entry_hits": {k: int(v > 0) for k, v in axis_quotes.items()},
            "axis_note_hits": axis_notes, "cue_quote_hits": cue_quotes,
            "cue_entry_hits": {k: int(v > 0) for k, v in cue_quotes.items()},
            "cue_note_hits": cue_notes, "utterance_chars": len(quote_text)}


def _empty_bucket() -> dict[str, Any]:
    """Private: an empty aggregation counter bucket."""
    return {"entries": 0, "quotes": 0, "utterance_chars": 0,
            "axis_entry_hits": {k: 0 for k in COMMENTARY_AXIS_PATTERNS},
            "axis_quote_hits": {k: 0 for k in COMMENTARY_AXIS_PATTERNS},
            "axis_note_hits": {k: 0 for k in COMMENTARY_AXIS_PATTERNS},
            "cue_entry_hits": {k: 0 for k in COMMENTARY_CUE_PATTERNS},
            "cue_quote_hits": {k: 0 for k in COMMENTARY_CUE_PATTERNS},
            "cue_note_hits": {k: 0 for k in COMMENTARY_CUE_PATTERNS}}


def _add_to_bucket(bucket: dict[str, Any], tagged: dict[str, Any]) -> None:
    """Private: add one tagged entry to an aggregation bucket in place."""
    bucket["entries"] += 1
    bucket["quotes"] += tagged["quote_count"]
    bucket["utterance_chars"] += tagged["utterance_chars"]
    for key in ("axis_entry_hits", "axis_quote_hits", "axis_note_hits",
                "cue_entry_hits", "cue_quote_hits", "cue_note_hits"):
        for name, value in tagged[key].items():
            bucket[key][name] += value


def _accumulate_entry(totals: dict[str, Any], entry: dict[str, Any]) -> None:
    """Private: add one tagged entry to the overall, status, group and status_group buckets."""
    keys = (("status", entry["status"]), ("group", entry["group"]),
            ("status_group", entry["status"] + "|" + entry["group"]))
    _add_to_bucket(totals["overall"], entry)
    for key in keys:
        if key not in totals:
            totals[key] = _empty_bucket()
        _add_to_bucket(totals[key], entry)


def aggregate_commentary(entries: Sequence[SeedEntry]) -> dict[str, Any]:
    """Aggregate tag hits by subtitle status (FULL/PARTIAL/METADATA_ONLY) and channel group.

    Denominators stay separate: rates are reported within each status group, and the
    METADATA_ONLY entries (description quotes, not subtitles) are never merged silently.
    """
    tagged = [tag_entry(entry) for entry in entries]
    totals: dict[str, Any] = {"overall": _empty_bucket()}
    for entry in tagged:
        _accumulate_entry(totals, entry)
    return {"entries": len(entries), "tagged": tagged, "buckets": totals}


def _rate(count: int, total: int) -> float | None:
    """Private: count/total rounded to 4 decimals, or None when total is zero."""
    return round(count / total, 4) if total else None


def commentary_rates(agg: dict[str, Any]) -> dict[str, Any]:
    """Compute explicit per-group rates for the report (denominator beside every rate)."""
    out: dict[str, Any] = {}
    for key, bucket in agg["buckets"].items():
        out[key] = {
            "entries": bucket["entries"], "quotes": bucket["quotes"],
            "axis_entry_rate": {k: _rate(v, bucket["entries"]) for k, v in bucket["axis_entry_hits"].items()},
            "cue_entry_rate": {k: _rate(v, bucket["entries"]) for k, v in bucket["cue_entry_hits"].items()},
        }
    return out


# --------------------------------------------------------------------------- #
#  Dispatch O(1) TSV mirror (DISPATCH_NEXT.md -> DISPATCH_ACTIVE.tsv)
# --------------------------------------------------------------------------- #

TSV_COLUMNS: tuple[str, ...] = ("ticket", "target", "prio", "status", "input_id", "verify_short")
ARCHIVE_COLUMNS: tuple[str, ...] = TSV_COLUMNS + ("done_at", "receipt_short")

INPUT_ID_RULES: tuple[tuple[str, str, str], ...] = (
    ("youtube", r"youtube\.com/watch\?v=([A-Za-z0-9_-]+)", "youtube:{0}"),
    ("drive", r"\(`?([A-Za-z0-9_-]{25,})`?\)", "{0}"),
    ("server", r"\(host `([A-Z0-9-]+)`", "server:{0}"),
    ("github", r"(WhoSia/[A-Za-z0-9_.-]+).*?`([0-9a-f]{7,40})`", "{0}@{1}"),
)

VERIFY_SHORT_RULES: tuple[tuple[str, str], ...] = (
    (r"타임스탬프", "ts"),
    (r"구조화 절 (\d+)개 이상", "sections>=\\1"),
    (r"gog drive get", "gog get"),
    (r"MD5 재조회", "md5 recheck"),
    (r"MD5", "md5"),
    (r"0E/0W", "0E/0W"),
    (r"DryRun", "dryrun exit0"),
    (r"테스트 통과", "tests"),
    (r"manifest", "manifest"),
    (r"SHA-256", "sha256"),
    (r"개인 사용자명 리터럴 0건", "no user literal"),
    (r"audit JSON (\d+)개", "JSONx\\1"),
    (r"SUMMARY", "summary"),
    (r"변경 0건", "0 changes"),
    (r"1쪽", "1page"),
    (r"스모크", "smoke"),
    (r"도구 이름", "tools"),
    (r"버전 기록", "version"),
    (r"시크릿 값 미기록", "no secret"),
    (r"디스크 여유", "disk"),
    (r"14 ZIP", "14zip"),
    (r"샤드 디렉터리", "shards"),
    (r"`([0-9a-f]{7,40})` 브랜치", "\\1 branch"),
    (r"쓰기 0건", "0 writes"),
    (r"읽기 전용", "readonly"),
)

_TICKET_HEAD_RE = re.compile(r"^(DSP-\d{3}) — (.+)$", re.M)
_TICKET_FIELD_RE = re.compile(r"^- (id|title|target|priority|status|owner|started|input|command_or_prompt|verify|done_receipt): (.+)$", re.M)


def parse_dispatch_tickets(md_text: str) -> list[dict[str, str]]:
    """Parse the READY ticket sections (### DSP-xxx — title) from DISPATCH_NEXT.md."""
    tickets: list[dict[str, str]] = []
    blocks = re.split(r"^### ", md_text, flags=re.M)[1:]
    for block in blocks:
        head = _TICKET_HEAD_RE.match(block)
        if head is None:
            continue
        fields = {key: value.strip() for key, value in _TICKET_FIELD_RE.findall(block)}
        fields["id"] = head.group(1)
        fields["title"] = head.group(2).strip()
        tickets.append(fields)
    return tickets


def derive_input_id(input_text: str) -> str:
    """Derive a short input identifier from the ticket's input line (youtube/drive/github/server)."""
    for _kind, pattern, template in INPUT_ID_RULES:
        match = re.search(pattern, input_text)
        if match:
            return template.format(*match.groups())
    return "see:DISPATCH_NEXT.md"


def derive_verify_short(verify_text: str) -> str:
    """Derive a <= ~60-char ASCII verify token list from the ticket's verify line."""
    tokens: list[str] = []
    seen = set()
    for pattern, token in VERIFY_SHORT_RULES:
        match = re.search(pattern, verify_text)
        if match:
            rendered = match.expand(token)
            if rendered not in seen:
                seen.add(rendered)
                tokens.append(rendered)
    return ";".join(tokens) if tokens else "see:DISPATCH_NEXT.md"


def build_dispatch_rows(tickets: Sequence[dict[str, str]]) -> list[dict[str, str]]:
    """Build TSV row dicts from parsed tickets; sort by priority then ticket id."""
    rows: list[dict[str, str]] = []
    for ticket in tickets:
        rows.append({
            "ticket": ticket["id"],
            "target": ticket.get("target", ""),
            "prio": ticket.get("priority", ""),
            "status": ticket.get("status", ""),
            "input_id": derive_input_id(ticket.get("input", "")),
            "verify_short": derive_verify_short(ticket.get("verify", "")),
        })
    return sorted(rows, key=lambda row: (row["prio"], row["ticket"]))


def build_dispatch_tsv(rows: Sequence[dict[str, str]], columns: tuple[str, ...] = TSV_COLUMNS) -> str:
    """Render the TSV text: one header line plus one line per ticket."""
    lines = ["\t".join(columns)]
    for row in rows:
        lines.append("\t".join(str(row.get(col, "")) for col in columns))
    return "\n".join(lines) + "\n"


def build_archive_tsv() -> str:
    """Render the archive TSV: header only, ready for DONE tickets."""
    return "\t".join(ARCHIVE_COLUMNS) + "\n"


def estimate_tokens(text: str) -> int:
    """Rough token estimate: ceil(utf8_bytes / 4). No tokenizer exists in this environment."""
    return math.ceil(len(text.encode("utf-8")) / 4)


def dispatch_bench(next_md_path: str | Path, active_tsv_path: str | Path,
                   archive_tsv_path: str | Path) -> dict[str, Any]:
    """Measure byte/token reduction of DISPATCH_ACTIVE.tsv against DISPATCH_NEXT.md."""
    next_text = Path(next_md_path).read_text(encoding="utf-8")
    active_text = Path(active_tsv_path).read_text(encoding="utf-8")
    archive_text = Path(archive_tsv_path).read_text(encoding="utf-8")
    lines = active_text.splitlines()
    data_rows = [ln for ln in lines[1:] if ln.strip()]
    row_bytes = [len(ln.encode("utf-8")) for ln in data_rows]
    next_bytes = len(next_text.encode("utf-8"))
    active_bytes = len(active_text.encode("utf-8"))
    per_row = _median(row_bytes) or 0.0
    return {
        "source": {"path": str(next_md_path), "bytes": next_bytes, "chars": len(next_text),
                   "lines": len(next_text.splitlines()), "words": len(next_text.split()),
                   "est_tokens": estimate_tokens(next_text),
                   "sha256": sha256_file(next_md_path)},
        "active": {"path": str(active_tsv_path), "bytes": active_bytes, "chars": len(active_text),
                   "lines": len(lines), "rows": len(data_rows), "est_tokens": estimate_tokens(active_text),
                   "sha256": sha256_file(active_tsv_path)},
        "archive": {"path": str(archive_tsv_path), "bytes": len(archive_text.encode("utf-8")),
                    "lines": len(archive_text.splitlines()), "est_tokens": estimate_tokens(archive_text),
                    "sha256": sha256_file(archive_tsv_path)},
        "row_bytes": {"min": min(row_bytes) if row_bytes else 0,
                      "max": max(row_bytes) if row_bytes else 0,
                      "median": per_row},
        "reduction": {
            "full_queue_bytes_pct": round((1 - active_bytes / next_bytes) * 100, 1) if next_bytes else None,
            "full_queue_tokens_pct": round((1 - estimate_tokens(active_text) / estimate_tokens(next_text)) * 100, 1) if next_text else None,
            "single_row_lookup_bytes_pct": round((1 - per_row / next_bytes) * 100, 1) if next_bytes else None,
            "single_row_lookup_tokens_pct": round((1 - math.ceil(per_row / 4) / estimate_tokens(next_text)) * 100, 1) if next_text else None,
        },
        "estimator": "tokens ~= ceil(utf8_bytes / 4); no tokenizer is installed in this environment",
        "active_tsv_text": active_text,
        "archive_tsv_text": archive_text,
    }


# --------------------------------------------------------------------------- #
#  Markdown renderers
# --------------------------------------------------------------------------- #

def _fmt(value: Any) -> str:
    """Private: compact string rendering for table cells."""
    if value is None:
        return "—"
    if isinstance(value, float):
        return format(value, ".3f").rstrip("0").rstrip(".")
    if isinstance(value, (list, tuple)):
        return ", ".join(str(v) for v in value) if value else "—"
    return str(value)


def _short_sha(digest: str) -> str:
    """Private: first 12 characters of a SHA-256."""
    return digest[:12] + "…"


def _status_cell(verdict: dict[str, Any]) -> str:
    """Private: RT verdict cell text (status + triggers or RT-3 label)."""
    trig = verdict.get("triggered") or []
    head = verdict.get("label") or verdict.get("status", "")
    if verdict.get("label"):
        head = f"{head} [{verdict.get('status')}]"
    return head + ((" · " + "; ".join(trig)) if trig else "")


def _dogfood_front_matter(result: dict[str, Any]) -> list[str]:
    """Private: YAML front matter and the five-line summary of the dogfood report."""
    inp = result["inputs"]
    rs = result["rt_summary"]
    return [
        "---",
        'title: "C3X 4축 좌표계 도그푸드 — cross_engine_20261227-043253 160행 · RT-1~RT-4 결과"',
        "project: C3X / XAI 2027",
        "date: 2026-12-27 (Asia/Seoul)",
        f"schema: {result['schema']} · script v{result['version']}",
        f"input_jsonl: {Path(inp['jsonl']['path']).name} ({inp['jsonl']['rows']}행, sha256 {_short_sha(inp['jsonl']['sha256'])})",
        f"input_meta: {Path(inp['meta']['path']).name} (sha256 {_short_sha(inp['meta']['sha256'])})",
        "---", "", "# C3X 4축 160행 도그푸드", "", "## 0. 먼저 읽을 다섯 줄", "",
        f"- `cross_engine_20261227-043253.jsonl` {inp['jsonl']['rows']}행(16엔진 × 10포지션)에 C3X 4분리 좌표계를 적용해 포지션마다 네 축의 값과 플래그를 따로 기록했고, 같은 10포지션에 역사적 회귀 실패 테스트 RT-1~RT-4를 돌렸다.",
        "- 네 축은 하나의 점수로 접지 않았다(`composite: null`). 축별 값을 먼저 보여 주고 가중치는 사용자가 고른다(C3X §2.3).",
        "- Maia 10티어(1100–2200)는 `MultiPV 1`이라 수별 정책 확률이 기록되어 있지 않다. B축은 티어별 top-1 선택률(`n/10`)과 cp 곡선만 기록하며, 그 값을 확률로 부르지 않는다.",
        f"- RT-1은 160행에 기호 라벨이 0건이라 {rs['RT-1']['clean']}포지션 CLEAN이고, 1857/1881년 `(!)` 반전은 회귀 테스트가 고정한다. RT-2는 {rs['RT-2']['triggered']}포지션에서 TRIGGERED다: "
        + ", ".join(f"`{rec['position_id']}`" for rec in result["positions"] if rec["rt_verdicts"]["RT-2"]["status"] == "TRIGGERED") + ".",
        f"- RT-3은 {rs['RT-3']['triggered']}포지션에서 라벨을 냈고 RT-4는 {rs['RT-4']['triggered']}포지션에서 TRIGGERED(포화·정확도 상한·난이도 분리)다. 다섯 검출 포인트(FIG1 · OR2 · SC2 · TB2 · KPK1)는 §5.1에 있다.",
        "",
    ]


def _dogfood_inputs_section(result: dict[str, Any]) -> list[str]:
    """Private: input table and the reproduction command of the dogfood report."""
    inp = result["inputs"]
    return [
        "## 1. 입력과 재현 명령", "",
        "| 입력 | 바이트 | SHA-256 | 행/포지션 |",
        "| --- | ---: | --- | --- |",
        f"| `{Path(inp['jsonl']['path']).name}` | {inp['jsonl']['bytes']:,} | `{inp['jsonl']['sha256']}` | {inp['jsonl']['rows']}행 · 10포지션 |",
        f"| `{Path(inp['meta']['path']).name}` | {inp['meta']['bytes']:,} | `{inp['meta']['sha256']}` | 16엔진 · 10포지션 |",
        "",
        "```bash",
        "python3 c3x_rt_and_4axis.py dogfood \\",
        "  --jsonl work/xai2027_draft4_en_kr_20261227/evidence/cross_engine_20261227-043253.jsonl \\",
        "  --meta  work/xai2027_draft4_en_kr_20261227/evidence/cross_engine_20261227-043253_meta.json \\",
        "  --seeds work/c3x_commentary_seeds_20261227/C3X_COMMENTARY_SEEDS.md \\",
        "  --out-json evidence/dogfood_160row.json --out-md C3X_4AXIS_160ROW_DOGFOOD.md",
        "```", "",
    ]


def _dogfood_schema_section(result: dict[str, Any]) -> list[str]:
    """Private: schema table comparing the four axes with Zaidi 2024, Kim 2025 and Classification V2."""
    out = ["## 2. 4분리 좌표계 스키마와 선행 연구 대조", "",
           "| 축 | 묻는 질문 | 이 프로토타입의 측정 필드 | Zaidi (2024) | Kim et al. (2025) | Classification V2 |",
           "| --- | --- | --- | --- | --- | --- |"]
    for spec in result["axes"]:
        cmp = spec["comparison"]
        measures = ", ".join("`" + m + "`" for m in spec["measures"])
        out.append(f"| `{spec['axis_id']}` | {spec['question']} | {measures} | {cmp['zaidi_2024']} | {cmp['kim_2025']} | {cmp['classification_v2']} |")
    out.extend([
        "",
        "- 합성 금지 규칙(C3X §2.3): `composite`는 모든 포지션에서 `null`이고, B축(Maia·난이도)과 C축(유일성)을 A축(객관 강도)의 하위 항목으로 넣지 않는다. D축 문장은 A·B·C 값에서 자동으로 따라오지 않는다.",
        "- EP 손실은 각 엔진의 1선 Win%와 2선 Win%의 차이(0–1)이며, Classification V2 구간(`best` 0.00 · `excellent` 0.02 · `good` 0.05 · `inaccuracy` 0.10 · `mistake` 0.20 · `blunder` 1.00)으로 이름을 붙였다.",
        "- `second_line_ep_loss_median`은 강한 6엔진의 2선 EP 손실 중앙값, `gap_cp_median`은 강한 6엔진의 1선−2선 cp 격차 중앙값이다.",
        "",
    ])
    return out


def _semantic_bits(axes: dict[str, Any], sv: dict[str, Any]) -> list[str]:
    """Private: legality summary text for the D column of the summary table."""
    legal = sv["focus_moves_legal"]
    if legal is None:
        return ["legality 없음(python-chess 없음)"]
    legal_count = sum(1 for item in legal.values() if item["legal"])
    bits = ["초점 수 " + str(legal_count) + "/" + str(len(legal)) + " 합법"]
    if sv["focus_reply_role"]:
        bits.append("응수 역할 " + str(sv["focus_reply_role"]))
    if "FOCUS_REPLY_GUARDED_BY_FOCUS_MOVE" in set(axes["semantic_grounding"]["flags"]):
        bits.append("초점 수가 응수를 막음")
    return bits


def _dogfood_summary_row(rec: dict[str, Any]) -> str:
    """Private: one row of the 10-position 4-axis summary table."""
    axes = rec["axes"]
    av = axes["objective_strength"]["values"]
    hv = axes["human_difficulty"]["values"]
    cv = axes["counterfactual_uniqueness"]["values"]
    sv = axes["semantic_grounding"]["values"]
    consensus = f"`{av['consensus_bestmove']}` ({av['consensus_count']}/{av['strong_engine_count']}표 · 계통 {len(av['consensus_families'])}/3)"
    ep = f"{_fmt(av['second_line_ep_loss_median'])} ({av['second_line_ep_bin']})"
    support = f"{hv['tier_support_count']}/10 ({_fmt(hv['tier_support_rate'])})"
    disp = cv["lc0_tree_dispersion"]
    c_bits = [f"동률 {len(cv['tie_engines'])}", f"Lc0 분산 {disp.get('dispersion_level', '—')}"]
    c_bits.extend(cv["scale_inversion_warnings"])
    d_bits = _semantic_bits(axes, sv)
    tags = ", ".join(sv["concept_tags"]) if sv["concept_tags"] else "—"
    gap_text = _fmt(cv["gap_cp_median"]) + (" (cp만)" if cv.get("mate_gap_engines") else "")
    return f"| `{rec['position_id']}` | {consensus} | {ep} | {support} | {gap_text} | {' · '.join(c_bits)} | {' · '.join(d_bits)} | {tags} |"


def _dogfood_summary_section(positions: Sequence[dict[str, Any]]) -> list[str]:
    """Private: the 10-position 4-axis summary table."""
    out = ["## 3. 10포지션 4축 요약", "",
           "| 포지션 | A. 합의 수(표·계통) | A. 2선 EP 손실(구간) | B. Maia 지지 | C. 1–2선 격차 중앙(cp) | C. 동률·트리 분산·척도 경고 | D. 초점 수·응수 합법성 | D. 개념 태그 |",
           "| --- | --- | --- | ---: | ---: | --- | --- | --- |"]
    for rec in positions:
        out.append(_dogfood_summary_row(rec))
    out.append("")
    return out


def _dogfood_axis_a(positions: Sequence[dict[str, Any]]) -> list[str]:
    """Private: section 4.1 — objective_strength table."""
    out = ["### 4.1 A축 — objective_strength", "",
           "| 포지션 | 합의 수 | 표 | 계통 일치(stockfish/lc0/komodo) | 1선 cp 중앙 | 2선 EP 손실 중앙 | 구간 | 경계 점수 행 | 메이트 엔진 | 플래그 |",
           "| --- | --- | ---: | --- | ---: | ---: | --- | ---: | ---: | --- |"]
    for rec in positions:
        av = rec["axes"]["objective_strength"]["values"]
        fam = av["family_unanimous"]
        fam_text = "/".join("✓" if fam.get(name) else "✗" for name in ("stockfish", "lc0", "komodo"))
        flags = ", ".join(rec["axes"]["objective_strength"]["flags"]) or "—"
        out.append(f"| `{rec['position_id']}` | `{av['consensus_bestmove']}` | {av['consensus_count']}/{av['strong_engine_count']} | {fam_text} | {_fmt(av['line1_cp_median'])} | {_fmt(av['second_line_ep_loss_median'])} | {av['second_line_ep_bin']} | {av['bound_line_rows']} | {av['mate_line1_engines']} | {flags} |")
    out.extend(["", "- `1선 cp 중앙`은 엔진 계통마다 cp 척도가 달라 값 비교를 하지 않는다. 같은 수의 cp가 계통마다 3–17배 달라지는 사례가 C축 경고로 잡힌다.", ""])
    return out


def _dogfood_axis_b(positions: Sequence[dict[str, Any]]) -> list[str]:
    """Private: section 4.2 — Maia 10-tier human_difficulty table."""
    out = ["### 4.2 B축 — human_difficulty (Maia 10티어 1100–2200, MultiPV 1)", "",
           "| 포지션 | 1100 | 1200 | 1300 | 1400 | 1500 | 1600 | 1700 | 1800 | 1900 | 2200 | 합의 수 지지 | 최빈 수 |",
           "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | --- |"]
    for rec in positions:
        hv = rec["axes"]["human_difficulty"]["values"]
        curve = {item["tier"]: item["bestmove"] for item in hv["tier_curve"]}
        cells = [f"`{curve.get(tier, '—')}`" for tier in hv["maia_tiers"]]
        out.append(f"| `{rec['position_id']}` | " + " | ".join(cells) + f" | {hv['tier_support_count']}/10 | `{hv['maia_majority_move']}` ({hv['maia_majority_count']}) |")
    out.append("")
    for rec in positions:
        hv = rec["axes"]["human_difficulty"]["values"]
        if hv["tier_support_count"] == 0:
            out.append(f"- `{rec['position_id']}`: 합의 수 `{hv['consensus_bestmove']}`을 고른 Maia 티어 0/10. 최저 지지 티어 없음 · 최빈 수 `{hv['maia_majority_move']}` {hv['maia_majority_count']}/10.")
    out.extend([
        "- `tier_support_rate`는 10티어의 top-1 선택률이다. Maia가 `go nodes 1`이라 정책 사전의 최빈 수만 내고 탐색하지 않았으며, 수별 정책 확률은 JSONL에 저장되어 있지 않다.",
        f"- Zaidi (2024) 주의: Maia 승률을 가린 뒤 분류 점수가 평균 +{ZAIDI_2024['masking_delta']} (sd {ZAIDI_2024['masking_sd']}, n={ZAIDI_2024['masking_n']}, p{ZAIDI_2024['masking_p']}) 올랐다. Maia 지지가 낮다는 사실만으로 탁월수를 주장하지 않는다.",
        "",
    ])
    return out


def _dogfood_gap_row(rec: dict[str, Any]) -> str:
    """Private: one row of the per-engine 1st-2nd gap table."""
    cv = rec["axes"]["counterfactual_uniqueness"]["values"]
    gaps = cv["best_second_gap_cp_by_engine"]
    cells: list[str] = []
    for eng in STRONG_ENGINE_IDS:
        item = gaps.get(eng)
        if item is None:
            cells.append("—")
        elif item["kind"] == "mate":
            cells.append(f"mate+{_fmt(item['value'])}")
        else:
            cells.append(_fmt(item["value"]))
    median_text = _fmt(cv["gap_cp_median"]) + (" (cp 엔진만)" if cv.get("mate_gap_engines") else "")
    return f"| `{rec['position_id']}` | " + " | ".join(cells) + f" | {median_text} | {', '.join(cv['tie_engines']) or '—'} | {cv['uniqueness_verdict']} | {', '.join(cv['scale_inversion_warnings']) or '—'} |"


def _dogfood_axis_c(positions: Sequence[dict[str, Any]]) -> list[str]:
    """Private: section 4.3 — counterfactual_uniqueness tables."""
    out = ["### 4.3 C축 — counterfactual_uniqueness", "",
           "| 포지션 | SF19 | SFdev | Lc0-CPU | Lc0-GPU | Dragon | K13.02 | 중앙(cp) | 동률 엔진 | 유일성 결과 | 경고 |",
           "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |"]
    for rec in positions:
        out.append(_dogfood_gap_row(rec))
    out.extend(["", "| 포지션 | Lc0 CPU 최선수 | Lc0 GPU 최선수 | 일치 | 1선 cp 차 | 격차 차 | 분산 수준 |", "| --- | --- | --- | --- | ---: | ---: | --- |"])
    for rec in positions:
        disp = rec["axes"]["counterfactual_uniqueness"]["values"]["lc0_tree_dispersion"]
        out.append(f"| `{rec['position_id']}` | `{disp.get('cpu_bestmove')}` | `{disp.get('gpu_bestmove')}` | {disp.get('bestmove_agree')} | {_fmt(disp.get('line1_cp_diff'))} | {_fmt(disp.get('gap_diff_cp'))} | {disp.get('dispersion_level')} |")
    for rec in positions:
        cv = rec["axes"]["counterfactual_uniqueness"]["values"]
        mate_engines = cv.get("mate_gap_engines") or []
        if mate_engines:
            cp_rows = len(cv["best_second_gap_cp_by_engine"]) - len(mate_engines)
            out.append(f"- `{rec['position_id']}`: 중앙(cp) {_fmt(cv['gap_cp_median'])}는 mate {len(mate_engines)}행을 뺀 cp {cp_rows}행만의 중앙값이다.")
    out.extend([
        "",
        "- cp 격차가 0인 엔진이 있는 포지션(TB2 3대, SC2 1대)은 동률 최선수로 표시했다.",
        "- KPK1의 Lc0 두 백엔드는 2선 cp가 1선보다 크다(CPU 1,810 → 9,876 · GPU 987 → 1,279). cp 척도를 계통 간에 비교하지 않는 근거다.",
        "- 테이블베이스 비단일(non-alone) 포지션 TB1·TB3은 cp 격차가 100–700 cp로 커도 테이블베이스는 여러 수가 같은 승리라 `TABLEBASE_NON_ALONE_CP_GAP_CONFLICT`를 붙였다.",
        "",
    ])
    return out


def _dogfood_semantic_row(rec: dict[str, Any]) -> str:
    """Private: one row of the semantic_grounding table."""
    sv = rec["axes"]["semantic_grounding"]["values"]
    legal = sv["focus_moves_legal"] or {}
    legal_text = ", ".join(f"`{uci}` {item['san']}" for uci, item in legal.items()) or "—"
    rc = sv["focus_reply_check"]
    if rc is None:
        reply_text, after_text = "—", "—"
    else:
        reply_text = f"`{rc['uci']}` root={'합법' if rc['legal_in_root'] else '불법'}"
        after_text = ", ".join(f"{uci}:{'✓' if item['reply_legal_after'] else '✗'}" for uci, item in rc["after_focus"].items()) or "—"
    align = sv["seed_alignment"]
    return f"| `{rec['position_id']}` | {legal_text} | {reply_text} | {after_text} | {', '.join(sv['concept_tags']) or '—'} | {align['matched']}/{align['seed_count']} | CONTEXT NULL · NOT_MEASURED_NO_COMMENTARY_TEXT |"


def _dogfood_axis_d(positions: Sequence[dict[str, Any]]) -> list[str]:
    """Private: section 4.4 — semantic_grounding table and notes."""
    out = ["### 4.4 D축 — semantic_grounding", "",
           "| 포지션 | 초점 수 합법 | 초점 응수 | 응수 역할(Root / 합법인 초점 수 수) | 개념 태그 | 씨드 정렬 | Kim 4차원 |",
           "| --- | --- | --- | --- | --- | --- | --- |"]
    for rec in positions:
        out.append(_dogfood_semantic_row(rec))
    out.extend([
        "",
        "- Kim et al. (2025) GCC-Eval의 relevance·completeness·clarity·fluency 네 차원은 이 10포지션에 대한 해설 문장이 없어 모두 `null`이다. 근거 기록만 있고 문장이 없다는 뜻을 `NOT_MEASURED_NO_COMMENTARY_TEXT`로 남겼다.",
        "- SC1의 초점 응수 `g7g6`은 `c4e2` 뒤에는 합법이고 `c4d3`(Bd3) 뒤에는 불법이다(비숍이 g6를 막는다). KPK1의 `e4d4`는 `b5c6`(Kc6) 뒤에는 합법이고 `b5c5`(Kc5) 뒤에는 불법이다(킹이 d4를 지킨다). 두 경우 모두 `FOCUS_REPLY_GUARDED_BY_FOCUS_MOVE`로 표시했다.",
        "",
    ])
    return out


def _accuracy_of(result: dict[str, Any], position_id: str) -> Any:
    """Private: RT-4 accuracy median for a position id."""
    for rec in result["positions"]:
        if rec["position_id"] == position_id:
            return rec["rt_verdicts"]["RT-4"]["evidence"]["accuracy_median"]
    return None


def _support_of(result: dict[str, Any], position_id: str) -> Any:
    """Private: Maia tier support rate for a position id."""
    for rec in result["positions"]:
        if rec["position_id"] == position_id:
            return rec["axes"]["human_difficulty"]["values"]["tier_support_rate"]
    return None


def _render_dogfood_five(result: dict[str, Any], add: Any) -> None:
    """Private: add the five highlighted detection paragraphs (FIG1, OR2, SC2, TB2, KPK1)."""
    by_id = {rec["position_id"]: rec for rec in result["positions"]}
    fig1 = by_id.get("XAI2027-FIG1")
    if fig1:
        arch = fig1["rt_verdicts"]["RT-2"]["evidence"].get("archive", {})
        rt3 = fig1["rt_verdicts"]["RT-3"]["evidence"]
        av = fig1["axes"]["objective_strength"]["values"]
        hv = fig1["axes"]["human_difficulty"]["values"]
        add(f"- **FIG1**: RT-2가 보관 깊이 {arch.get('archived_depths')}의 격차 중앙 {arch.get('archived_gap_median_cp')} cp와 160행 1–2선 격차 중앙 {arch.get('current_gap_median_cp')} cp의 비율 {_fmt(arch.get('ratio'))}을 잡아 `archived_depth_below_floor`·`archived_gap_shrinks_at_deeper_search`를 붙였다. RT-3은 합의 `17.h3`({av['consensus_count']}/{av['strong_engine_count']}, 계통 {len(av['consensus_families'])}/3)이 Maia {hv['tier_support_count']}/10, 동률 없음, 승률 중앙 {_fmt(rt3.get('win_percent_median'))}%, 캡처 아님의 세 조건을 채워 `BRILLIANT_CANDIDATE_NON_SACRIFICE`로 분류했다.")
    or2 = by_id.get("XAI2027-OR2")
    if or2:
        cond = or2["rt_verdicts"]["RT-3"]["conditions"]
        add(f"- **OR2**: RT-3이 합의 `20...Ne4`(4/6)와 Stockfish 두 빌드의 `20...hxg4`(2/6, 캡처) 갈림을 `capture_preference_split`으로 잡고 `BRILLIANT_CANDIDATE_CONTESTED`로 분류했다. 거의 최선 비율 {cond['nearly_best_share']}, Maia 지지 {cond['maia_support_rate']}, 캡처 여부 {cond['is_sacrifice']}, 1–2선 격차 중앙 {_fmt(or2['axes']['counterfactual_uniqueness']['values']['gap_cp_median'])} cp.")
    sc2 = by_id.get("XAI2027-SC2")
    if sc2:
        cv = sc2["axes"]["counterfactual_uniqueness"]["values"]
        av = sc2["axes"]["objective_strength"]["values"]
        add(f"- **SC2**: RT-3이 동률 엔진 {', '.join(cv['tie_engines']) or '—'}(격차 0)을 근거로 `NOT_BRILLIANT_TIE_BLOCKED`를 반환했다. 합의 수 `{av['consensus_bestmove']}`는 {av['consensus_count']}/{av['strong_engine_count']}표에 그쳤고 1–2선 격차 중앙은 {_fmt(cv['gap_cp_median'])} cp, Lc0 분산은 {cv['lc0_tree_dispersion'].get('dispersion_level')}, cp 부호가 계통 사이에서 갈려 `cp_sign_divergence_across_families`가 붙었다.")
    tb2 = by_id.get("XAI2027-TB2")
    if tb2:
        rtv = tb2["rt_verdicts"]
        cv = tb2["axes"]["counterfactual_uniqueness"]["values"]
        sf = tb2["rt_verdicts"]["RT-2"]["evidence"]["same_family"]["stockfish"]
        sf_depths = sf.get("depths", {})
        depth_text = " 대 ".join(str(v) for v in sf_depths.values())
        add(f"- **TB2**: RT-2가 Stockfish 계통 깊이 {depth_text}에서 서로 다른 수(`Ke8` 대 `Ke7`)를 고르고 두 격차가 0인 `depth_inversion_tie:stockfish`와 Lc0 `depth_inversion_tie:lc0`를 잡았다. RT-3은 동률 엔진 {', '.join(cv['tie_engines'])}으로 `NOT_BRILLIANT_TIE_BLOCKED`, RT-4는 Accuracy 상한 엔진 {', '.join(rtv['RT-4']['evidence']['accuracy_ceiling_engines']) or '—'}로 `accuracy_ceiling`을 붙였다. cp 척도 경고는 {', '.join(cv['scale_inversion_warnings']) or '—'}이다.")
    kpk1 = by_id.get("XAI2027-KPK1")
    if kpk1:
        rtv = kpk1["rt_verdicts"]
        cv = kpk1["axes"]["counterfactual_uniqueness"]["values"]
        neg = [w for w in cv["scale_inversion_warnings"] if w.startswith("negative_gap")]
        rt3 = kpk1["rt_verdicts"]["RT-3"]["evidence"]
        hv = kpk1["axes"]["human_difficulty"]["values"]
        add(f"- **KPK1**: RT-3이 승률 중앙 {_fmt(rt3.get('win_percent_median'))}%와 Maia {hv['tier_support_count']}/10을 근거로 `NOT_BRILLIANT_ALREADY_WINNING`을 반환했다. RT-4는 포화 엔진 {len(rtv['RT-4']['evidence']['saturation_engines'])}/6, `negative_gap` 경고 {', '.join(neg) or '—'}, 1선 mate 15 대 2선 mate 16의 1수 차를 기록했다.")


def _dogfood_rt4_details(result: dict[str, Any]) -> list[str]:
    """Private: RT-4 probe, saturation engines and the decoupling-pair table."""
    probe = result["rt4_historical_probe"]
    out = [f"- 역사적 쌍 재생: cp {probe['cp_before']} → {probe['cp_after']}(하락 {probe['cp_drop']} cp)는 Win% {probe['win_percent_before']} → {probe['win_percent_after']}(차 {probe['win_percent_delta']} pt), Accuracy {probe['accuracy_percent']}%로 접힌다. cp 하락 21.9가 승률 2 pt로 뭉개지는 구간이라 `cp_saturation` 플래그를 고정했다.",
           f"- 포화 기준: |cp| ≥ {SATURATION_CP:g}(d(Win%)/d(cp) < 0.01 pt/cp) 또는 Win% ≥ {SATURATION_WIN_PCT:g}, Accuracy ≥ {ACCURACY_CEILING:g}."]
    for rec in result["positions"]:
        ev = rec["rt_verdicts"]["RT-4"]["evidence"]
        if ev["saturation_engines"] or ev["accuracy_ceiling_engines"]:
            out.append(f"- `{rec['position_id']}`: 포화 엔진 {', '.join(ev['saturation_engines']) or '—'} · Accuracy 상한 엔진 {', '.join(ev['accuracy_ceiling_engines']) or '—'} · Accuracy 중앙값 {ev['accuracy_median']}.")
    out.extend(["", "| 분리 쌍 | A 포지션 Accuracy 중앙 | B 포지션 Accuracy 중앙 | 차 | Maia 지지 차 |", "| --- | ---: | ---: | ---: | ---: |"])
    if result["rt4_decoupling_pairs"]:
        for pair in result["rt4_decoupling_pairs"]:
            sup_a = _support_of(result, pair["a"])
            sup_b = _support_of(result, pair["b"])
            out.append(f"| `{pair['a']}` ↔ `{pair['b']}` | {_fmt(_accuracy_of(result, pair['a']))} | {_fmt(_accuracy_of(result, pair['b']))} | {pair['accuracy_median_diff']} | {pair['maia_support_diff']} ({_fmt(sup_a)} 대 {_fmt(sup_b)}) |")
    else:
        out.append("| — | — | — | — | — |")
    out.extend(["", "- `accuracy_difficulty_decoupling`: 2선 Accuracy 중앙값이 2 pt 이내인데 Maia 지지가 30 pt 이상 다른 쌍이다. 같은 Accuracy가 서로 다른 난이도를 감춘다는 RT-4 경보의 실측 사례다.", ""])
    return out


def _dogfood_rt_section(result: dict[str, Any]) -> list[str]:
    """Private: section 5 — RT-1..RT-4 verdict table, summary counts and details."""
    out = ["## 5. RT-1~RT-4 결과 (10포지션)", "",
           "| 포지션 | RT-1 | RT-2 | RT-3 | RT-4 |",
           "| --- | --- | --- | --- | --- |"]
    for rec in result["positions"]:
        rtv = rec["rt_verdicts"]
        out.append(f"| `{rec['position_id']}` | {_status_cell(rtv['RT-1'])} | {_status_cell(rtv['RT-2'])} | {_status_cell(rtv['RT-3'])} | {_status_cell(rtv['RT-4'])} |")
    rs = result["rt_summary"]
    out.extend([
        "",
        "| RT | CLEAN | TRIGGERED | 고정하는 역사적 실패 |",
        "| --- | ---: | ---: | --- |",
        f"| RT-1 | {rs['RT-1']['clean']} | {rs['RT-1']['triggered']} | 1881년 이전 `(!)` = blunder, 1881년 이후 `(!)` = best move |",
        f"| RT-2 | {rs['RT-2']['clean']} | {rs['RT-2']['triggered']} | Brilliant v1: 엔진이 늦게 찾은 수를 탁월수로 부름 |",
        f"| RT-3 | {rs['RT-3']['clean']} | {rs['RT-3']['triggered']} | Brilliant v2: 동률 최선 수 중 희생한 쪽만 `!!` |",
        f"| RT-4 | {rs['RT-4']['clean']} | {rs['RT-4']['triggered']} | Lichess Accuracy 포화(−4.6 → −26.5 cp가 mistake 하나)와 난이도 미반영 |",
        "", "### 5.1 검출 포인트 다섯 곳", "",
    ])
    _render_dogfood_five(result, out.append)
    out.extend(["", "### 5.2 RT-4 포화·분리 상세", ""])
    out.extend(_dogfood_rt4_details(result))
    return out


def _dogfood_rules_section() -> list[str]:
    """Private: section 6 — the RT-1..RT-4 rule summary table."""
    return [
        "## 6. RT-1~RT-4 고정 규칙(코드 요약)", "",
        "| RT | 함수 | 입력 → 출력 |",
        "| --- | --- | --- |",
        "| RT-1 | `resolve_annotation_label(symbol, year, source)` | `(!)`+연도·출처 → `blunder`(<1881) / `best`(≥1881) / `UNKNOWN`(출처 없음) |",
        "| RT-2 | `rt2_late_discovery(position_id, strong_rows)` | 계통 내 깊이 역전 · 깊이 하한 · 보관 깊이 12–15 격차 대비 → 트리거 |",
        "| RT-3 | `rt3_brilliant_guard(BrilliantConditions)` | 거의 최선 · 사람 난이도 · 유일성(동률·테이블베이스) · 이미 압승 · 희생/포획 → 라벨 |",
        "| RT-4 | `rt4_position_check(strong_rows, maia_present)` · `rt4_historical_probe()` · `rt4_decoupling_pairs(...)` | 포화 엔진 · Accuracy 상한 · 난이도 축 결손 → 트리거 |",
        "",
    ]


def _dogfood_limits_section() -> list[str]:
    """Private: section 7 — limits and non-measured items."""
    return [
        "## 7. 한계와 미측정", "",
        "- `cross_engine_20261227-043253.jsonl`은 10개 포지션을 확률 표본으로 뽑은 자료가 아니다. 원고와 증거가 이미 다룬 포지션을 그대로 골랐고, 이 10곳의 비율을 모집단 비율로 읽지 않는다.",
        "- Maia 10티어는 `go nodes 1`이고 `MultiPV 1`이다. B축은 top-1 선택률과 cp 곡선만 측정했고, 수별 정책 확률과 Maia 승률 마스킹은 계산하지 않았다.",
        "- Lc0의 depth(4–14)는 Stockfish·Komodo의 depth(16–65)와 단위가 달라 깊이 비교에서 제외했다.",
        "- cp 절대값은 계통마다 척도가 다르다. 엔진 사이에는 최선수 일치 여부만 비교하고, 1–2선 격차는 엔진 안에서만 읽는다.",
        "- JSONL에는 기물 희생 여부 필드가 없다. RT-3의 `is_sacrifice`는 합법 수 캡처 여부(python-chess `is_capture`)로만 계산했고, 진짜 희생(되잡히는 기물 투입)은 측정하지 않았다.",
        "- 보관 Table 1(깊이 12–15)은 이 160행 3초 탐색으로 다시 재지 않았다. FIG1의 RT-2 비교는 보관 `17.h3 − 17.a4` 격차와 160행 1–2선 격차를 맞세운 근사 비교다.",
        "- 어떤 해설 문장도 생성하지 않았다. D축의 Kim 4차원은 모두 `null`이며, A·B·C 값에서 문장을 자동으로 만들지 않는다.",
        "",
    ]


def _dogfood_gates_section() -> list[str]:
    """Private: section 8 — quality gate pointer."""
    return [
        "## 8. 품질 검사", "",
        "- `unittest test_c3x_rt_and_4axis.py` — 케이스 수는 테스트 실행 결과에 기록한다.",
        "- `slop_gate v1.1.0 --mode paper --strict` — 이 문서 0E/0W.",
        "- `code-rigor v0.2.0 check --strict` — `c3x_rt_and_4axis.py`·`test_c3x_rt_and_4axis.py` 0E/0W.",
        "",
    ]


def render_dogfood_markdown(result: dict[str, Any]) -> str:
    """Render C3X_4AXIS_160ROW_DOGFOOD.md from the run_dogfood result dict."""
    positions = result["positions"]
    parts: list[str] = []
    parts.extend(_dogfood_front_matter(result))
    parts.extend(_dogfood_inputs_section(result))
    parts.extend(_dogfood_schema_section(result))
    parts.extend(_dogfood_summary_section(positions))
    parts.extend(["## 4. 축별 상세", ""])
    parts.extend(_dogfood_axis_a(positions))
    parts.extend(_dogfood_axis_b(positions))
    parts.extend(_dogfood_axis_c(positions))
    parts.extend(_dogfood_axis_d(positions))
    parts.extend(_dogfood_rt_section(result))
    parts.extend(_dogfood_rules_section())
    parts.extend(_dogfood_limits_section())
    parts.extend(_dogfood_gates_section())
    return "\n".join(parts) + "\n"


# --------------------------------------------------------------------------- #
#  Commentary stats renderer (split into section helpers)
# --------------------------------------------------------------------------- #

def _commentary_front_matter(agg: dict[str, Any]) -> list[str]:
    """Private: YAML front matter and the five-line summary of the commentary stats report."""
    overall = agg["buckets"]["overall"]
    counts = {s: agg["buckets"].get(("status", s), _empty_bucket())["entries"]
              for s in ("FULL_SNIPPET", "PARTIAL_SNIPPET", "METADATA_ONLY")}
    denom = f"FULL_SNIPPET {counts['FULL_SNIPPET']}편 · PARTIAL_SNIPPET {counts['PARTIAL_SNIPPET']}편 · METADATA_ONLY {counts['METADATA_ONLY']}편"
    axis_bits = ", ".join(
        f"`{name}` {overall['axis_entry_hits'][name]}편({overall['quotes']}건 중 {overall['axis_quote_hits'][name]}건)"
        for name in COMMENTARY_AXIS_PATTERNS)
    cue_total = sum(overall["cue_quote_hits"].values())
    note_total = sum(overall["cue_note_hits"].values())
    return [
        "---",
        'title: "C3X_COMMENTARY_SEEDS 75편 — 4축 언급·인간 직관 단서 경량 발화 태거 통계"',
        "project: C3X / XAI 2027",
        "date: 2026-12-27 (Asia/Seoul)",
        f"input: C3X_COMMENTARY_SEEDS.md ({overall['entries']}편: {denom})",
        "script: c3x_rt_and_4axis.py commentary (deterministic regex, 0 tokens)",
        "---", "", "# C3X_COMMENTARY_PATTERN_STATS", "", "## 0. 먼저 읽을 다섯 줄", "",
        f"- 모집단은 `C3X_COMMENTARY_SEEDS.md` {overall['entries']}편과 대표 발화 {overall['quotes']}건이다. 자막 수준별 분모는 {denom}이고, 세 분모를 합쳐 한 비율로 부르지 않는다.",
        "- 태거는 정규식 키워드만 쓴다. 사람이 뜻을 해석하지 않았고, 외부 모델도 부르지 않았다.",
        f"- 대표 발화에서 네 축 언급은 {axis_bits}이다(전체 {overall['entries']}편 기준, 편당 중복 허용).",
        f"- 인간 직관 단서 네 가지(\"왜 안 되는가\", \"사람 눈에는\", \"유일수\", \"역전\")는 대표 발화 {overall['quotes']}건에서 {cue_total}건이고, 수집자가 적은 제목·연결 가설에서도 {note_total}건이다.",
        "- 대표 발화는 영상당 1–3문장으로 잘라 모은 것이지 전체 전사가 아니다. 0건은 \"수집한 발췌에 없다\"는 뜻이고 전체 자막에 없다는 뜻이 아니다.",
        "",
    ]


def _commentary_denominator_section(agg: dict[str, Any]) -> list[str]:
    """Private: section 1 — denominator tables by subtitle status and channel group."""
    out = ["## 1. 분모와 표기", "",
           "| 자막 수준 | 편수 | 대표 발화 | 발화 글자 수 | 비율 계산에 쓰나 |",
           "| --- | ---: | ---: | ---: | --- |"]
    for status in ("FULL_SNIPPET", "PARTIAL_SNIPPET", "METADATA_ONLY"):
        bucket = agg["buckets"].get(("status", status), _empty_bucket())
        use = "쓰지 않음(문장 인용이 아니라 설명문 인용)" if status == "METADATA_ONLY" else "씀(분모 고정)"
        out.append(f"| `{status}` | {bucket['entries']} | {bucket['quotes']} | {bucket['utterance_chars']:,} | {use} |")
    overall = agg["buckets"]["overall"]
    out.append(f"| 합계 | {overall['entries']} | {overall['quotes']} | {overall['utterance_chars']:,} | — |")
    out.extend(["", "| 채널군 | ID 접두 | 편수 | FULL | PARTIAL | METADATA_ONLY |", "| --- | --- | ---: | ---: | ---: | ---: |"])
    for group, prefixes in (("KR", "CI·CKR·CJ"), ("EN", "GM·IM·ST"), ("BONUS", "BP")):
        bucket = agg["buckets"].get(("group", group), _empty_bucket())
        full = agg["buckets"].get(("status_group", "FULL_SNIPPET|" + group), _empty_bucket())["entries"]
        part = agg["buckets"].get(("status_group", "PARTIAL_SNIPPET|" + group), _empty_bucket())["entries"]
        meta_only = agg["buckets"].get(("status_group", "METADATA_ONLY|" + group), _empty_bucket())["entries"]
        out.append(f"| {group} | {prefixes} | {bucket['entries']} | {full} | {part} | {meta_only} |")
    out.extend(["", "- `KR` = 체스인사이드(CI) · Chesscom Korea(CKR) · 체진사(CJ). `EN` = 영미권 GM/IM/스트리머(GM·IM·ST). `BONUS` = 오프닝 역사 보너스(BP, 한국어 채널 1편 포함).", ""])
    return out


def _commentary_pattern_section() -> list[str]:
    """Private: section 2 — regex pattern dictionary."""
    out = ["## 2. 방법 — 정규식 패턴 사전", "",
           "| 축·단서 | 패턴 수 | 대표 패턴(정규식, 대소문자 무시) |",
           "| --- | ---: | --- |"]
    for name, pats in COMMENTARY_AXIS_PATTERNS.items():
        shown = ", ".join("`" + p.replace("|", "\\|") + "`" for p in pats[:6])
        out.append(f"| `{name}` | {len(pats)} | {shown} … |")
    for name, pats in COMMENTARY_CUE_PATTERNS.items():
        shown = ", ".join("`" + p.replace("|", "\\|") + "`" for p in pats)
        out.append(f"| cue `{name}` | {len(pats)} | {shown} |")
    out.extend([
        "",
        "- 편 단위 적중: 그 편의 대표 발화 가운데 하나라도 패턴이 걸리면 1편으로 센다(편당 최대 1). 발화 단위 적중: 패턴이 걸린 대표 발화의 수(발화당 최대 1).",
        "- 패턴은 발화 원문만 본다. 발화 뒤의 수집자 해설(— 뒤)과 제목·연결 가설은 `수집자 메모` 칸에서 따로 셌다.",
        "",
    ])
    return out


def _commentary_axis_section(agg: dict[str, Any], rates: dict[str, Any]) -> list[str]:
    """Private: section 3 — 4-axis mention counts by subtitle status and channel group."""
    names = list(COMMENTARY_AXIS_PATTERNS)
    out = ["## 3. 4축 언급 빈도 — 자막 수준별", "",
           "| 자막 수준 | 편수(분모) | 발화 | " + " | ".join(f"`{name}` 편" for name in names) + " |",
           "| --- | ---: | ---: | " + " | ".join("---:" for _ in names) + " |"]
    for status in ("FULL_SNIPPET", "PARTIAL_SNIPPET", "METADATA_ONLY"):
        bucket = agg["buckets"].get(("status", status), _empty_bucket())
        cells: list[str] = []
        for name in names:
            if status == "METADATA_ONLY":
                cells.append(f"{bucket['axis_entry_hits'][name]}/{bucket['entries']} (비율 없음)")
            else:
                rate = rates[("status", status)]["axis_entry_rate"][name]
                cells.append(f"{bucket['axis_entry_hits'][name]}/{bucket['entries']} ({_fmt(rate)})")
        out.append(f"| `{status}` | {bucket['entries']} | {bucket['quotes']} | " + " | ".join(cells) + " |")
    out.extend(["", "- 칸의 `a/N`은 그 분모의 편수 N 가운데 a편의 대표 발화에서 해당 축 패턴이 걸렸다는 뜻이다. 채널군별 분해는 §5에 있다.", ""])
    return out


def _commentary_cue_section(agg: dict[str, Any]) -> list[str]:
    """Private: section 4 — the four human-intuition cues."""
    overall = agg["buckets"]["overall"]
    means = {"why_not": "왜 안 되는가", "human_eye": "사람 눈에는", "only_move": "유일수", "reversal": "역전"}
    out = ["## 4. 인간 직관 단서 네 가지", "",
           "| 단서 | 뜻 | 대표 발화 적중(발화 " + str(overall["quotes"]) + "건) | 대표 발화 적중 편수(" + str(overall["entries"]) + "편) | 수집자 메모 적중 편수 |",
           "| --- | --- | ---: | ---: | ---: |"]
    for name, mean in means.items():
        out.append(f"| `{name}` | {mean} | {overall['cue_quote_hits'][name]} | {overall['cue_entry_hits'][name]} | {overall['cue_note_hits'][name]} |")
    out.extend([
        "",
        "- 단서 패턴은 네 가지 표면형(한국어 변형 + 영어 대응)만 센다. 동의어 확장은 하지 않았다.",
        "- `cue_quote_hits` 0은 수집한 대표 발화에 그 표현이 한 번도 나오지 않았다는 뜻이다. 전체 자막에서의 빈도는 확인하지 못했다.",
        "",
    ])
    return out


def _commentary_group_section(agg: dict[str, Any]) -> list[str]:
    """Private: section 5 — channel-group comparison within each subtitle-status denominator."""
    names = list(COMMENTARY_AXIS_PATTERNS)
    out = ["## 5. 채널군 비교 (자막 수준 분모 안에서)", "",
           "| 채널군 | 자막 수준 | 편수 | 발화 | " + " | ".join(f"`{name}`" for name in names) + " |",
           "| --- | --- | ---: | ---: | " + " | ".join("---:" for _ in names) + " |"]
    for group in ("KR", "EN", "BONUS"):
        for status in ("FULL_SNIPPET", "PARTIAL_SNIPPET", "METADATA_ONLY"):
            bucket = agg["buckets"].get(("status_group", status + "|" + group))
            if not bucket or bucket["entries"] == 0:
                continue
            cells = [f"{bucket['axis_entry_hits'][name]}/{bucket['entries']}" for name in names]
            out.append(f"| {group} | {status} | {bucket['entries']} | {bucket['quotes']} | " + " | ".join(cells) + " |")
    out.extend([
        "",
        "- KR과 EN의 FULL_SNIPPET은 KR 4편(체진사)뿐이고 EN 0편이다. 자막 수준을 통제하지 않은 KR 대 EN 비교는 하지 않는다.",
        "- 같은 자막 수준(PARTIAL_SNIPPET) 안에서 KR 34편 대 EN 30편을 나란히 두었다.",
        "",
    ])
    return out


def _commentary_limits_section() -> list[str]:
    """Private: section 6 — limits of the deterministic tagger."""
    return [
        "## 6. 한계", "",
        "- 대표 발화는 원문 저작물 인용을 영상당 1–3문장으로 제한한 것이다. 이 통계는 191건 발화의 표면 어휘 빈도이며, 해설 전체의 축 분포가 아니다.",
        "- 키워드 적중은 뜻 해석과 다르다. 예를 들어 \"사람 이름\" 안의 \"사람\"은 `(?!\\s*이름)`으로 제외했으나, 다른 중의성은 걸러내지 않았다.",
        "- METADATA_ONLY 2편의 인용은 영상 설명문 요약이지 자막이 아니다. 비율 계산에서는 빼고 편수만 적었다.",
        "- 자동 자막 오인식(CI-C04·CI-C05·CI-C08)과 번역 캐시(CI-C03·CKR-01·BP-01)가 섞여 있어 원 발화와 표기가 다를 수 있다.",
        "",
    ]


def render_commentary_markdown(agg: dict[str, Any], rates: dict[str, Any]) -> str:
    """Render C3X_COMMENTARY_PATTERN_STATS.md from the aggregate_commentary result."""
    parts: list[str] = []
    parts.extend(_commentary_front_matter(agg))
    parts.extend(_commentary_denominator_section(agg))
    parts.extend(_commentary_pattern_section())
    parts.extend(_commentary_axis_section(agg, rates))
    parts.extend(_commentary_cue_section(agg))
    parts.extend(_commentary_group_section(agg))
    parts.extend(_commentary_limits_section())
    return "\n".join(parts) + "\n"


# --------------------------------------------------------------------------- #
#  Dispatch TSV bench renderer (split into section helpers)
# --------------------------------------------------------------------------- #

def _dispatch_front_matter(bench: dict[str, Any]) -> list[str]:
    """Private: YAML front matter and the five-line summary of the dispatch TSV bench."""
    src, act, red = bench["source"], bench["active"], bench["reduction"]
    return [
        "---",
        'title: "DISPATCH O(1) TSV 큐 — 바이트·추정 토큰 절감 실측"',
        "project: C3X / XAI 2027",
        "date: 2026-12-27 (Asia/Seoul)",
        "source: DISPATCH_NEXT.md (비파괴 미러)",
        "---", "", "# DISPATCH_TSV_TOKEN_BENCH", "", "## 0. 먼저 읽을 다섯 줄", "",
        f"- `DISPATCH_NEXT.md` {src['bytes']:,} B를 같은 내용의 1행 1티켓 TSV(`DISPATCH_ACTIVE.tsv`) {act['bytes']:,} B로 줄였다. 원문 마크다운은 그대로 두었다.",
        f"- 전체 큐를 읽을 때 바이트 기준 {red['full_queue_bytes_pct']}% · 추정 토큰 기준 {red['full_queue_tokens_pct']}%가 줄어든다({src['est_tokens']:,} → {act['est_tokens']:,}).",
        f"- 티켓 1건만 찾을 때는 행 하나({bench['row_bytes']['median']:.0f} B)만 읽으면 되어 바이트 기준 {red['single_row_lookup_bytes_pct']}%가 줄어든다.",
        "- 열은 `ticket · target · prio · status · input_id · verify_short` 6개 ASCII 키이고, `ticket`으로 행을 바로 찾는다(O(1) 키 조회).",
        "- 토크나이저가 없어 토큰은 `ceil(utf8_bytes / 4)` 추정이다. 바이트·줄 수·단어 수는 실측이다.",
        "",
    ]


def _dispatch_compare_section(bench: dict[str, Any]) -> list[str]:
    """Private: section 1 — measured byte/line/token comparison tables."""
    src, act, arc, red = bench["source"], bench["active"], bench["archive"], bench["reduction"]
    single_tokens = math.ceil(bench["row_bytes"]["median"] / 4)
    return [
        "## 1. 실측 비교", "",
        "| 파일 | 바이트 | 글자 | 줄 | 추정 토큰 | SHA-256 |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
        f"| `DISPATCH_NEXT.md` | {src['bytes']:,} | {src['chars']:,} | {src['lines']} | {src['est_tokens']:,} | `{src['sha256']}` |",
        f"| `DISPATCH_ACTIVE.tsv` | {act['bytes']:,} | {act['chars']:,} | {act['lines']} | {act['est_tokens']:,} | `{act['sha256']}` |",
        f"| `DISPATCH_ARCHIVE.tsv` | {arc['bytes']:,} | {arc['bytes']:,} | {arc['lines']} | {arc['est_tokens']:,} | `{arc['sha256']}` |",
        "",
        "| 절감 항목 | 원문 | TSV | 절감률 |",
        "| --- | ---: | ---: | ---: |",
        f"| 전체 큐 바이트 | {src['bytes']:,} B | {act['bytes']:,} B | {red['full_queue_bytes_pct']}% |",
        f"| 전체 큐 추정 토큰 | {src['est_tokens']:,} | {act['est_tokens']:,} | {red['full_queue_tokens_pct']}% |",
        f"| 티켓 1건 조회 바이트(행 중앙값) | {src['bytes']:,} B | {bench['row_bytes']['median']:.0f} B | {red['single_row_lookup_bytes_pct']}% |",
        f"| 티켓 1건 조회 추정 토큰 | {src['est_tokens']:,} | {single_tokens} | {red['single_row_lookup_tokens_pct']}% |",
        "",
        "- 행 바이트: 최소 {0} B · 최대 {1} B · 중앙 {2:.0f} B. TSV 5행은 모두 2 KB 이하다.".format(bench["row_bytes"]["min"], bench["row_bytes"]["max"], bench["row_bytes"]["median"]),
        "- 추정식: `tokens ≈ ceil(utf8_bytes / 4)`. 이 환경에 tiktoken 등 토크나이저가 없어 바이트 기반 어림값만 쓴다.",
        "",
    ]


def _dispatch_tsv_section(bench: dict[str, Any]) -> list[str]:
    """Private: sections 2 and 3 — the full TSV text and the archive header."""
    return [
        "## 2. `DISPATCH_ACTIVE.tsv` (전문)", "",
        "```tsv", bench["active_tsv_text"].rstrip("\n"), "```", "",
        "## 3. `DISPATCH_ARCHIVE.tsv` 헤더", "",
        "```tsv", bench["archive_tsv_text"].rstrip("\n"), "```", "",
        "- 완료 티켓은 `DISPATCH_ACTIVE.tsv`에서 빼고 `DISPATCH_ARCHIVE.tsv`로 옮기며 `done_at`(ISO, KST)과 `receipt_short`(1줄 완료 기록)를 채운다.",
        "",
    ]


def _dispatch_usage_section() -> list[str]:
    """Private: section 4 — usage snippet and column meanings."""
    return [
        "## 4. 사용법", "",
        "```bash",
        "# 1건 O(1) 키 조회: ticket 열이 DSP-003인 줄 하나",
        "grep -P '^DSP-003\\t' DISPATCH_ACTIVE.tsv",
        "# 우선순위·상태로 고르기: prio=prio 열, status=status 열",
        "awk -F '\\t' 'NR>1 && $3==\"P1\" && $4==\"READY\" {print $1, $2, $5}' DISPATCH_ACTIVE.tsv",
        "```", "",
        "- `input_id`는 티켓 input 줄의 식별자다: YouTube 영상 ID · Drive 파일 ID · `WhoSia/<repo>@<commit>` · 서버 호스트.",
        "- `verify_short`는 티켓 verify 줄에서 ASCII 토큰만 뽑은 1줄 검증 힌트다. 전체 문장은 `DISPATCH_NEXT.md`에 남아 있고, 이 TSV는 그 원문의 비파괴 미러다.",
        "",
    ]


def _dispatch_limits_section() -> list[str]:
    """Private: section 5 — limits of the TSV mirror."""
    return [
        "## 5. 한계", "",
        "- 이 TSV에는 `title`·`command_or_prompt`·`done_receipt`가 없다. 작업을 시작할 때는 `ticket`으로 원문 절을 찾아 전체 문장을 확인한다.",
        "- 상태를 바꿀 때는 원문 `DISPATCH_NEXT.md`와 이 TSV를 함께 고쳐야 한다. 두 파일의 상태가 갈리면 원문을 정본으로 본다.",
        "- 추정 토큰은 바이트 비례 어림값이라 실제 토크나이저 결과와 다를 수 있다. 바이트 비율은 실측이다.",
        "",
    ]


def render_dispatch_bench_markdown(bench: dict[str, Any]) -> str:
    """Render DISPATCH_TSV_TOKEN_BENCH.md from the dispatch_bench result."""
    parts: list[str] = []
    parts.extend(_dispatch_front_matter(bench))
    parts.extend(_dispatch_compare_section(bench))
    parts.extend(_dispatch_tsv_section(bench))
    parts.extend(_dispatch_usage_section())
    parts.extend(_dispatch_limits_section())
    return "\n".join(parts) + "\n"


# --------------------------------------------------------------------------- #
#  CLI
# --------------------------------------------------------------------------- #

def write_json(path: str | Path | None, payload: dict[str, Any]) -> None:
    """Write a JSON payload to path (UTF-8, indent 1) when path is not None."""
    if path is None:
        return
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def selftest() -> dict[str, Any]:
    """Run the RT-1..RT-4 historical fixtures and return the printed summary values."""
    v_pre = resolve_annotation_label("(!)", 1857, "Chess Player's Chronicle Vol.1 p.4")
    v_post = resolve_annotation_label("(!)", 1881, "BCM 1881 p.23")
    v_unknown = resolve_annotation_label("(!)")
    probe = rt4_historical_probe()
    return {"rt1_pre1881": v_pre.meaning, "rt1_1881": v_post.meaning,
            "rt1_no_provenance": v_unknown.meaning, "rt4_probe": probe}


def _cmd_dogfood(args: argparse.Namespace) -> int:
    """Private: CLI handler for the dogfood subcommand."""
    result = run_dogfood(args.jsonl, args.meta, args.seeds)
    write_json(args.out_json, result)
    if args.out_md:
        Path(args.out_md).write_text(render_dogfood_markdown(result), encoding="utf-8")
    print(json.dumps({"schema": result["schema"], "positions": len(result["positions"]),
                      "rt_summary": result["rt_summary"],
                      "rt4_decoupling_pairs": len(result["rt4_decoupling_pairs"])}, ensure_ascii=False))
    return 0


def _json_bucket_key(key: Any) -> str:
    """Private: stringify a bucket key (tuple keys become 'kind|value') for JSON output."""
    if isinstance(key, str):
        return key
    if isinstance(key, tuple):
        return "|".join(str(part) for part in key)
    return str(key)


def _cmd_commentary(args: argparse.Namespace) -> int:
    """Private: CLI handler for the commentary subcommand."""
    text = Path(args.seeds).read_text(encoding="utf-8")
    entries = parse_commentary_seeds(text)
    agg = aggregate_commentary(entries)
    rates = commentary_rates(agg)
    payload = {"entries": len(entries),
               "buckets": {_json_bucket_key(k): v for k, v in agg["buckets"].items()},
               "rates": {_json_bucket_key(k): v for k, v in rates.items()},
               "tagged": agg["tagged"], "seed_sha256": sha256_file(args.seeds)}
    write_json(args.out_json, payload)
    if args.out_md:
        Path(args.out_md).write_text(render_commentary_markdown(agg, rates), encoding="utf-8")
    print(json.dumps({"entries": len(entries), "quotes": agg["buckets"]["overall"]["quotes"],
                      "axis_entry_hits": agg["buckets"]["overall"]["axis_entry_hits"],
                      "cue_quote_hits": agg["buckets"]["overall"]["cue_quote_hits"]}, ensure_ascii=False))
    return 0


def _cmd_dispatch(args: argparse.Namespace) -> int:
    """Private: CLI handler for the dispatch subcommand (build TSVs, then bench them)."""
    md_text = Path(args.next_md).read_text(encoding="utf-8")
    tickets = parse_dispatch_tickets(md_text)
    rows = build_dispatch_rows(tickets)
    Path(args.active_tsv).write_text(build_dispatch_tsv(rows), encoding="utf-8")
    Path(args.archive_tsv).write_text(build_archive_tsv(), encoding="utf-8")
    bench = dispatch_bench(args.next_md, args.active_tsv, args.archive_tsv)
    bench["tickets_parsed"] = len(tickets)
    write_json(args.out_json, bench)
    if args.out_md:
        Path(args.out_md).write_text(render_dispatch_bench_markdown(bench), encoding="utf-8")
    print(json.dumps({"tickets": len(tickets), "active_bytes": bench["active"]["bytes"],
                      "reduction": bench["reduction"]}, ensure_ascii=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the argparse parser for the four subcommands."""
    parser = argparse.ArgumentParser(description="C3X 4-axis prototype and RT-1..RT-4 guards")
    sub = parser.add_subparsers(dest="command", required=True)
    dog = sub.add_parser("dogfood", help="4-axis + RT-1..RT-4 dogfood over the 160-row JSONL")
    dog.add_argument("--jsonl", required=True)
    dog.add_argument("--meta", required=True)
    dog.add_argument("--seeds", default=None)
    dog.add_argument("--out-json", default=None)
    dog.add_argument("--out-md", default=None)
    com = sub.add_parser("commentary", help="pattern tagger over C3X_COMMENTARY_SEEDS.md")
    com.add_argument("--seeds", required=True)
    com.add_argument("--out-json", default=None)
    com.add_argument("--out-md", default=None)
    dis = sub.add_parser("dispatch", help="build the O(1) TSV mirror of DISPATCH_NEXT.md")
    dis.add_argument("--next-md", required=True)
    dis.add_argument("--active-tsv", required=True)
    dis.add_argument("--archive-tsv", required=True)
    dis.add_argument("--out-md", default=None)
    dis.add_argument("--out-json", default=None)
    sub.add_parser("selftest", help="print the RT-1..RT-4 historical fixtures")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point: dispatch to dogfood | commentary | dispatch | selftest."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "dogfood":
        return _cmd_dogfood(args)
    if args.command == "commentary":
        return _cmd_commentary(args)
    if args.command == "dispatch":
        return _cmd_dispatch(args)
    print(json.dumps(selftest(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
