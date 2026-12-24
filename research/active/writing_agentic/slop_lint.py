#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""slop_lint.py — AI slop / flat prose / workspace-term leakage linter.

Research OS WRITING 4.0 companion tool. Standard library only.
Supports .md, .tex, .txt in English, Korean, or mixed text.

Detection categories
  1. banned_terms        slop words and idioms (EN + KO), with density caps
  2. contrastive         "A가 아니라 B다" / "not X, but Y" (per paragraph > 1, global excess)
  3. hedge               hedge density ratio (EN + KO hedge markers vs sentences)
  4. burstiness          paragraph/sentence length SD, CV, flat runs ("temperature")
  5. cut_last_sentence   summary / truism / significance / caveat final sentences
  6. workspace_terms     workshop-word leakage (gate, receipt, ledger, HOLD, 판정 ...) -> 0
  7. outline             reverse outline: first sentence (topic sentence) of each paragraph

Masking
  $...$, $$...$$, code fences, inline code, tables, block quotes, HTML tags,
  link URLs, LaTeX math environments are blanked out (positions preserved) before
  every measurement, so formulas and markup never count as prose.

Exit codes: 0 = no error (or not --strict), 1 = --strict and violations found, 2 = input error.
"""
from __future__ import annotations

import argparse
import bisect
import datetime as _dt
import json
import math
import re
import statistics
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "1.0.0"

# ---------------------------------------------------------------------------
# Thresholds (single place to tune)
# ---------------------------------------------------------------------------
THRESHOLDS = {
    "hedge_warn": 0.20,
    "hedge_fail": 0.30,
    "sentence_cv_warn": 0.35,
    "sentence_cv_fail": 0.25,
    "sentence_mean_min": 3.0,
    "similar_paragraph_band": 0.20,   # within +/-20% of the run mean
    "similar_run_warn": 3,
    "similar_run_fail": 4,
    "contrastive_per_paragraph_fail": 1,   # >1 per paragraph = fail
    "contrastive_global_warn_per_para": 0.40,
    "contrastive_global_fail_per_para": 0.75,
    "contrastive_global_warn_per_1000w": 3.0,
    "contrastive_global_fail_per_1000w": 5.0,
    "cut_last_ratio_warn": 0.15,
    "cut_last_ratio_fail": 0.35,
    "ko_jeok_ratio_fail": 0.20,       # ~적 words / sentences
    "su_can_run_fail": 3,             # 3 consecutive "~할 수 있다" sentences
    "su_can_run_warn": 2,
    "min_paragraphs_for_flatness": 3,
    "min_sentences_for_burstiness": 5,
}

# ---------------------------------------------------------------------------
# Banned words / idioms
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class TermRule:
    key: str
    label: str
    pattern: str
    lang: str
    free: int = 0        # free occurrences allowed
    per_words: int = 0   # +1 allowed per N words (0 = no scaling)


EN_HARD_TERMS: List[TermRule] = [
    TermRule("delve", "delve", r"\bdelve[sd]?\b|\bdelve into\b|\bdelving\b", "en"),
    TermRule("tapestry", "tapestry", r"\btapestr(?:y|ies)\b", "en"),
    TermRule("multifaceted", "multifaceted", r"\bmultifaceted\b", "en"),
    TermRule("it_is_important_to_note", "it is important to note",
             r"\bit\s+is\s+important\s+to\s+note\b|\bit\s+is\s+worth\s+noting\b|\bit\s+should\s+be\s+noted\s+that\b", "en"),
    TermRule("in_summary", "in summary", r"\bin\s+summary\b|\bin\s+conclusion\b", "en"),
    TermRule("shed_light_on", "shed light on", r"\bshed(?:s|ding)?\s+light\s+on\b", "en"),
    TermRule("pivotal", "pivotal", r"\bpivotal\b", "en"),
    TermRule("notably", "notably", r"\bnotably\b", "en"),
    TermRule("underscore", "underscore(s/d/ing)", r"\bunderscor(?:e|es|ed|ing)\b", "en"),
    TermRule("plays_a_crucial_role", "plays a crucial/pivotal/vital role",
             r"\bplays?\s+a\s+(?:crucial|pivotal|vital|key)\s+role\b", "en"),
    TermRule("testament_to", "a testament to", r"\ba\s+testament\s+to\b", "en"),
    TermRule("ever_evolving", "ever-evolving / ever-changing",
             r"\bever[- ](?:evolving|changing|growing)\b", "en"),
    TermRule("in_todays_world", "in today's world", r"\bin\s+today'?s\s+(?:world|landscape|era)\b", "en"),
]

EN_CAPPED_TERMS: List[TermRule] = [
    TermRule("crucial", "crucial", r"\bcrucial\b", "en", free=1, per_words=1000),
    TermRule("comprehensive", "comprehensive", r"\bcomprehensive\b", "en", free=1, per_words=1000),
    TermRule("landscape", "landscape", r"\blandscape\b", "en", free=0, per_words=1500),
    TermRule("robust", "robust (overuse)", r"\brobust\b", "en", free=1, per_words=700),
    TermRule("overall", "overall", r"\boverall\b", "en", free=1, per_words=1000),
]

KO_HARD_TERMS: List[TermRule] = [
    TermRule("분석을_수행", "~에 대한 분석을 수행",
             r"(?:에\s*대한\s*)?분석을\s*수행(?:하였|했|한다|한|하는|하여|해)", "ko"),
    TermRule("결론적으로", "결론적으로", r"결론적으로", "ko"),
    TermRule("요약하자면", "요약하자면", r"요약하자면|요약하면", "ko"),
    TermRule("살펴보았다", "살펴보았다", r"살펴보았(?:다|습니다|으며|고)", "ko"),
    TermRule("시사하는_바가_크다", "시사하는 바가 크다", r"시사하는\s*바가\s*(?:크다|크다고)", "ko"),
    TermRule("중요성을_강조", "중요성을 강조/시사", r"중요성을\s*(?:강조|시사|보여)", "ko"),
    TermRule("지속적인_노력", "지속적인 노력이 필요", r"지속적인\s*노력", "ko"),
    TermRule("다양한_측면", "다양한 측면에서", r"다양한\s*측면", "ko"),
]

KO_JEOT_RE = re.compile(r"(?<![가-힣])([가-힣]{2,}적)(?=(?:인|으로|이며|이다|이어|하게|으로서))")
KO_JEOT_WHITELIST = ("목적",)  # 목적+인/이다 are ordinary nouns, not the -적 suffix

# ---------------------------------------------------------------------------
# Contrastive constructions
# ---------------------------------------------------------------------------
CONTRASTIVE_EN = [
    re.compile(r"\bnot\b[^.!?;:\n]{1,70}?\bbut\b", re.I),
    re.compile(r"\b(?:is|are|was|were|does|do|did)\s+not\s+[^.!?;\n]{1,50}?[;,]\s+(?:but|rather)\b", re.I),
    re.compile(r",\s+not\s+(?:a|an|the|just|only|merely)?\s*[A-Za-z]", re.I),
    re.compile(r"\brather\s+than\b", re.I),
]
CONTRASTIVE_KO = [
    re.compile(r"(?<!뿐만\s)(?<!뿐)아니라"),
    re.compile(r"아닌\s+[^.!?。]{1,25}?이다"),
    re.compile(r"(?:이|가)\s*아니고\b"),
]
KO_NEUN_ANIRA = re.compile(r"(?:뿐만\s*아니라|뿐\s*아니라)")

# ---------------------------------------------------------------------------
# Hedges
# ---------------------------------------------------------------------------
HEDGE_EN_RE = re.compile(
    r"\b(?:may|might|could|possibly|perhaps|likely|unlikely|presumably|"
    r"suggests?|suggested|seems?|appears?|tends?\s+to|potentially|arguably)\b", re.I)
HEDGE_KO_RE = re.compile(
    r"가능성이\s*(?:있|높|낮|크)|일\s*수\s*있|로\s*보인다|으로\s*보인다|"
    r"듯하다|듯싶다|여겨진다|추정된다|것으로\s*보인|수\s*있을\s*것으로\s*보")
SU_CAN_RE = re.compile(
    r"(?:할|될|볼|알|둘|낼|줄일|쓸|만들|가질|얻을|이룰|피할|막을|풀|고를|잡을|지킬|설명할|말할|남길|더할|바꿀)\s*수\s*있|"
    r"수\s*있(?:다|습니다)\.?\s*$")

# ---------------------------------------------------------------------------
# Cut-Last-Sentence patterns (applied to the final sentence of a paragraph)
# ---------------------------------------------------------------------------
CUT_LAST_EN = [
    ("summary_connector", re.compile(r"^(?:therefore|thus|hence|in summary|overall|taken together|in conclusion|collectively|ultimately|in short|in brief)\b", re.I)),
    ("significance_claim", re.compile(r"\b(?:highlights?|underscores?|emphasizes?|demonstrates?|shows?|reveals?)\s+(?:the\s+)?(?:importance|significance|potential|value|need)\b", re.I)),
    ("this_shows", re.compile(r"^(?:this|these|it)\b[^.]{0,70}\b(?:highlights?|underscores?|emphasizes?|suggests?|demonstrates?|shows?)\b", re.I)),
    ("future_work", re.compile(r"\bfuture\s+(?:work|research|studies|efforts)\b|\bfurther\s+(?:work|research|study)\s+(?:should|is\s+needed|will)\b", re.I)),
    ("open_question", re.compile(r"\b(?:remains?|leaves?)\s+(?:an?\s+)?(?:open|important|unanswered)\s+(?:question|issue|direction|problem)\b", re.I)),
    ("paves_the_way", re.compile(r"\bpaves?\s+the\s+way\b", re.I)),
    ("caveat_however", re.compile(r"^(?:however|nevertheless|nonetheless),?\s+(?:further|future|more)\s+(?:work|research|study)", re.I)),
    ("useful_promise", re.compile(r"\b(?:may|can|could)\s+(?:serve|offer|provide)\s+(?:a\s+)?(?:useful|valuable|promising|new)\b", re.I)),
]
CUT_LAST_KO = [
    ("summary_connector", re.compile(r"^(?:따라서|그러므로|그런\s*점에서|이로써|종합하면|요약하면|결론적으로|정리하면|결국|전체적으로|이처럼|이와\s*같이)")),
    ("this_implies", re.compile(r"^(?:이는|이러한|이것은|이\s*결과는)\s*[^.!?。]{0,70}(?:시사한다|의미한다|함축한다|시사하는|보여\s*준다|보여준다|알\s*수\s*있다|뜻한다)")),
    ("future_work", re.compile(r"(?:앞으로|향후|추후)\s*(?:의)?\s*(?:연구|과제|작업|보완)|(?:추가\s*연구|후속\s*연구)(?:가|는)?\s*(?:필요|요구|있어야)")),
    ("remains_limitation", re.compile(r"(?:한계|과제|숙제)로\s*남는다")),
    ("importance_claim", re.compile(r"(?:중요성을|가치를|의의를)\s*(?:강조|시사|보여|확인)|\S+할\s*필요가\s*있다\.?$")),
    ("useful_promise", re.compile(r"(?:기대할\s*수\s*있다|유용할\s*(?:것으로\s*보인다|수\s*있다)|의의가\s*있다|시사하는\s*바가\s*크다)")),
    ("caveat_however", re.compile(r"^(?:그러나|하지만|다만),?\s*(?:추가|후속|향후|더\s*많은)")),
]

# ---------------------------------------------------------------------------
# Workspace terms (must be 0 unless explicitly allowed with --allow-terms)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class WorkspaceTerm:
    key: str
    pattern: str
    flags: int
    case_sensitive: bool = False


WORKSPACE_TERMS: List[WorkspaceTerm] = [
    WorkspaceTerm("gate", r"\bgate\b", re.IGNORECASE),
    WorkspaceTerm("receipt", r"\breceipts?\b", re.IGNORECASE),
    WorkspaceTerm("ledger", r"\bledgers?\b", re.IGNORECASE),
    WorkspaceTerm("HOLD", r"\bHOLD\b", 0, True),
    WorkspaceTerm("PASS", r"\bPASS\b", 0, True),
    WorkspaceTerm("FAIL", r"\bFAIL\b", 0, True),
    WorkspaceTerm("canonical", r"\bcanonical\b", re.IGNORECASE),
    WorkspaceTerm("원장", r"원장", 0),
    WorkspaceTerm("게이트", r"게이트", 0),
    WorkspaceTerm("영수증", r"영수증", 0),
    WorkspaceTerm("판정", r"판정", 0),
]

TOKEN_RE = re.compile(r"[A-Za-z0-9가-힣]+(?:['’\-][A-Za-z0-9가-힣]+)*")
HANGUL_RE = re.compile(r"[가-힣]")
LATIN_RE = re.compile(r"[A-Za-z]")
NUM_RE = re.compile(r"\d+(?:[.,]\d+)*%?")

ABBREVIATIONS = [
    "et al.", "e.g.", "i.e.", "vs.", "v.s.", "Fig.", "Figs.", "Eq.", "Eqs.",
    "cf.", "No.", "Nos.", "etc.", "Dr.", "Prof.", "Mr.", "Ms.", "Sec.", "Sect.",
    "approx.", "Vol.", "pp.", "ca.",
]


# ---------------------------------------------------------------------------
# Masking helpers (position preserving)
# ---------------------------------------------------------------------------
def _blank(s: str) -> str:
    return "".join("\n" if ch == "\n" else " " for ch in s)


def _mask_md(text: str) -> str:
    t = text
    # fenced code (closed), then unterminated fence
    t = re.sub(r"(?ms)^[ \t]*(```|~~~)[^\n]*\n.*?^[ \t]*\1[ \t]*$",
               lambda m: _blank(m.group(0)), t)
    t = re.sub(r"(?ms)^[ \t]*(```|~~~)[^\n]*\n.*\Z",
               lambda m: _blank(m.group(0)), t)
    # Notion callout block
    t = re.sub(r"(?s)<callout[^>]*>.*?</callout>", lambda m: _blank(m.group(0)), t)
    # HTML comments
    t = re.sub(r"(?s)<!--.*?-->", lambda m: _blank(m.group(0)), t)
    # display math, then inline math
    t = re.sub(r"(?s)\$\$.*?\$\$", lambda m: _blank(m.group(0)), t)
    t = re.sub(r"(?<!\\)\$(?!\$)(?:\\.|[^$\\\n])+?(?<!\\)\$", lambda m: _blank(m.group(0)), t)
    # block quote lines
    t = re.sub(r"(?m)^[ \t]*>.*$", lambda m: _blank(m.group(0)), t)
    # tables: separator row present
    lines = t.split("\n")
    out = list(lines)
    i = 0
    sep_re = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$")
    while i < len(lines):
        if "|" in lines[i] and i + 1 < len(lines) and sep_re.match(lines[i + 1]):
            j = i
            while j < len(lines) and "|" in lines[j] and lines[j].strip():
                out[j] = _blank(lines[j])
                j += 1
            i = j
        else:
            i += 1
    t = "\n".join(out)
    # single pipe lines / remaining table rows
    t = re.sub(r"(?m)^[ \t]*\|.*\|\s*$", lambda m: _blank(m.group(0)), t)
    # images (whole) and links (keep text at its position, mask the rest)
    t = re.sub(r"!\[[^\]\n]*\]\([^)\n]*\)", lambda m: _blank(m.group(0)), t)

    def _link(m: re.Match) -> str:
        txt = m.group(1)
        total = len(m.group(0))
        return " " + txt + " " * (total - len(txt) - 1)

    t = re.sub(r"\[([^\]\n]*)\]\([^)\n]*\)", _link, t)
    # inline code
    t = re.sub(r"`[^`\n]*`", lambda m: _blank(m.group(0)), t)
    # HTML tags
    t = re.sub(r"</?[A-Za-z][A-Za-z0-9-]*(?:\s[^>]*)?/?>", lambda m: _blank(m.group(0)), t)
    return t


def _mask_tex(text: str) -> str:
    t = text
    t = re.sub(r"(?m)(?<!\\)%.*$", lambda m: _blank(m.group(0)), t)
    envs = [
        "verbatim", "verbatim*", "lstlisting", "minted", "equation", "equation*",
        "align", "align*", "gather", "gather*", "multline", "multline*",
        "eqnarray", "eqnarray*", "displaymath", "math", "table", "table*",
        "tabular", "tabular*", "figure", "figure*", "quote", "quotation",
    ]
    for env in envs:
        pat = r"(?s)\\begin\{" + re.escape(env) + r"\}.*?\\end\{" + re.escape(env) + r"\}"
        t = re.sub(pat, lambda m: _blank(m.group(0)), t)
    t = re.sub(r"(?s)\\\[.*?\\\]", lambda m: _blank(m.group(0)), t)
    t = re.sub(r"(?s)\\\(.*?\\\)", lambda m: _blank(m.group(0)), t)
    t = re.sub(r"(?s)\$\$.*?\$\$", lambda m: _blank(m.group(0)), t)
    t = re.sub(r"(?<!\\)\$(?:\\.|[^$\\\n])+?(?<!\\)\$", lambda m: _blank(m.group(0)), t)
    t = re.sub(r"\\(?:cite[a-z]*|ref|eqref|autoref|label|url|href|includegraphics)\{[^}]*\}",
               lambda m: _blank(m.group(0)), t)
    t = re.sub(r"\\(?:sub)*section\*?\s*\{", lambda m: _blank(m.group(0)), t)
    return t


def mask_text(text: str, suffix: str = ".md") -> str:
    if suffix == ".tex":
        return _mask_tex(text)
    return _mask_md(text)


# ---------------------------------------------------------------------------
# Sentence / block utilities
# ---------------------------------------------------------------------------
def _protect_abbrev(text: str) -> str:
    work = re.sub(r"(?<=\d)\.(?=\d)", "\x00", text)
    for ab in ABBREVIATIONS:
        work = re.sub(re.escape(ab), ab.replace(".", "\x00"), work, flags=re.I)
    return work


def sentence_spans(text: str) -> List[Tuple[int, int]]:
    """Return (start, end) spans of sentences in a single-line text."""
    work = _protect_abbrev(text)
    spans: List[Tuple[int, int]] = []
    start = 0
    for m in re.finditer(r"[.!?。！？]+(?=\s|$)", work):
        end = m.end()
        while end < len(text) and text[end] in "\"')]”’」』":
            end += 1
        raw = text[start:end]
        if raw.strip():
            lead = len(raw) - len(raw.lstrip())
            spans.append((start + lead, start + len(raw.rstrip())))
        start = end
        while start < len(text) and text[start].isspace():
            start += 1
    if start < len(text) and text[start:].strip():
        spans.append((start, len(text.rstrip())))
    return spans


def tokens(text: str) -> List[str]:
    return TOKEN_RE.findall(text)


def count_words(text: str) -> int:
    return len(tokens(text))


def _sd(values: List[float]) -> float:
    if len(values) < 2:
        return 0.0
    return statistics.pstdev(values)


def _cv(values: List[float]) -> float:
    if not values:
        return 0.0
    m = statistics.mean(values)
    if m == 0:
        return 0.0
    return _sd(values) / m


def clean_display(s: str) -> str:
    s = s.replace("\\[", "[").replace("\\]", "]")
    s = re.sub(r"</?(?:b|i|em|strong|code|span|u)[^>]*>", "", s, flags=re.I)
    s = s.replace("**", "").replace("__", "")
    s = re.sub(r"(?<!\w)\*(?!\s)([^*\n]+?)\*(?!\w)", r"\1", s)
    s = re.sub(r"`([^`\n]*)`", r"\1", s)
    s = re.sub(r"[ \t]+", " ", s)
    return s.strip()


def detect_language(masked: str) -> str:
    h = len(HANGUL_RE.findall(masked))
    l = len(LATIN_RE.findall(masked))
    if h == 0 and l == 0:
        return "unknown"
    if h == 0:
        return "en"
    if l == 0:
        return "ko"
    minor = min(h, l) / (h + l)
    return "mixed" if minor >= 0.20 else ("ko" if h > l else "en")


def offset_to_line(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _excerpt(text: str, start: int, end: int, width: int = 46) -> str:
    a = max(0, start - width)
    b = min(len(text), end + width)
    s = text[a:b].replace("\n", " ").strip()
    return ("…" if a > 0 else "") + s + ("…" if b < len(text) else "")


# ---------------------------------------------------------------------------
# Block / paragraph extraction
# ---------------------------------------------------------------------------
@dataclass
class Paragraph:
    index: int
    line: int
    section: str
    orig_flat: str
    mask_flat: str
    sentences: List[Dict[str, Any]] = field(default_factory=list)


def _split_line_blocks(text: str, masked: str) -> List[List[Tuple[int, str, str]]]:
    orig_lines = text.split("\n")
    mask_lines = masked.split("\n")
    n = min(len(orig_lines), len(mask_lines))
    blocks: List[List[Tuple[int, str, str]]] = []
    cur: List[Tuple[int, str, str]] = []
    for i in range(n):
        o = orig_lines[i]
        m = mask_lines[i]
        if o.strip() == "" and m.strip() == "":
            if cur:
                blocks.append(cur)
                cur = []
        else:
            cur.append((i, o, m))
    if cur:
        blocks.append(cur)
    return blocks


MD_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
MD_LIST_RE = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)")
CAPTION_RE = re.compile(
    r"^\s*(?:\*\*\s*(?:그림|표|Figure|Table)|(?:그림|표)\s*\d+\s*[.:]|(?:Figure|Table)\s+\d+\s*[.:]|"
    r"\*\*\s*(?:그림|표)\s*\d+)", re.I)
TEX_HEADING_RE = re.compile(r"\\(section|subsection|subsubsection)\*?\s*\{([^}]*)\}")


def extract_paragraphs(text: str, masked: str, suffix: str) -> Tuple[List[Paragraph], List[Dict[str, str]], bool]:
    """Return (prose paragraphs, section list, has_outline_blocks)."""
    blocks = _split_line_blocks(text, masked)
    paragraphs: List[Paragraph] = []
    sections: List[Dict[str, str]] = []
    current_section = ""
    body_started = False
    p_idx = 0

    for block in blocks:
        first_o = block[0][1].strip()
        # Notion / HTML callout leftovers
        if first_o.lower().startswith("<callout"):
            continue

        if suffix == ".tex":
            # heading lines can appear as their own block or lead a block
            remaining = list(block)
            while remaining:
                m = TEX_HEADING_RE.search(remaining[0][1])
                if m and remaining[0][1].strip().startswith("\\"):
                    current_section = m.group(2).strip()
                    body_started = True
                    sections.append({"level": m.group(1), "title": current_section,
                                     "line": remaining[0][0] + 1})
                    remaining = remaining[1:]
                    # if the rest of the same line holds text after heading, keep it
                    break
                break
            if not remaining:
                continue
            block = remaining
            first_o = block[0][1].strip()
        else:
            # markdown headings (possibly several lines at top of block)
            remaining = list(block)
            while remaining:
                m = MD_HEADING_RE.match(remaining[0][1])
                if not m:
                    break
                level = len(m.group(1))
                current_section = m.group(2).strip()
                if level >= 2:
                    body_started = True
                sections.append({"level": str(level), "title": current_section,
                                 "line": remaining[0][0] + 1})
                remaining = remaining[1:]
            if not remaining:
                continue
            block = remaining
            first_o = block[0][1].strip()

        orig_block = "\n".join(b[1] for b in block)
        mask_block = "\n".join(b[2] for b in block)
        if not mask_block.strip():
            continue
        # front matter (title subtitle, author line) before the first section heading
        if not body_started and len(block) == 1 and count_words(mask_block) <= 14 \
                and not re.search(r"[.!?。！？]\s*$", orig_block.strip()):
            continue
        # skip list blocks and captions from prose statistics
        if MD_LIST_RE.match(first_o):
            continue
        if CAPTION_RE.match(first_o):
            continue
        orig_flat = orig_block.replace("\n", " ")
        mask_flat = mask_block.replace("\n", " ")
        spans = sentence_spans(mask_flat)
        sentences: List[Dict[str, Any]] = []
        for (s, e) in spans:
            mseg = mask_flat[s:e]
            n_tok = len(tokens(mseg))
            if n_tok == 0 and not mseg.strip():
                continue
            sentences.append({
                "start": s,
                "end": e,
                "masked": mseg,
                "display": clean_display(orig_flat[s:e]),
                "words": n_tok,
            })
        if not sentences:
            continue
        p_idx += 1
        paragraphs.append(Paragraph(
            index=p_idx,
            line=block[0][0] + 1,
            section=current_section,
            orig_flat=orig_flat,
            mask_flat=mask_flat,
            sentences=sentences,
        ))
    return paragraphs, sections, True


# ---------------------------------------------------------------------------
# Lint core
# ---------------------------------------------------------------------------
def _finding(category: str, severity: str, message: str, line: Optional[int] = None,
             detail: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    f: Dict[str, Any] = {"category": category, "severity": severity, "message": message}
    if line is not None:
        f["line"] = line
    if detail:
        f["detail"] = detail
    return f


def _normalize_allow(allow_terms: Optional[Iterable[str]]) -> List[str]:
    out: List[str] = []
    if not allow_terms:
        return out
    for item in allow_terms:
        for part in str(item).split(","):
            part = part.strip()
            if part:
                out.append(part)
    return out


def lint_text(text: str, suffix: str = ".md", allow_terms: Optional[Iterable[str]] = None,
              source_name: str = "<memory>") -> Dict[str, Any]:
    suffix = suffix.lower()
    if suffix not in (".md", ".tex", ".txt", ".markdown"):
        suffix = ".md" if suffix == ".markdown" else suffix
    allow = _normalize_allow(allow_terms)
    allow_lower = {a.lower() for a in allow}

    masked = mask_text(text, suffix)
    # parity check for masking (length preserved)
    if len(masked) != len(text):
        # should never happen; fall back safely
        masked = (masked + " " * len(text))[:len(text)]

    language = detect_language(masked)
    paragraphs, sections, _ = extract_paragraphs(text, masked, suffix)
    all_words = count_words(masked)
    words_per_1000 = (1000.0 / all_words) if all_words else 0.0

    findings: List[Dict[str, Any]] = []
    metrics: Dict[str, Any] = {}

    # ---------------- 1. banned terms ----------------
    banned_hits: List[Dict[str, Any]] = []
    for rule in EN_HARD_TERMS + KO_HARD_TERMS + EN_CAPPED_TERMS:
        rx = re.compile(rule.pattern, re.I)
        matches = list(rx.finditer(masked))
        if not matches:
            continue
        count = len(matches)
        cap = None
        if rule.per_words > 0:
            cap = rule.free + int(all_words / rule.per_words)
        over = cap is None or count > cap
        entry = {
            "key": rule.key,
            "label": rule.label,
            "lang": rule.lang,
            "count": count,
            "cap": cap,
            "exceeded": bool(over),
            "lines": [offset_to_line(masked, m.start()) for m in matches],
            "excerpts": [_excerpt(text, m.start(), m.end(), 30) for m in matches[:4]],
            "rule": "hard" if cap is None else "density",
        }
        banned_hits.append(entry)
        if over:
            if cap is None:
                msg = f"금지어 '{rule.label}' {count}회 (L{', L'.join(str(x) for x in entry['lines'][:8])})"
            else:
                msg = f"금지어 남발 '{rule.label}' {count}회 > 허용 {cap}회 (L{', L'.join(str(x) for x in entry['lines'][:8])})"
            findings.append(_finding("banned_terms", "error", msg,
                                     line=entry["lines"][0],
                                     detail={"term": rule.key, "count": count, "cap": cap,
                                             "excerpts": entry["excerpts"]}))

    # Korean -적 overuse
    jeok_matches = []
    for m in KO_JEOT_RE.finditer(masked):
        word = m.group(1)
        if any(word.startswith(w) for w in KO_JEOT_WHITELIST):
            continue
        jeok_matches.append(m)
    total_sentences_all = sum(len(p.sentences) for p in paragraphs)
    jeok_ratio = (len(jeok_matches) / total_sentences_all) if total_sentences_all else 0.0
    jeok_cap = 2 + int(all_words / 500)
    jeok_exceeded = (len(jeok_matches) > jeok_cap) or (jeok_ratio > THRESHOLDS["ko_jeok_ratio_fail"])
    jeok_entry = {
        "key": "ko_jeok", "label": "~적 남발", "lang": "ko",
        "count": len(jeok_matches), "cap": jeok_cap, "ratio": round(jeok_ratio, 4),
        "exceeded": bool(jeok_exceeded),
        "lines": [offset_to_line(masked, m.start()) for m in jeok_matches],
        "excerpts": [_excerpt(text, m.start(), m.end(), 20) for m in jeok_matches[:6]],
        "rule": "density",
    }
    banned_hits.append(jeok_entry)
    if jeok_exceeded:
        findings.append(_finding(
            "banned_terms", "error",
            f"~적 남발 {len(jeok_matches)}회 (허용 {jeok_cap}회, 문장 대비 {jeok_ratio:.1%})",
            line=jeok_entry["lines"][0] if jeok_entry["lines"] else None,
            detail={"term": "ko_jeok", "count": len(jeok_matches), "cap": jeok_cap,
                    "excerpts": jeok_entry["excerpts"]}))

    # Korean "~할 수 있다" run
    su_can_flags: List[bool] = []
    su_can_sentences: List[Tuple[int, int, str]] = []
    for p in paragraphs:
        for s in p.sentences:
            is_can = bool(SU_CAN_RE.search(s["masked"]))
            su_can_flags.append(is_can)
            if is_can:
                su_can_sentences.append((p.index, p.line, s["display"]))
    run = 0
    best_run = 0
    best_run_ends: List[int] = []
    for i, flag in enumerate(su_can_flags):
        if flag:
            run += 1
            if run > best_run:
                best_run = run
                best_run_ends = [i]
            elif run == best_run:
                best_run_ends.append(i)
        else:
            run = 0
    su_can_entry = {
        "key": "su_can_run", "label": "~할 수 있다 연속", "lang": "ko",
        "count": len(su_can_sentences), "longest_run": best_run,
        "cap": THRESHOLDS["su_can_run_fail"] - 1,
        "exceeded": best_run >= THRESHOLDS["su_can_run_fail"],
        "rule": "run",
    }
    banned_hits.append(su_can_entry)
    if best_run >= THRESHOLDS["su_can_run_fail"]:
        findings.append(_finding(
            "banned_terms", "error",
            f"'~할 수 있다' 3연속 감지: 최장 {best_run}문장 연속",
            detail={"term": "su_can_run", "longest_run": best_run}))
    elif best_run == THRESHOLDS["su_can_run_warn"] and len(su_can_sentences) >= 4:
        findings.append(_finding(
            "banned_terms", "warn",
            f"'~할 수 있다' {best_run}문장 연속 (총 {len(su_can_sentences)}문장)",
            detail={"term": "su_can_run", "longest_run": best_run}))

    banned_error = sum(1 for h in banned_hits if h.get("exceeded"))
    metrics["banned_terms"] = {
        "hits": banned_hits,
        "exceeded_count": banned_error,
        "total_occurrences": sum(h.get("count", 0) for h in banned_hits if h.get("rule") != "run"),
        "per_1000_words": round(sum(h.get("count", 0) for h in banned_hits if h.get("rule") != "run") * words_per_1000, 2),
    }

    # ---------------- 2. contrastive A가 아니라 B / not X but Y ----------------
    contrastive_paragraphs: List[Dict[str, Any]] = []
    total_contrastive = 0
    for p in paragraphs:
        hits_here: List[str] = []
        # run on masked sentences to keep offsets/excerpts local; merge overlapping matches
        for s in p.sentences:
            seg = s["masked"]
            spans: List[Tuple[int, int]] = []
            for rx in CONTRASTIVE_EN:
                for m in rx.finditer(seg):
                    if rx.pattern.startswith("\\brather"):
                        continue  # "rather than" is not counted as the not-but construction
                    spans.append((m.start(), m.end()))
            for rx in CONTRASTIVE_KO:
                for m in rx.finditer(seg):
                    if KO_NEUN_ANIRA.search(seg[max(0, m.start() - 5):m.end() + 2]):
                        continue  # 뿐만 아니라 is a different idiom
                    spans.append((m.start(), m.end()))
            spans.sort()
            merged: List[Tuple[int, int]] = []
            for a, b in spans:
                if merged and a < merged[-1][1]:
                    merged[-1] = (merged[-1][0], max(merged[-1][1], b))
                else:
                    merged.append((a, b))
            for a, b in merged:
                hits_here.append(clean_display(seg[max(0, a - 16):b + 16]).strip())
        count = len(hits_here)
        if count:
            total_contrastive += count
            contrastive_paragraphs.append({
                "paragraph": p.index, "line": p.line, "section": p.section,
                "count": count, "excerpts": hits_here[:4],
            })
            if count > THRESHOLDS["contrastive_per_paragraph_fail"]:
                findings.append(_finding(
                    "contrastive", "error",
                    f"문단 {p.index} (L{p.line})에 'A가 아니라 B다/not X but Y' {count}회 (허용 1회)",
                    line=p.line,
                    detail={"paragraph": p.index, "count": count, "excerpts": hits_here[:4]}))
    n_para = max(1, len(paragraphs))
    c_per_para = total_contrastive / n_para
    c_per_1000 = total_contrastive * words_per_1000
    contrastive_metrics = {
        "total": total_contrastive,
        "per_paragraph_avg": round(c_per_para, 3),
        "per_1000_words": round(c_per_1000, 2),
        "paragraphs_over_1": [c["paragraph"] for c in contrastive_paragraphs
                              if c["count"] > THRESHOLDS["contrastive_per_paragraph_fail"]],
        "paragraphs": contrastive_paragraphs,
    }
    metrics["contrastive"] = contrastive_metrics
    if total_contrastive >= 2 and (
            c_per_para > THRESHOLDS["contrastive_global_fail_per_para"] or
            c_per_1000 > THRESHOLDS["contrastive_global_fail_per_1000w"]):
        findings.append(_finding(
            "contrastive", "error",
            f"'A가 아니라 B다' 전체 과다: {total_contrastive}회 (문단당 {c_per_para:.2f}, 1000어당 {c_per_1000:.1f})",
            detail={"total": total_contrastive}))
    elif total_contrastive >= 2 and (
            c_per_para > THRESHOLDS["contrastive_global_warn_per_para"] or
            c_per_1000 > THRESHOLDS["contrastive_global_warn_per_1000w"]):
        findings.append(_finding(
            "contrastive", "warn",
            f"'A가 아니라 B다' 전체 경보: {total_contrastive}회 (문단당 {c_per_para:.2f}, 1000어당 {c_per_1000:.1f})",
            detail={"total": total_contrastive}))

    # ---------------- 3. hedge density ----------------
    hedge_count = 0
    hedge_sentence_count = 0
    hedge_by_para: List[Dict[str, Any]] = []
    for p in paragraphs:
        pc = 0
        for s in p.sentences:
            c = len(HEDGE_EN_RE.findall(s["masked"])) + len(HEDGE_KO_RE.findall(s["masked"]))
            if c:
                hedge_sentence_count += 1
                pc += c
        hedge_count += pc
        if pc:
            hedge_by_para.append({"paragraph": p.index, "line": p.line, "count": pc})
    hedge_ratio = (hedge_count / total_sentences_all) if total_sentences_all else 0.0
    hedge_metrics = {
        "count": hedge_count,
        "sentences": total_sentences_all,
        "sentences_with_hedge": hedge_sentence_count,
        "ratio": round(hedge_ratio, 4),
        "threshold_warn": THRESHOLDS["hedge_warn"],
        "threshold_fail": THRESHOLDS["hedge_fail"],
    }
    metrics["hedge"] = hedge_metrics
    if total_sentences_all >= 3:
        if hedge_ratio > THRESHOLDS["hedge_fail"]:
            findings.append(_finding(
                "hedge", "error",
                f"헤지 밀도 과다: {hedge_count}/{total_sentences_all}문장 = {hedge_ratio:.1%} (기준 ≤{THRESHOLDS['hedge_warn']:.0%})",
                detail=hedge_metrics))
        elif hedge_ratio > THRESHOLDS["hedge_warn"]:
            findings.append(_finding(
                "hedge", "warn",
                f"헤지 밀도 주의: {hedge_count}/{total_sentences_all}문장 = {hedge_ratio:.1%} (기준 ≤{THRESHOLDS['hedge_warn']:.0%})",
                detail=hedge_metrics))

    # ---------------- 4. burstiness / flatness ----------------
    sent_lengths = [len(tokens(s["masked"])) for p in paragraphs for s in p.sentences]
    sent_lengths = [x for x in sent_lengths if x > 0]
    para_word_lengths = [count_words(p.mask_flat) for p in paragraphs]
    para_sent_lengths = [len(p.sentences) for p in paragraphs]

    def _stats(vals: List[float]) -> Dict[str, float]:
        if not vals:
            return {"n": 0, "mean": 0.0, "sd": 0.0, "cv": 0.0, "min": 0, "max": 0}
        return {
            "n": len(vals),
            "mean": round(statistics.mean(vals), 2),
            "sd": round(_sd(vals), 2),
            "cv": round(_cv(vals), 3),
            "min": min(vals),
            "max": max(vals),
        }

    sent_stats = _stats(sent_lengths)
    para_w_stats = _stats(para_word_lengths)
    para_s_stats = _stats(para_sent_lengths)

    # consecutive similar-length paragraphs
    band = THRESHOLDS["similar_paragraph_band"]
    runs: List[List[int]] = []
    cur_run: List[int] = []
    i = 0
    while i < len(para_word_lengths):
        if cur_run:
            ref = statistics.mean(para_word_lengths[j] for j in cur_run)
            if ref > 0 and abs(para_word_lengths[i] - ref) / ref <= band:
                cur_run.append(i)
            else:
                if len(cur_run) >= 2:
                    runs.append(cur_run)
                cur_run = [i]
        else:
            cur_run = [i]
        i += 1
    if len(cur_run) >= 2:
        runs.append(cur_run)
    longest_run = max((len(r) for r in runs), default=1 if para_word_lengths else 0)
    longest_run_idx = max(runs, key=len) if runs else []

    burstiness = {
        "sentence_length_words": sent_stats,
        "paragraph_length_words": para_w_stats,
        "paragraph_length_sentences": para_s_stats,
        "similar_paragraph_run": {
            "longest": longest_run,
            "paragraph_indices": [idx + 1 for idx in longest_run_idx],
            "band": band,
            "warn_at": THRESHOLDS["similar_run_warn"],
            "fail_at": THRESHOLDS["similar_run_fail"],
        },
    }
    metrics["burstiness"] = burstiness

    if len(sent_lengths) >= THRESHOLDS["min_sentences_for_burstiness"]:
        if sent_stats["cv"] < THRESHOLDS["sentence_cv_fail"]:
            findings.append(_finding(
                "burstiness", "error",
                f"문장 길이 평탄(CV {sent_stats['cv']:.2f} < {THRESHOLDS['sentence_cv_fail']}); 평균 {sent_stats['mean']}어절, SD {sent_stats['sd']}",
                detail=sent_stats))
        elif sent_stats["cv"] < THRESHOLDS["sentence_cv_warn"]:
            findings.append(_finding(
                "burstiness", "warn",
                f"문장 길이 편차 작음(CV {sent_stats['cv']:.2f} < {THRESHOLDS['sentence_cv_warn']}); 평균 {sent_stats['mean']}어절, SD {sent_stats['sd']}",
                detail=sent_stats))
    if len(para_word_lengths) >= THRESHOLDS["min_paragraphs_for_flatness"]:
        if longest_run >= THRESHOLDS["similar_run_fail"]:
            findings.append(_finding(
                "burstiness", "error",
                f"연속 비슷한 길이 문단 {longest_run}개 (문단 {', '.join(str(x + 1) for x in longest_run_idx)}; 문단 길이 CV {para_w_stats['cv']:.2f})",
                detail=burstiness["similar_paragraph_run"]))
        elif longest_run >= THRESHOLDS["similar_run_warn"]:
            findings.append(_finding(
                "burstiness", "warn",
                f"연속 비슷한 길이 문단 {longest_run}개 (문단 {', '.join(str(x + 1) for x in longest_run_idx)})",
                detail=burstiness["similar_paragraph_run"]))
        if para_w_stats["cv"] < 0.20:
            findings.append(_finding(
                "burstiness", "warn",
                f"문단 길이 CV 낮음({para_w_stats['cv']:.2f}): 문단 길이가 모두 비슷함",
                detail=para_w_stats))

    # per-paragraph temperature proxy (numeric density + short sentence share)
    temperature: List[Dict[str, Any]] = []
    for p in paragraphs:
        w = max(1, count_words(p.mask_flat))
        nums = len(NUM_RE.findall(p.mask_flat))
        short_share = (sum(1 for s in p.sentences if s["words"] <= 6) / len(p.sentences)) if p.sentences else 0.0
        temp_index = round(100.0 * nums / w + 50.0 * short_share, 1)
        temperature.append({
            "paragraph": p.index, "line": p.line,
            "section": p.section, "words": w,
            "sentences": len(p.sentences),
            "numeric_per_100w": round(100.0 * nums / w, 1),
            "short_sentence_share": round(short_share, 2),
            "temperature_index": temp_index,
        })
    metrics["paragraph_temperature"] = temperature

    # ---------------- 5. cut-last-sentence ----------------
    last_sentence_list: List[Dict[str, Any]] = []
    flagged_cut_last = 0
    for p in paragraphs:
        last = p.sentences[-1]
        text_disp = last["display"]
        matched: List[str] = []
        for name, rx in CUT_LAST_EN + CUT_LAST_KO:
            if rx.search(text_disp):
                if name not in matched:
                    matched.append(name)
        is_flagged = bool(matched)
        if is_flagged:
            flagged_cut_last += 1
        entry = {
            "paragraph": p.index,
            "line": p.line,
            "section": p.section,
            "text": text_disp,
            "flagged": is_flagged,
            "patterns": matched,
        }
        last_sentence_list.append(entry)
        if is_flagged:
            findings.append(_finding(
                "cut_last_sentence", "warn",
                f"문단 {p.index} 마지막 문장이 요약/격언/의의/단서 패턴({', '.join(matched)}): \"{text_disp[:80]}…\"" if len(text_disp) > 80 else
                f"문단 {p.index} 마지막 문장이 요약/격언/의의/단서 패턴({', '.join(matched)}): \"{text_disp}\"",
                line=p.line,
                detail={"paragraph": p.index, "patterns": matched, "text": text_disp}))
    cut_ratio = (flagged_cut_last / len(paragraphs)) if paragraphs else 0.0
    metrics["cut_last_sentence"] = {
        "flagged": flagged_cut_last,
        "total_paragraphs": len(paragraphs),
        "ratio": round(cut_ratio, 4),
        "threshold_warn": THRESHOLDS["cut_last_ratio_warn"],
        "threshold_fail": THRESHOLDS["cut_last_ratio_fail"],
    }
    if paragraphs:
        if cut_ratio > THRESHOLDS["cut_last_ratio_fail"]:
            findings.append(_finding(
                "cut_last_sentence", "error",
                f"Cut-Last-Sentence 남발: 문단 {flagged_cut_last}/{len(paragraphs)} ({cut_ratio:.0%}) 종결 패턴",
                detail=metrics["cut_last_sentence"]))
        elif cut_ratio > THRESHOLDS["cut_last_ratio_warn"]:
            findings.append(_finding(
                "cut_last_sentence", "warn",
                f"Cut-Last-Sentence 주의: 문단 {flagged_cut_last}/{len(paragraphs)} ({cut_ratio:.0%}) 종결 패턴",
                detail=metrics["cut_last_sentence"]))

    # ---------------- 6. workspace terms ----------------
    ws_hits: List[Dict[str, Any]] = []
    ws_total = 0
    allowed_used: List[Dict[str, Any]] = []
    for term in WORKSPACE_TERMS:
        rx = re.compile(term.pattern, term.flags)
        matches = list(rx.finditer(masked))
        if not matches:
            continue
        is_allowed = term.key.lower() in allow_lower
        if is_allowed:
            allowed_used.append({"term": term.key, "count": len(matches)})
            continue
        ws_total += len(matches)
        lines = [offset_to_line(masked, m.start()) for m in matches]
        ws_hits.append({
            "term": term.key, "count": len(matches), "lines": lines,
            "excerpts": [_excerpt(text, m.start(), m.end(), 30) for m in matches[:4]],
        })
        findings.append(_finding(
            "workspace_terms", "error",
            f"작업장 용어 누출 '{term.key}' {len(matches)}회 (L{', L'.join(str(x) for x in lines[:8])}) — 0건 강제",
            line=lines[0],
            detail={"term": term.key, "count": len(matches), "excerpts": ws_hits[-1]["excerpts"]}))
    metrics["workspace_terms"] = {
        "count": ws_total,
        "hits": ws_hits,
        "allowed_terms": allow,
        "allowed_used": allowed_used,
    }

    # ---------------- 7. reverse outline ----------------
    outline = []
    for p in paragraphs:
        outline.append({
            "paragraph": p.index,
            "line": p.line,
            "section": p.section,
            "first_sentence": p.sentences[0]["display"],
            "sentence_count": len(p.sentences),
            "word_count": count_words(p.mask_flat),
        })

    # ---------------- assemble ----------------
    errors = [f for f in findings if f["severity"] == "error"]
    warns = [f for f in findings if f["severity"] == "warn"]
    status = "FAIL" if errors else "PASS"

    report: Dict[str, Any] = {
        "tool": "slop_lint.py",
        "version": VERSION,
        "source": source_name,
        "suffix": suffix,
        "language": language,
        "meta": {
            "chars": len(text),
            "words": all_words,
            "sentences": total_sentences_all,
            "paragraphs": len(paragraphs),
            "sections": len(sections),
        },
        "sections": sections,
        "metrics": metrics,
        "findings": findings,
        "last_sentences": last_sentence_list,
        "outline": outline,
        "error_count": len(errors),
        "warn_count": len(warns),
        "status": status,
        "thresholds": THRESHOLDS,
    }
    return report


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------
def format_report(rep: Dict[str, Any], show_outline: bool = False,
                  show_last: bool = True, show_findings: bool = True) -> str:
    lines: List[str] = []
    m = rep["meta"]
    lines.append("=" * 72)
    lines.append(f"slop_lint v{rep['version']} — {rep['source']}")
    lines.append(f"언어: {rep['language']} | 단어 {m['words']} | 문장 {m['sentences']} | 문단 {m['paragraphs']} | 절 {m['sections']}")
    lines.append(f"판정: {rep['status']} (error {rep['error_count']}, warn {rep['warn_count']})")
    lines.append("=" * 72)

    if show_findings and rep["findings"]:
        lines.append("\n[발견 사항]")
        order = ["workspace_terms", "banned_terms", "contrastive", "hedge",
                 "burstiness", "cut_last_sentence"]
        label = {
            "workspace_terms": "작업장 용어 누출",
            "banned_terms": "금지어·관용구",
            "contrastive": "A가 아니라 B다 / not X but Y",
            "hedge": "헤지 밀도",
            "burstiness": "문단 온도·평탄화(Burstiness)",
            "cut_last_sentence": "Cut-Last-Sentence",
        }
        for cat in order:
            fs = [f for f in rep["findings"] if f["category"] == cat]
            if not fs:
                continue
            lines.append(f"  ▸ {label.get(cat, cat)}")
            for f in fs:
                tag = "ERROR" if f["severity"] == "error" else "WARN "
                loc = f" L{f['line']}" if "line" in f else ""
                lines.append(f"    [{tag}]{loc} {f['message']}")
    elif show_findings:
        lines.append("\n[발견 사항] 없음 — 위반 0")

    # metrics summary
    met = rep["metrics"]
    bt = met["burstiness"]
    sl = bt["sentence_length_words"]
    pw = bt["paragraph_length_words"]
    ps = bt["paragraph_length_sentences"]
    hs = met["hedge"]
    cl = met["cut_last_sentence"]
    ct = met["contrastive"]
    ws = met["workspace_terms"]
    bans = met["banned_terms"]

    lines.append("\n[지표 요약]")
    lines.append(f"  금지어·관용구: {bans['total_occurrences']}회 (1000어당 {bans['per_1000_words']}) · 기준 초과 {bans['exceeded_count']}종")
    lines.append(f"  A가 아니라 B / not X but Y: {ct['total']}회 (문단당 {ct['per_paragraph_avg']}, 1000어당 {ct['per_1000_words']}) · 문단당 >1인 문단 {len(ct['paragraphs_over_1'])}개")
    lines.append(f"  헤지 밀도: {hs['count']}/{hs['sentences']} = {hs['ratio']:.1%} (주의 {hs['threshold_warn']:.0%}, 실패 {hs['threshold_fail']:.0%})")
    lines.append(f"  문장 길이(어절/토큰): 평균 {sl['mean']}, SD {sl['sd']}, CV {sl['cv']} (최소 {sl['min']} · 최대 {sl['max']})")
    lines.append(f"  문단 길이(어절): 평균 {pw['mean']}, SD {pw['sd']}, CV {pw['cv']}")
    lines.append(f"  문단 길이(문장 수): 평균 {ps['mean']}, SD {ps['sd']}, CV {ps['cv']}")
    sr = bt["similar_paragraph_run"]
    lines.append(f"  연속 비슷 길이 문단: 최장 {sr['longest']}개 {sr['paragraph_indices'] if sr['longest']>=2 else ''} (경고 {sr['warn_at']}+, 실패 {sr['fail_at']}+)")
    lines.append(f"  Cut-Last-Sentence: {cl['flagged']}/{cl['total_paragraphs']} ({cl['ratio']:.1%}) · 경고 {cl['threshold_warn']:.0%}, 실패 {cl['threshold_fail']:.0%}")
    lines.append(f"  작업장 용어 누출: {ws['count']}건 (0건 강제)" + (f" · 허용 {ws['allowed_terms']}" if ws["allowed_terms"] else ""))

    if show_last and rep["last_sentences"]:
        lines.append("\n[문단 마지막 문장 리스트]")
        for e in rep["last_sentences"]:
            mark = "⚑" if e["flagged"] else "·"
            pat = f" [{', '.join(e['patterns'])}]" if e["flagged"] else ""
            lines.append(f"  {mark} P{e['paragraph']} L{e['line']} [§{e['section'] or '-'}]{pat}")
            lines.append(f"      {e['text']}")

    if show_outline and rep["outline"]:
        lines.append("\n[Reverse Outline — 문단 첫 문장]")
        for e in rep["outline"]:
            lines.append(f"  {e['paragraph']}. [§{e['section'] or '-'}] {e['first_sentence']}")
    return "\n".join(lines)


def format_outline_md(rep: Dict[str, Any]) -> str:
    out = [f"# Reverse Outline — {rep['source']}", ""]
    current = None
    for e in rep["outline"]:
        if e["section"] != current:
            current = e["section"]
            out.append(f"\n## {current or '(머리말)'}")
        out.append(f"{e['paragraph']}. {e['first_sentence']}")
    return "\n".join(out).strip() + "\n"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="slop_lint.py",
        description="AI slop / flat prose / workspace-term leakage linter (Research OS WRITING 4.0)")
    p.add_argument("files", nargs="+", help=".md, .tex, .txt files to lint")
    p.add_argument("--json", metavar="PATH", help="write JSON report (use '-' for stdout only)")
    p.add_argument("--outline", action="store_true", help="print reverse outline (first sentence per paragraph)")
    p.add_argument("--outline-file", metavar="PATH", help="write reverse outline as Markdown")
    p.add_argument("--strict", action="store_true", help="exit non-zero when violations (errors) exist")
    p.add_argument("--allow-terms", action="append", default=[], metavar="TERM[,TERM...]",
                   help="workspace terms to allow (comma separated; repeatable)")
    p.add_argument("--no-last-sentences", action="store_true", help="hide last-sentence list in terminal output")
    p.add_argument("--quiet", action="store_true", help="suppress terminal summary")
    p.add_argument("--version", action="version", version=f"slop_lint.py {VERSION}")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    reports: List[Dict[str, Any]] = []
    exit_code = 0
    for f in args.files:
        path = Path(f)
        if not path.exists() or not path.is_file():
            print(f"[slop_lint] 파일을 찾을 수 없음: {f}", file=sys.stderr)
            return 2
        suffix = path.suffix.lower()
        if suffix not in (".md", ".tex", ".txt", ".markdown"):
            print(f"[slop_lint] 지원하지 않는 확장자: {f} (.md .tex .txt)", file=sys.stderr)
            return 2
        try:
            text = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            text = path.read_text(encoding="cp949", errors="replace")
        rep = lint_text(text, suffix=suffix, allow_terms=args.allow_terms, source_name=str(f))
        reports.append(rep)
        if not args.quiet:
            if args.json == "-":
                print(format_report(rep, show_outline=False, show_last=False), file=sys.stderr)
            else:
                print(format_report(rep, show_outline=args.outline,
                                    show_last=not args.no_last_sentences))
        if args.strict and rep["error_count"] > 0:
            exit_code = 1

    payload = {
        "tool": "slop_lint.py",
        "version": VERSION,
        "generated_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "allow_terms": _normalize_allow(args.allow_terms),
        "files": reports,
    }
    if args.json and args.json != "-":
        Path(args.json).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    elif args.json == "-":
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    if args.outline_file and reports:
        Path(args.outline_file).write_text(format_outline_md(reports[0]), encoding="utf-8")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
