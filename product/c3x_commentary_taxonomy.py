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

