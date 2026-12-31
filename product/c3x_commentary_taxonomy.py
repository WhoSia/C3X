"""Clean-room classical chess commentary taxonomy checklist for C3X.

Nine concept categories drawn from public-domain classical chess teaching
(Mason 1894, Steinitz 1889, Lasker 1910/1917, Capablanca 1921,
Znosko-Borovsky 1922). Only concept names and bibliographic attribution are
used here; no classical text is quoted or copied.

This module is a comparison checklist, not evidence. Given a commentary text
and a flat ``evidence`` dict of deterministic facts, it tags which classical
categories the text invokes and returns ``agree`` / ``disagree`` /
``unverified`` for each tag. Category -> why_ladder tier is an explanation
order annotation only (``tier_is_evidence_level`` is always False; the R25
grade is never touched).
"""
from __future__ import annotations

import re

SCHEMA = "c3x-commentary-taxonomy-v1"
AUDIT_SCHEMA = "c3x-commentary-taxonomy-audit-v1"
TAXONOMY_VERSION = "0.1.0"

TAXONOMY = (
    "material",
    "king_safety",
    "development",
    "center_control",
    "pawn_structure",
    "piece_activity",
    "prophylaxis",
    "tactical_motif",
    "book_exit_transition",
)
CATEGORY_ORDER = TAXONOMY

CATEGORY_INFO = {
    "material": {
        "label_ko": "기물·교환",
        "classical_concept": "material balance and exchange (Steinitz 1889; Lasker 1910)",
        "why_ladder_tier": "CORE_MECHANICS_MATH",
    },
    "king_safety": {
        "label_ko": "킹 안전",
        "classical_concept": "king safety (Steinitz 1889; Lasker 1917)",
        "why_ladder_tier": "BOARD_GEOMETRY",
    },
    "development": {
        "label_ko": "전개",
        "classical_concept": "development (Steinitz 1889; Lasker 1910; Capablanca 1921)",
        "why_ladder_tier": "MASTER_PRINCIPLE",
    },
    "center_control": {
        "label_ko": "중앙 장악",
        "classical_concept": "center control (Steinitz 1889; Znosko-Borovsky 1922)",
        "why_ladder_tier": "MASTER_PRINCIPLE",
    },
    "pawn_structure": {
        "label_ko": "폰 구조",
        "classical_concept": "pawn structure (Steinitz 1889; Mason 1894)",
        "why_ladder_tier": "MASTER_PRINCIPLE",
    },
    "piece_activity": {
        "label_ko": "기물 활동성",
        "classical_concept": "piece activity (Lasker 1910; Capablanca 1921; Znosko-Borovsky 1922)",
        "why_ladder_tier": "MASTER_PRINCIPLE",
    },
    "prophylaxis": {
        "label_ko": "예방(프로필락시스)",
        "classical_concept": "prophylaxis (Steinitz 1889; Lasker 1910)",
        "why_ladder_tier": "MASTER_PRINCIPLE",
    },
    "tactical_motif": {
        "label_ko": "전술 모티프",
        "classical_concept": "tactical motif (Mason 1894; Lasker 1917)",
        "why_ladder_tier": "DIRECT_CAUSAL",
    },
    "book_exit_transition": {
        "label_ko": "북 이탈·전환",
        "classical_concept": "opening book exit transition (Capablanca 1921; Znosko-Borovsky 1922)",
        "why_ladder_tier": "COUNTERFACTUAL_PROOF",
    },
}

KEYWORDS = {
    "material": r"기물\s*(?:이득|손해|교환|값|가치|우위)|교환|\bmaterial\b|\bexchange\b",
    "king_safety": r"킹\s*(?:안전|공격|노출|위험)|king\s*safety|king\s*attack",
    "development": r"전개|개발|\bdevelopment\b|\bdevelops?\b",
    "center_control": r"중앙\s*(?:장악|지배|통제|공격)|센터|cent(?:er|re)\s*control",
    "pawn_structure": r"폰\s*구조|폰\s*(?:약화|고립|더블)|passed\s*pawn|pawn\s*structure",
    "piece_activity": r"기물\s*활동|활동성|piece\s*activity|active\s*piece",
    "prophylaxis": r"프로필락시스|예방|방지|prophyla(?:xis|ctic)",
    "tactical_motif": r"포크|핀|스큐어|체크메이트|메이트|전술|포획|캡처|\bfork\b|\bpin\b|\bskewer\b|\bmate\b|\btactic",
    "book_exit_transition": r"이론\s*이탈|북\s*이탈|오프닝\s*(?:이탈|종료)|정석\s*이탈|book\s*exit|out\s*of\s*book|leaves?\s*(?:the\s*)?book",
}


def detect_categories(text):
    """Tag classical commentary categories by concept keyword (deterministic)."""
    if not isinstance(text, str):
        raise ValueError("TAXONOMY_TEXT_TYPE")
    tags = []
    for category in TAXONOMY:
        match = re.search(KEYWORDS[category], text, re.I)
        if match:
            tags.append({"category": category, "span": match.group(0)[:64]})
    return tags


def why_ladder_tier_for(category):
    """Explanation-order tier annotation for a category (never an evidence grade)."""
    if category not in CATEGORY_INFO:
        raise ValueError("TAXONOMY_UNKNOWN_CATEGORY")
    return CATEGORY_INFO[category]["why_ladder_tier"]


def category_schema():
    """JSON-serialisable taxonomy definition."""
    return {
        "schema": SCHEMA,
        "taxonomy_version": TAXONOMY_VERSION,
        "categories": [dict({"category": c}, **CATEGORY_INFO[c]) for c in TAXONOMY],
        "tier_is_evidence_level": False,
        "note": "classical concept names only; clean-room checklist; no text quoted",
    }


def _check_material(evidence):
    value = evidence.get("material_delta_cp")
    if value is None:
        return "unverified", "MISSING_MATERIAL_DELTA"
    if value != 0:
        return "agree", "MATERIAL_DELTA_NONZERO"
    return "disagree", "MATERIAL_DELTA_ZERO"


def _check_king_safety(evidence):
    attackers = evidence.get("king_attackers")
    in_check = evidence.get("king_in_check")
    if attackers is None and in_check is None:
        return "unverified", "MISSING_KING_SAFETY_EVIDENCE"
    if in_check or (attackers or 0) > 0:
        return "agree", "KING_UNDER_PRESSURE"
    return "disagree", "NO_KING_ATTACK_EVIDENCE"


def _check_bool(evidence, key, agree_reason, disagree_reason, missing_reason):
    value = evidence.get(key)
    if value is None:
        return "unverified", missing_reason
    if not isinstance(value, bool):
        raise ValueError("TAXONOMY_EVIDENCE_TYPE")
    return ("agree", agree_reason) if value else ("disagree", disagree_reason)


def _check_list(evidence, key, agree_reason, disagree_reason, missing_reason):
    value = evidence.get(key)
    if value is None:
        return "unverified", missing_reason
    if not isinstance(value, (list, tuple)):
        raise ValueError("TAXONOMY_EVIDENCE_TYPE")
    return ("agree", agree_reason) if len(value) > 0 else ("disagree", disagree_reason)


def _check_book_exit(evidence):
    in_book_after = evidence.get("in_book_after")
    if in_book_after is None:
        return "unverified", "MISSING_BOOK_EVIDENCE"
    if not isinstance(in_book_after, bool):
        raise ValueError("TAXONOMY_EVIDENCE_TYPE")
    return ("agree", "LEAVES_BOOK") if in_book_after is False else ("disagree", "STILL_IN_BOOK")


_CHECKERS = {
    "material": _check_material,
    "king_safety": _check_king_safety,
    "development": lambda ev: _check_bool(ev, "develops", "MINOR_DEVELOPS", "NOT_A_DEVELOPING_MOVE", "MISSING_DEVELOPMENT_EVIDENCE"),
    "center_control": lambda ev: _check_list(ev, "center_squares_attacked", "CENTER_SQUARES_ATTACKED", "NO_CENTER_ATTACK", "MISSING_CENTER_EVIDENCE"),
    "pawn_structure": lambda ev: _check_list(ev, "pawn_structure_facts", "PAWN_STRUCTURE_FACT", "NO_PAWN_STRUCTURE_FACT", "MISSING_PAWN_STRUCTURE_EVIDENCE"),
    "piece_activity": lambda ev: _check_list(ev, "piece_activity_facts", "PIECE_ACTIVITY_FACT", "NO_PIECE_ACTIVITY_FACT", "MISSING_ACTIVITY_EVIDENCE"),
    "prophylaxis": lambda ev: _check_bool(ev, "is_prophylactic", "PROPHYLACTIC_MOVE", "NOT_PROPHYLACTIC", "MISSING_PROPHYLAXIS_EVIDENCE"),
    "tactical_motif": lambda ev: _check_list(ev, "tactical_motifs", "TACTICAL_MOTIF_PRESENT", "NO_TACTICAL_MOTIF", "MISSING_TACTICAL_EVIDENCE"),
    "book_exit_transition": _check_book_exit,
}


def classify_agreement(category, evidence):
    """Compare one classical category tag with deterministic evidence."""
    if category not in CATEGORY_INFO:
        raise ValueError("TAXONOMY_UNKNOWN_CATEGORY")
    if not isinstance(evidence, dict):
        raise ValueError("TAXONOMY_EVIDENCE_TYPE")
    status, reason = _CHECKERS[category](evidence)
    info = CATEGORY_INFO[category]
    return {
        "category": category,
        "status": status,
        "reason": reason,
        "label_ko": info["label_ko"],
        "classical_concept": info["classical_concept"],
        "why_ladder_tier": info["why_ladder_tier"],
        "tier_is_evidence_level": False,
    }


def audit_commentary(text, evidence):
    """Tag a commentary text and flag categories whose evidence disagrees."""
    tags = detect_categories(text)
    results = [dict(classify_agreement(tag["category"], evidence), span=tag["span"]) for tag in tags]
    counts = {
        "total": len(results),
        "agree": sum(1 for r in results if r["status"] == "agree"),
        "disagree": sum(1 for r in results if r["status"] == "disagree"),
        "unverified": sum(1 for r in results if r["status"] == "unverified"),
    }
    return {
        "schema": AUDIT_SCHEMA,
        "taxonomy_version": TAXONOMY_VERSION,
        "tags": tags,
        "results": results,
        "counts": counts,
        "flagged": [r["category"] for r in results if r["status"] == "disagree"],
        "tier_is_evidence_level": False,
    }
