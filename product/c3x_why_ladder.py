"""Topic-pinned six-tier explanation ladder (clean-room C3X state object).

This is an explanation ORDER scaffold only. It is deliberately separated from
C3X's evidence-grade authority (R25): walking down all six tiers does NOT
raise the evidence level, and no function here changes ``r25_level`` except
the explicit R25-owned setter. Every step reports ``tier_is_evidence_level``
as ``False`` and echoes the unchanged ``evidence_grade``.

State is a plain JSON-serialisable dict (``c3x-why-ladder-v1``):
  root_topic       pinned topic id; the ladder never drifts to another topic
  focus_move       optional move the ladder is about (UCI/SAN string)
  explained_tiers  monotone prefix of TIER_ORDER (no tier is explained twice)
  why_exhausted    True once all six tiers are explained
  next_tier        the next unexplored tier, or None when exhausted
  suggested_next   when exhausted, a suggestion to switch to another topic
  why_streak       number of tiers already explained
  r25_level        evidence grade recorded separately (never inferred from tier)
  check_deferred   True when the side to move is in check; Tier 1 is then
                   interpreted as check evasion (tier1_mode="check_evasion")

Deterministic and stateless: every function validates its input and returns
new state dicts; the input is never mutated.
"""
from __future__ import annotations

import copy

SCHEMA = "c3x-why-ladder-v1"
LADDER_VERSION = "0.1.0"

TIER_ORDER = (
    "DIRECT_CAUSAL",
    "COUNTERFACTUAL_PROOF",
    "BOARD_GEOMETRY",
    "MASTER_PRINCIPLE",
    "CORE_MECHANICS_MATH",
    "FIRST_PRINCIPLES_CCT",
)
TIERS = TIER_ORDER

TIER_DESCRIPTIONS = {
    "DIRECT_CAUSAL": "즉시 효과(체크·캡처·위협·기물 변화)의 재계산 — 인과 증명이 아니다",
    "COUNTERFACTUAL_PROOF": "해당 수를 금지하거나 대안 수와 비교한 재검색 근거 — R25 수준 4 요건은 별도",
    "BOARD_GEOMETRY": "칸·핀·파일·대각선·수비자 수 같은 법적 보드 기하 사실",
    "MASTER_PRINCIPLE": "일반 원칙(문헌 인용이 없으면 경험칙으로 표기)",
    "CORE_MECHANICS_MATH": "기물 가치·교환·승률·메이트 수 계산",
    "FIRST_PRINCIPLES_CCT": "체크·캡처·위협 우선 규칙으로 정리하고 더 보기를 안내",
}

TOPICS = (
    "MAIN_PLAN", "BETTER_SIDE", "THREATS", "TRADES", "KING_SAFETY",
    "TARGETS_OUTPOSTS", "PAWN_BREAKS", "WORST_PIECE", "ENDGAME",
    "MY_LAST_MOVE", "THEIR_LAST_MOVE", "ALTERNATIVE_MOVE", "MAIN_LINE",
)

TOPIC_LABELS = {
    "MAIN_PLAN": "메인 플랜",
    "BETTER_SIDE": "누가 더 유리한가",
    "THREATS": "위협",
    "TRADES": "교환",
    "KING_SAFETY": "킹 안전",
    "TARGETS_OUTPOSTS": "타깃·전초기지",
    "PAWN_BREAKS": "폰 브레이크",
    "WORST_PIECE": "가장 안 좋은 기물",
    "ENDGAME": "엔드게임",
    "MY_LAST_MOVE": "내가 둔 수",
    "THEIR_LAST_MOVE": "상대가 둔 수",
    "ALTERNATIVE_MOVE": "다른 후보수",
    "MAIN_LINE": "주 변화",
}

# When every tier of a topic is explained, suggest switching to another axis.
SUGGESTED_NEXT = {
    "MAIN_PLAN": {"suggested_topic": "PAWN_BREAKS", "text": "폰 브레이크나 구조를 이어서 볼까요?"},
    "BETTER_SIDE": {"suggested_topic": "MAIN_PLAN", "text": "메인 플랜을 이어서 볼까요?"},
    "THREATS": {"suggested_topic": "KING_SAFETY", "text": "킹 안전을 이어서 볼까요?"},
    "TRADES": {"suggested_topic": "TARGETS_OUTPOSTS", "text": "타깃·전초기지를 이어서 볼까요?"},
    "KING_SAFETY": {"suggested_topic": "THREATS", "text": "위협을 이어서 볼까요?"},
    "TARGETS_OUTPOSTS": {"suggested_topic": "PAWN_BREAKS", "text": "폰 브레이크를 이어서 볼까요?"},
    "PAWN_BREAKS": {"suggested_topic": "MAIN_PLAN", "text": "메인 플랜을 이어서 볼까요?"},
    "WORST_PIECE": {"suggested_topic": "MAIN_PLAN", "text": "메인 플랜을 이어서 볼까요?"},
    "ENDGAME": {"suggested_topic": "KING_SAFETY", "text": "킹 안전을 이어서 볼까요?"},
    "MY_LAST_MOVE": {"suggested_topic": "MAIN_PLAN", "text": "메인 플랜을 이어서 볼까요?"},
    "THEIR_LAST_MOVE": {"suggested_topic": "MAIN_PLAN", "text": "메인 플랜을 이어서 볼까요?"},
    "ALTERNATIVE_MOVE": {"suggested_topic": "MAIN_PLAN", "text": "메인 플랜을 이어서 볼까요?"},
    "MAIN_LINE": {"suggested_topic": "MAIN_PLAN", "text": "메인 플랜을 이어서 볼까요?"},
}

# R25 evidence-grade ladder (the ONLY evidence-grade authority). A why-ladder
# tier is an explanation order and must never be read as a level here.
R25_EVIDENCE_LEVELS = (
    "NATIVE_SEARCH_OBSERVATION",
    "LEGAL_VARIATION",
    "INDEPENDENT_JUDGE",
    "C3X_CAUSAL_CONTRAST",
    "PLAN_TRANSPORT",
    "HUMAN_UTILITY",
)
EVIDENCE_GRADE_AUTHORITY = "R25"
LADDER_IS_EVIDENCE_LEVEL = False
SEPARATION_NOTE = ("why_ladder tiers are explanation order only; evidence grade is set solely by R25 "
                   "and is never changed by advancing the ladder")

DIRECT_CAUSAL = "DIRECT_CAUSAL"
TIER1_MODE_DIRECT = "direct_causal"
TIER1_MODE_CHECK_EVASION = "check_evasion"


def _require(ok, msg):
    if not ok:
        raise ValueError(msg)


def new_state(topic, *, focus_move=None, r25_level=None, check_deferred=False):
    """Create an empty ladder state pinned to ``topic``."""
    _require(isinstance(topic, str) and topic in TOPICS, "WHY_LADDER_UNKNOWN_TOPIC")
    _require(r25_level is None or (isinstance(r25_level, str) and r25_level in R25_EVIDENCE_LEVELS),
             "WHY_LADDER_UNKNOWN_R25_LEVEL")
    _require(focus_move is None or isinstance(focus_move, str), "WHY_LADDER_FOCUS_MOVE_TYPE")
    return {
        "schema": SCHEMA,
        "ladder_version": LADDER_VERSION,
        "root_topic": topic,
        "focus_move": focus_move,
        "explained_tiers": [],
        "why_exhausted": False,
        "next_tier": TIER_ORDER[0],
        "suggested_next": None,
        "why_streak": 0,
        "check_deferred": bool(check_deferred),
        "r25_level": r25_level,
        "tier_is_evidence_level": LADDER_IS_EVIDENCE_LEVEL,
        "evidence_grade_authority": EVIDENCE_GRADE_AUTHORITY,
    }


def validate_state(state):
    """Raise ValueError on a malformed state; return True when valid."""
    _require(isinstance(state, dict), "WHY_LADDER_STATE_TYPE")
    _require(state.get("schema") == SCHEMA, "WHY_LADDER_SCHEMA")
    _require(state.get("root_topic") in TOPICS, "WHY_LADDER_UNKNOWN_TOPIC")
    explained = state.get("explained_tiers")
    _require(isinstance(explained, list), "WHY_LADDER_EXPLAINED_TYPE")
    _require(all(isinstance(t, str) and t in TIER_ORDER for t in explained),
             "WHY_LADDER_UNKNOWN_TIER")
    _require(len(set(explained)) == len(explained), "WHY_LADDER_TIER_REPEATED")
    _require(explained == list(TIER_ORDER[:len(explained)]), "WHY_LADDER_NON_MONOTONE")
    streak = state.get("why_streak")
    _require(type(streak) is int and streak == len(explained), "WHY_LADDER_STREAK_MISMATCH")
    exhausted = state.get("why_exhausted")
    _require(type(exhausted) is bool, "WHY_LADDER_EXHAUSTED_TYPE")
    _require(exhausted == (len(explained) == len(TIER_ORDER)), "WHY_LADDER_EXHAUSTED_MISMATCH")
    expected_next = TIER_ORDER[len(explained)] if len(explained) < len(TIER_ORDER) else None
    _require(state.get("next_tier") == expected_next, "WHY_LADDER_NEXT_TIER_MISMATCH")
    if exhausted:
        _require(isinstance(state.get("suggested_next"), dict) and
                 state["suggested_next"].get("suggested_topic") in TOPICS,
                 "WHY_LADDER_SUGGESTED_NEXT_MISSING")
    else:
        _require(state.get("suggested_next") is None, "WHY_LADDER_PREMATURE_SUGGESTION")
    level = state.get("r25_level")
    _require(level is None or (isinstance(level, str) and level in R25_EVIDENCE_LEVELS),
             "WHY_LADDER_UNKNOWN_R25_LEVEL")
    _require(state.get("tier_is_evidence_level") is False, "WHY_LADDER_TIER_LEVEL_CONFUSION")
    _require(type(state.get("check_deferred")) is bool, "WHY_LADDER_CHECK_FLAG_TYPE")
    return True


def assert_topic(state, topic):
    """Reject any attempt to move the ladder to a different topic."""
    validate_state(state)
    if topic != state["root_topic"]:
        raise ValueError("WHY_LADDER_TOPIC_PINNED")
    return True


def next_step(state):
    """Return the next explanation step (pure; does not change state)."""
    validate_state(state)
    topic = state["root_topic"]
    explained = state["explained_tiers"]
    if state["why_exhausted"]:
        return {
            "tier": None,
            "topic": topic,
            "why_exhausted": True,
            "tier1_mode": None,
            "suggested_next": copy.deepcopy(SUGGESTED_NEXT[topic]),
            "evidence_grade": state["r25_level"],
            "tier_is_evidence_level": False,
        }
    tier = TIER_ORDER[len(explained)]
    mode = None
    if tier == DIRECT_CAUSAL:
        mode = TIER1_MODE_CHECK_EVASION if state["check_deferred"] else TIER1_MODE_DIRECT
    return {
        "tier": tier,
        "topic": topic,
        "why_exhausted": False,
        "tier1_mode": mode,
        "suggested_next": None,
        "evidence_grade": state["r25_level"],
        "tier_is_evidence_level": False,
    }


def advance(state, *, explanation=None, checked_predicates=None):
    """Consume the next tier and return a new state (input unchanged).

    Once all six tiers are explained the state is idempotent: further calls
    keep ``why_exhausted`` True and return the suggested-next axis.
    """
    validate_state(state)
    step = next_step(state)
    out = copy.deepcopy(state)
    if step["tier"] is None:
        out["last_step"] = {
            "tier": None, "topic": step["topic"], "tier1_mode": None,
            "explanation": explanation, "checked_predicates": list(checked_predicates or []),
            "evidence_grade": step["evidence_grade"], "tier_is_evidence_level": False,
            "suggested_next": step["suggested_next"],
        }
        return out
    tier = step["tier"]
    explained = list(state["explained_tiers"]) + [tier]
    out["explained_tiers"] = explained
    out["why_streak"] = len(explained)
    out["next_tier"] = TIER_ORDER[len(explained)] if len(explained) < len(TIER_ORDER) else None
    out["why_exhausted"] = len(explained) == len(TIER_ORDER)
    out["suggested_next"] = copy.deepcopy(SUGGESTED_NEXT[state["root_topic"]]) if out["why_exhausted"] else None
    out["last_step"] = {
        "tier": tier, "topic": state["root_topic"], "tier1_mode": step["tier1_mode"],
        "explanation": explanation, "checked_predicates": list(checked_predicates or []),
        "evidence_grade": step["evidence_grade"], "tier_is_evidence_level": False,
        "suggested_next": copy.deepcopy(out["suggested_next"]),
    }
    # r25_level is deliberately untouched: R25 alone sets the evidence grade.
    return out


def set_check_deferred(state, check_deferred):
    """Copy state with the check flag changed (affects Tier 1 wording only)."""
    validate_state(state)
    out = copy.deepcopy(state)
    out["check_deferred"] = bool(check_deferred)
    return out


def set_evidence_level(state, r25_level):
    """R25-owned setter: record an evidence grade without changing the tier."""
    validate_state(state)
    _require(r25_level is None or (isinstance(r25_level, str) and r25_level in R25_EVIDENCE_LEVELS),
             "WHY_LADDER_UNKNOWN_R25_LEVEL")
    out = copy.deepcopy(state)
    out["r25_level"] = r25_level
    return out
