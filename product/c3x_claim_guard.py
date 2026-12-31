"""Pre-display sentence-level claim guard for the C3X assistant's language draft.

Clean-room implementation (no third-party code copied). The guard reads an
existing ``c3x-assistant-v1`` report and the free-text draft, splits the draft
into sentences, extracts deterministic claim predicates, checks each against
the board (``python-chess``) and the report's engine evidence, and applies one
of four surface actions:

    SUPPORTED    -> keep the sentence unchanged
    REFUTED      -> strip the sentence
    OVERCLAIMED  -> deterministic hedge (fixed substitution table only)
    UNVERIFIABLE -> keep the original sentence and attach an explicit label
    ABSTAIN      -> keep the sentence with an explicit label (no claim is made
                    on a move whose moved piece hangs next ply for >=300 cp)

Contract notes
- Pure functions, no global state, no network, no new dependency beyond
  ``chess`` (already required by C3X). Fail-open: ``guard_explanation`` never
  raises; an internal error is recorded in ``error`` and the original text (or
  the deterministic ``report["explanation"]`` fallback) is returned.
- Scope is the supplied report only. The guard does not re-run the engine and
  does not certify chess truth beyond the report's evidence paths.
- Pattern-based extraction is deliberately conservative: an unmatched sentence
  is UNVERIFIABLE (kept with a label), never silently deleted. Hedging only
  uses the fixed table below; an overclaim without a hedge rule is downgraded
  to UNVERIFIABLE instead of being rewritten.
- ``residual_error_rate`` stays ``None`` until a blind gold-label measurement
  is run; see docs/research/CLAIM_GUARD.md. No accuracy number is asserted.
- Claim predicates align with the R4 symbolic atom vocabulary where they
  overlap (legal_move, move_is_capture, move_gives_check, piece_on_square,
  square_attacked_by) and extend it for report-level evidence.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import chess

from c3x_claim_line import bind, board_after, impossible_capture
from c3x_claim_pin import pin_target, relative_pin

SCHEMA = "c3x-claim-guard-v1"
LOG_SCHEMA = "c3x-claim-guard-log-v1"
GUARD_VERSION = "0.1.0"
RESIDUAL_PROTOCOL = "UNMEASURED — see docs/research/CLAIM_GUARD.md"
VERIFIER = "c3x_claim_guard:" + GUARD_VERSION + "+python-chess"
VERDICTS = ("SUPPORTED", "REFUTED", "OVERCLAIMED", "UNVERIFIABLE", "ABSTAIN")
THRESHOLDS = {
    "equal_cp": 50,            # |cp| below this is read as "equal"
    "blunder_cp": 300,         # evaluation drop needed before "blunder" is supported
    "eval_tolerance_cp": 1,    # +0.88 <-> 88cp (0.01 pawn)
    "material_tolerance_cp": 1,
}
_PIECE_CP = {chess.PAWN: 100, chess.KNIGHT: 300, chess.BISHOP: 300,
             chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0}

_CENTER = (chess.D4, chess.E4, chess.D5, chess.E5)
_PIECE_KO = {"폰": chess.PAWN, "나이트": chess.KNIGHT, "비숍": chess.BISHOP,
             "룩": chess.ROOK, "퀸": chess.QUEEN, "킹": chess.KING}
_PIECE_EN = {"pawn": chess.PAWN, "knight": chess.KNIGHT, "bishop": chess.BISHOP,
             "rook": chess.ROOK, "queen": chess.QUEEN, "king": chess.KING}
_PIECE_NAMES = r"(?:폰|나이트|비숍|룩|퀸|킹|pawn|knight|bishop|rook|queen|king)"
_MOVE_PAT = (r"(?:O-O-O|O-O|[KQRBN][a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?[+#]?"
             r"|[a-h]x[a-h][1-8](?:=[QRBN])?[+#]?"
             r"|[a-h][1-8][a-h][1-8][qrbn]?|[a-h][1-8](?:=[QRBN])?[+#]?)")
_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9])(" + _MOVE_PAT + r")(?![A-Za-z0-9])")

# Fixed deterministic hedge table. No new chess fact is introduced here.
_HEDGE_RULES = (
    (r"반드시\s*두어야\s*합니다", "두는 편이 좋습니다"),
    (r"반드시\s*둬야\s*합니다", "두는 편이 좋습니다"),
    (r"반드시\s*해야\s*합니다", "하는 편이 좋습니다"),
    (r"반드시\s*([가-힣]+?)어야\s*합니다", r"\1는 편이 좋습니다"),
    (r"반드시\s*([가-힣]+?)아야\s*합니다", r"\1는 편이 좋습니다"),
    (r"반드시\s*([가-힣]+?)해야\s*합니다", r"\1하는 편이 좋습니다"),
    (r"틀림없이\s*", ""),
    (r"확실히\s*", ""),
    (r"무조건\s*", ""),
    (r"꼭\s*", ""),
    (r"완벽한\s*수", "추천 후보"),
    (r"최선의\s*수", "유력한 후보"),
    (r"최고의\s*수", "유력한 후보"),
    (r"최선수", "유력한 후보"),
    (r"유일한\s*수", "추천수"),
    (r"\bonly\s+move\b", "one recommended move"),
    (r"\bmust\s+play\b", "should play"),
    (r"\bmust\b", "should"),
    (r"\balways\b", "in the sampled replies"),
    (r"\bproves?\b", "is consistent with"),
)
_HEDGE_COMPILED = tuple((re.compile(p, re.I), r) for p, r in _HEDGE_RULES)

_KO_ENDINGS = ("습니다", "입니다", "합니다", "됩니다", "아닙니다", "보입니다",
               "관측됩니다", "어렵습니다", "옵니다", "줍니다", "같습니다")

# PolyWDL evidence bridge rules (gated on an explicit ``polywdl`` context).
POLYWDL_BRIDGE_SCHEMA = "c3x-polywdl-bridge-v1"
POLYWDL_ENGINE_TRACK = "pinned_sf"
POLYWDL_BOOK_TRACK = "master_frequency"
POLYWDL_UNIQUE_MAX_ENTROPY_BITS = 1.0
_SUPERLATIVE_UNIQUE_RE = re.compile(
    r"유일한\s*수|유일(?:하다|한|하게)|유일한\s*정답|only\s+move|\bunique\b", re.I)
_SUPERLATIVE_THEORY_RE = re.compile(
    r"이론상\s*정석|이론상|정석|이론(?:적)?\s*(?:라인|변화)|\btheor(?:y|etical)\b|main\s*line\s*theory", re.I)
_SUPERLATIVE_BEST_RE = re.compile(
    r"최선수|최선의\s*수|최고의\s*수|완벽한\s*수|최선(?:책|이다|입니다)|"
    r"\bbest\s+move\b|\bperfect\s+move\b|\bstrongest\s+move\b", re.I)
_ENGINE_BACKING_RE = re.compile(
    r"엔진(?:이|은|는|의)?\s*(?:이\s*수를\s*)?(?:지지|추천|확인|뒷받침|보증|증명|보여)|"
    r"(?:stockfish|스톡피시|스톡피쉬|sf)(?:가|는|이)?\s*(?:이\s*수를\s*)?"
    r"(?:지지|추천|확인|뒷받침|보증|증명|보여)|"
    r"\bengine\s+(?:supports?|confirms?|backs?|recommends?|proves?|shows?\s+support)", re.I)
_TACTIC_DOMAIN_RE = re.compile(
    r"포크|핀|스큐어|체크메이트|메이트|캡처|포획|위협|전술|\bfork\b|\bpin\b|\bskewer\b|"
    r"\bmate\b|\btactic", re.I)
_STRATEGY_DOMAIN_RE = re.compile(
    r"전개|중앙|킹\s*안전|폰\s*구조|기물\s*활동|예방|프로필락시스|계획|전략|"
    r"develop|center|centre|king\s*safety|pawn\s*structure|activity|prophylaxis|plan|strateg", re.I)


# --------------------------------------------------------------------------- #
# small utilities
# --------------------------------------------------------------------------- #
def _sha_text(text):
    if not isinstance(text, str):
        return None
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _report_sha(report):
    try:
        blob = json.dumps(report, sort_keys=True, ensure_ascii=False,
                          separators=(",", ":"), allow_nan=False, default=str)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()
    except Exception:
        return None


def _safe_get(obj, key, default=None):
    try:
        return obj.get(key, default)
    except Exception:
        return default


def _piece_type(word):
    if not word:
        return None
    w = word.lower()
    if word in _PIECE_KO:
        return _PIECE_KO[word]
    return _PIECE_EN.get(w)


def _piece_label_ko(pt):
    for k, v in _PIECE_KO.items():
        if v == pt:
            return k
    return None


def _board_from_report(report):
    """Rebuild the root board exactly as the product request contract does."""
    try:
        fen = report.get("fen")
        history = report.get("history")
        if not isinstance(fen, str):
            return None
        try:
            expected = chess.Board(fen)
        except Exception:
            return None
        if history is None:
            return expected
        if not isinstance(history, (list, tuple)) or len(history) > 400:
            return None
        if len(history) == 0:
            # Product reports keep history=[] for a custom-FEN root.
            return expected
        board = chess.Board()
        for token in history:
            move = chess.Move.from_uci(token)
            if board.is_game_over(claim_draw=False) or move not in board.legal_moves:
                return None
            board.push(move)
        if board.fen(en_passant="legal") != expected.fen(en_passant="legal"):
            return None
        return board
    except Exception:
        return None


def _resolve_move(board, token):
    """Return (chess.Move, canonical SAN) for a UCI/SAN token or (None, None)."""
    if board is None or not isinstance(token, str) or not token:
        return None, None
    t = token.strip().rstrip("!?")
    core = t.rstrip("+#")
    if len(core) in (4, 5) and core[0] in "abcdefgh" and core[2] in "abcdefgh":
        try:
            move = chess.Move.from_uci(core)
            if move in board.legal_moves:
                return move, board.san(move)
        except Exception:
            pass
    try:
        move = board.parse_san(core)
        if move in board.legal_moves:
            return move, board.san(move)
    except Exception:
        pass
    return None, None


def _is_strong_token(token):
    if not token:
        return False
    if token.startswith("O-O"):
        return True
    if token[0] in "KQRBN" or "x" in token or "+" in token or "#" in token:
        return True
    return len(token) == 5 and token[4] in "qrbn" and token[0] in "abcdefgh"


def _move_tokens(sentence, board):
    rows = []
    for m in _TOKEN_RE.finditer(sentence):
        tok = m.group(1)
        move, san = _resolve_move(board, tok)
        if move is not None:
            rows.append({"token": tok, "move": move, "san": san, "legal": True,
                         "start": m.start(), "end": m.end()})
        elif _is_strong_token(tok):
            rows.append({"token": tok, "move": None, "san": None, "legal": False,
                         "start": m.start(), "end": m.end()})
    return rows


def split_sentences(text):
    """Split a draft into sentence strings, preserving order and content.

    Decimal points (+0.88), SAN ellipses (17...Ng4) and SAN annotations (?!)
    are not boundaries. Korean sentence endings without punctuation are split
    only when followed by whitespace.
    """
    if not isinstance(text, str):
        return []
    out, buf = [], []
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        if ch == "\r":
            i += 1
            continue
        if ch == "\n":
            seg = "".join(buf).strip()
            if seg:
                out.append(seg)
            buf = []
            i += 1
            continue
        buf.append(ch)
        if ch in ".?!":
            prev = text[i - 1] if i > 0 else ""
            nxt = text[i + 1] if i + 1 < n else ""
            if ch == ".":
                if prev.isdigit() and nxt.isdigit():
                    i += 1
                    continue
                if nxt == "." or prev == ".":
                    i += 1
                    continue
                if nxt.isdigit():
                    i += 1
                    continue
            if ch == "?" and nxt in "!?":
                i += 1
                continue
            if ch == "!" and nxt in "?!":
                i += 1
                continue
            if nxt == "" or nxt.isspace() or nxt in "\"'”’)]}":
                seg = "".join(buf).strip()
                if seg:
                    out.append(seg)
                buf = []
                i += 1
                continue
            i += 1
            continue
        if ch in "다요" and i + 1 < n and text[i + 1].isspace():
            cur = "".join(buf)
            if any(cur.endswith(e) for e in _KO_ENDINGS):
                seg = cur.strip()
                if seg:
                    out.append(seg)
                buf = []
        i += 1
    seg = "".join(buf).strip()
    if seg:
        out.append(seg)
    return out


# --------------------------------------------------------------------------- #
# claim verification
# --------------------------------------------------------------------------- #
_DEFAULT_EVIDENCE_PATH = {
    "best_move": "best", "move_legal": "board", "capture": "board", "check": "board",
    "mate": "board", "mate_score": "recommendation_score",
    "evaluation_value": "recommendation_score.cp",
    "evaluation_sign": "recommendation_score",
    "candidate_compare": "candidates[*].score",
    "material_change": "candidates[0].main.material_delta",
    "attack_target": "candidates[0].main.targets",
    "piece_attacks": "board", "fork": "board", "pin": "board", "file_opened": "board",
    "bishop_geometry": "board", "defender_count": "board", "pawn_direction": "board",
    "center_control": "board", "development": "board", "turn_to_move": "board",
    "coverage_universal": "candidates[0].replies", "reply_count": "candidates[0].replies",
    "move_quality": "candidates[*].score", "move_hangs": "board",
}


def _base_claim(kind, span, predicate, evidence_path=None):
    return {
        "kind": kind, "span": span[:160], "predicate": predicate or kind,
        "expected": None, "observed": None, "status": "UNVERIFIABLE",
        "reason": None, "label": None,
        "evidence_path": evidence_path or _DEFAULT_EVIDENCE_PATH.get(kind),
        "verifier": VERIFIER, "evidence_ref": None,
    }


def _set(claim, status, expected, observed, ref, reason=None, label=None):
    claim["status"] = status
    claim["expected"] = expected
    claim["observed"] = observed
    claim["evidence_ref"] = ref
    claim["reason"] = reason
    claim["label"] = label
    return claim


def _board_ref(board, kind, uci=None, recompute=None):
    ref = {"kind": kind, "recompute": recompute or {}}
    if board is not None:
        ref["fen_before"] = board.fen(en_passant="fen")
    if uci is not None:
        ref["uci"] = uci
    return ref


def _material_cp(board, color):
    own = sum(_PIECE_CP[p.piece_type] for p in board.piece_map().values() if p.color == color)
    foe = sum(_PIECE_CP[p.piece_type] for p in board.piece_map().values() if p.color != color)
    return own - foe


def _hang_info(board, move):
    """Independent one-ply board fact: is the moved piece taken next ply for >=300 cp?

    Tries every legal opponent capture of the moved piece, then the mover's
    best immediate recapture on that square.  Engine-free and report-free.
    """
    mover = board.turn
    after = board.copy(stack=False)
    after.push(move)
    base = _material_cp(board, mover)
    worst, capture = 0, None
    for reply in after.legal_moves:
        if reply.to_square != move.to_square or not after.is_capture(reply):
            continue
        taken = after.copy(stack=False)
        taken.push(reply)
        outcome = _material_cp(taken, mover)
        for recapture in taken.legal_moves:
            if recapture.to_square == move.to_square and taken.is_capture(recapture):
                back = taken.copy(stack=False)
                back.push(recapture)
                outcome = max(outcome, _material_cp(back, mover))
        drop = outcome - base
        if drop < worst:
            worst, capture = drop, after.san(reply)
    return {"hangs": worst <= -THRESHOLDS["blunder_cp"], "drop_cp": worst, "capture": capture}


def _score_of(report, report_key):
    score = None
    if report_key == "recommendation_score":
        score = report.get("recommendation_score")
        if not isinstance(score, dict):
            cands = report.get("candidates") or []
            if cands and isinstance(cands[0], dict):
                score = cands[0].get("score")
    if not isinstance(score, dict):
        return None
    return {"cp": score.get("cp"), "mate": score.get("mate"),
            "bound": score.get("bound", "none"), "depth": score.get("depth")}


def _candidate_list(report):
    cands = report.get("candidates")
    return [c for c in cands if isinstance(c, dict)] if isinstance(cands, list) else []


def _find_candidate(report, move, san):
    for idx, cand in enumerate(_candidate_list(report)):
        if not isinstance(cand, dict):
            continue
        if move is not None and cand.get("uci") == move.uci():
            return cand
        if san is not None and cand.get("san") == san:
            return cand
    return None


def _extract_best_move(s, tokens):
    m = re.search(r"(?:추천수|추천\s*착수)\s*(?:는|은)?\s*[:=]?\s*(?P<tok>O-O-O|O-O|[A-Za-z][A-Za-z0-9+#=-]*)", s)
    if not m:
        m = re.search(r"\bbest\s+move\s*(?:is|:|=)\s*(?P<tok>O-O-O|O-O|[A-Za-z][A-Za-z0-9+#=-]*)", s, re.I)
    if not m or not m.group("tok"):
        return None, False
    tok = m.group("tok").strip()
    return {"kind": "best_move", "span": m.group(0), "predicate": "best_move_equals",
            "token": tok}, True


def _extract_move_legal(s):
    m = re.search(r"(?P<tok>" + _MOVE_PAT + r")\s*(?:은|는|이|가|is|are)?\s*"
                  r"(?P<kw>합법(?:적인)?\s*수|합법수|불법\s*수|불법|\blegal\b|\billegal\b)", s, re.I)
    if not m:
        return None
    kw = m.group("kw")
    asserted_legal = not bool(re.search(r"불법|illegal", kw, re.I))
    return {"kind": "move_legal", "span": m.group(0), "predicate": "move_is_legal",
            "token": m.group("tok"), "asserted_legal": asserted_legal}


def _first_piece_word(s):
    m = re.search(_PIECE_NAMES, s, re.I)
    return m.group(0) if m else None


def _polywdl_ctx(polywdl):
    if isinstance(polywdl, dict) and polywdl.get("schema") == POLYWDL_BRIDGE_SCHEMA:
        return polywdl
    return None


def _resolve_subject_uci(board, token):
    if token is None or board is None:
        return None
    move, _ = _resolve_move(board, token)
    return move.uci() if move is not None else None


def _commentary_domain(sentence, scope):
    if scope == "theory":
        return "opening_theory"
    if _TACTIC_DOMAIN_RE.search(sentence):
        return "middlegame_tactic"
    if _STRATEGY_DOMAIN_RE.search(sentence):
        return "middlegame_strategy"
    return "general"


def _extract_polywdl_claims(sentence, board, report, polywdl):
    """Claims that are judged only against an explicit PolyWDL bridge context."""
    claims = []
    tokens = _move_tokens(sentence, board)
    move_tok = next((t for t in tokens if t["legal"]), None)
    if move_tok is None and tokens:
        move_tok = tokens[0]
    for scope, pattern in (("unique", _SUPERLATIVE_UNIQUE_RE),
                           ("theory", _SUPERLATIVE_THEORY_RE),
                           ("best", _SUPERLATIVE_BEST_RE)):
        match = pattern.search(sentence)
        if not match:
            continue
        claims.append({
            "kind": "superlative_claim", "span": match.group(0),
            "predicate": "polywdl_superlative_" + scope, "scope": scope,
            "domain": _commentary_domain(sentence, scope),
            "token": move_tok["token"] if move_tok else None,
            "evidence_path": "polywdl." + ("book" if scope == "theory" else "eval"),
        })
    engine = _ENGINE_BACKING_RE.search(sentence)
    if engine:
        claims.append({
            "kind": "engine_backing", "span": engine.group(0),
            "predicate": "engine_backing_track_matches",
            "token": move_tok["token"] if move_tok else None,
            "evidence_path": "polywdl.track",
        })
    return claims


def _verify_superlative(claim, board, report, polywdl):
    out = _base_claim(claim["kind"], claim.get("span", ""), claim.get("predicate"),
                      claim.get("evidence_path"))
    out["scope"] = claim.get("scope")
    out["domain"] = claim.get("domain")
    out["subject_move"] = claim.get("token")
    scope = claim.get("scope")
    ctx = _polywdl_ctx(polywdl)
    if ctx is None:
        return _set(out, "UNVERIFIABLE", {"polywdl_context": False}, {"scope": scope},
                    None, "NO_POLYWDL_CONTEXT", "MISSING_EVIDENCE")
    if ctx.get("evidence_status") == "rejected":
        return _set(out, "REFUTED", {"evidence_status": "ok"},
                    {"evidence_status": "rejected", "rejected": ctx.get("rejected")},
                    {"kind": "polywdl", "rejected": ctx.get("rejected")},
                    "REJECTED_POLYWDL_EVIDENCE")
    ref = {"kind": "polywdl", "context_sha256": ctx.get("context_sha256"),
           "source_track": ctx.get("primary_track"), "scope": scope}
    subject = _resolve_subject_uci(board, claim.get("token"))
    if scope == "theory":
        book = ctx.get("book")
        if not isinstance(book, dict):
            return _set(out, "UNVERIFIABLE", {"book_evidence": None},
                        {"scope": "theory", "subject": claim.get("token")}, ref,
                        "THEORY_CLAIM_WITHOUT_BOOK", "UNVERIFIABLE_CLAIM")
        if not book.get("in_book"):
            return _set(out, "REFUTED", {"in_book": True}, {"in_book": False}, ref,
                        "OUT_OF_BOOK_THEORY")
        entries = [e for e in (book.get("entries") or []) if isinstance(e, dict)]
        moves = {e.get("move"): e for e in entries}
        if subject is None:
            return _set(out, "UNVERIFIABLE", {"book_moves": sorted(moves)},
                        {"scope": "theory", "subject": None}, ref,
                        "NO_MOVE_SUBJECT", "UNVERIFIABLE_CLAIM")
        if subject not in moves:
            return _set(out, "REFUTED", {"book_moves": sorted(moves)},
                        {"scope": "theory", "subject": subject}, ref, "MOVE_NOT_IN_BOOK")
        return _set(out, "SUPPORTED",
                    {"in_book": True, "book_moves": sorted(moves),
                     "book_share": moves[subject].get("share")},
                    {"scope": "theory", "subject": subject}, ref)
    ev = ctx.get("eval")
    if not isinstance(ev, dict) or not ev.get("candidates"):
        return _set(out, "UNVERIFIABLE", {"eval_candidates": None},
                    {"scope": scope, "subject": claim.get("token")}, ref,
                    "NO_ENGINE_EVAL_EVIDENCE", "MISSING_EVIDENCE")
    candidates = [c for c in (ev.get("candidates") or []) if isinstance(c, dict)]
    top = candidates[0]
    near = ctx.get("near_alternatives")
    entropy = ctx.get("entropy_bits")
    high_entropy = entropy is not None and entropy > POLYWDL_UNIQUE_MAX_ENTROPY_BITS
    expected = {"scope": scope, "near_alternatives": near,
                "near_alt_thresholds": {"delta_u": 5.0, "delta_cp": 150},
                "entropy_bits": entropy, "top_move": top.get("move"),
                "full_legal_coverage": bool(ev.get("full_legal_coverage")),
                "source_track": ctx.get("primary_track")}
    observed = {"scope": scope, "subject": subject}
    if subject is not None:
        subject_cand = next((c for c in candidates if c.get("move") == subject), None)
        if subject_cand is None:
            if ev.get("full_legal_coverage"):
                return _set(out, "REFUTED", expected, observed, ref,
                            "CLAIMED_MOVE_NOT_IN_EVIDENCE")
            return _set(out, "UNVERIFIABLE", expected, observed, ref,
                        "SUBJECT_NOT_EVALUATED", "MISSING_EVIDENCE")
        if subject_cand is not top:
            return _set(out, "REFUTED", expected, observed, ref, "NOT_TOP_CANDIDATE")
    if scope == "unique":
        near_exists = isinstance(near, int) and near >= 2
        if near_exists or high_entropy:
            reason = "NEAR_ALTERNATIVE_EXISTS" if near_exists else "HIGH_ENTROPY_ALTERNATIVE"
            return _set(out, "REFUTED", expected, observed, ref, reason)
        if ev.get("full_legal_coverage") and near == 1:
            return _set(out, "SUPPORTED", expected, observed, ref)
        return _set(out, "OVERCLAIMED", expected, observed, ref, "UNIQUENESS_NOT_ESTABLISHED")
    if isinstance(near, int) and near >= 2:
        return _set(out, "OVERCLAIMED", expected, observed, ref, "NEAR_ALTERNATIVE_EXISTS")
    return _set(out, "SUPPORTED", expected, observed, ref)


def _verify_engine_backing(claim, polywdl):
    out = _base_claim(claim["kind"], claim.get("span", ""), claim.get("predicate"),
                      claim.get("evidence_path"))
    ctx = _polywdl_ctx(polywdl)
    if ctx is None:
        return _set(out, "UNVERIFIABLE", {"polywdl_context": False}, {"asserted": claim.get("span")},
                    None, "NO_POLYWDL_CONTEXT", "MISSING_EVIDENCE")
    if ctx.get("evidence_status") == "rejected":
        return _set(out, "REFUTED", {"evidence_status": "ok"},
                    {"evidence_status": "rejected", "rejected": ctx.get("rejected")},
                    {"kind": "polywdl", "rejected": ctx.get("rejected")},
                    "REJECTED_POLYWDL_EVIDENCE")
    track = ctx.get("primary_track")
    ref = {"kind": "polywdl_track", "context_sha256": ctx.get("context_sha256"),
           "source_track": track, "tracks": ctx.get("tracks")}
    ev = ctx.get("eval") or {}
    expected = {"engine_backed": True, "required_track": POLYWDL_ENGINE_TRACK}
    observed = {"source_track": track, "tracks": ctx.get("tracks"),
                "engine_name": ev.get("engine_name"), "engine_version": ev.get("engine_version"),
                "depth": ev.get("depth")}
    if track == POLYWDL_ENGINE_TRACK:
        return _set(out, "SUPPORTED", expected, observed, ref)
    if track in ("lichess_cloud", POLYWDL_BOOK_TRACK):
        return _set(out, "REFUTED", expected, observed, ref, "TRACK_CONFUSION")
    return _set(out, "UNVERIFIABLE", expected, observed, ref,
                "NO_ENGINE_TRACK", "MISSING_EVIDENCE")


def _verify_claim(claim, board, report, polywdl=None):
    kind = claim["kind"]
    out = _base_claim(kind, claim.get("span", ""), claim.get("predicate"),
                      claim.get("evidence_path"))

    if kind == "best_move":
        tok = claim["token"]
        best = report.get("best")
        best_cand = next((c for c in _candidate_list(report) if c.get("uci") == best), None)
        best_san = best_cand.get("san") if isinstance(best_cand, dict) else None
        if board is None:
            uci = None
            try:
                uci = chess.Move.from_uci(tok.rstrip("+#").rstrip("!?")).uci()
            except Exception:
                uci = None
            expected = {"best_uci": best, "best_san": best_san}
            observed = {"uci": uci, "san": tok}
            ref = {"kind": "engine_eval", "evidence_path": "best", "recompute": {"best": best}}
            if uci is None or best is None:
                return _set(out, "UNVERIFIABLE", expected, observed, ref,
                            "BOARD_UNAVAILABLE", "MISSING_EVIDENCE")
            if uci == best:
                return _set(out, "SUPPORTED", expected, observed, ref)
            return _set(out, "REFUTED", expected, observed, ref, "DIFFERENT_FROM_REPORT_BEST")
        move, san = _resolve_move(board, tok)
        expected = {"best_uci": best, "best_san": best_san}
        observed = {"uci": move.uci() if move else None, "san": san if san else tok}
        ref = {"kind": "engine_eval", "evidence_path": "best", "recompute": {"best": best}}
        if move is None:
            return _set(out, "REFUTED", expected, observed, ref, "UNRESOLVABLE_BEST_MOVE_TOKEN")
        if best is not None and move.uci() == best:
            return _set(out, "SUPPORTED", expected, observed, ref)
        return _set(out, "REFUTED", expected, observed, ref, "DIFFERENT_FROM_REPORT_BEST")
    out["evidence_path"] = out["evidence_path"] or "best"

    if kind == "move_legal":
        tok = claim["token"]
        asserted = claim["asserted_legal"]
        if board is None:
            return _set(out, "UNVERIFIABLE", None, {"claimed_legal": asserted}, None,
                        "BOARD_UNAVAILABLE", "MISSING_EVIDENCE")
        move, san = _resolve_move(board, tok)
        observed_legal = move is not None
        expected = {"move": tok, "legal": observed_legal}
        observed = {"move": tok, "legal": asserted}
        ref = _board_ref(board, "move_legality", move.uci() if move else None,
                         {"legal": observed_legal})
        if observed_legal == asserted:
            return _set(out, "SUPPORTED", expected, observed, ref)
        return _set(out, "REFUTED", expected, observed, ref, "LEGALITY_MISMATCH")
    out["evidence_path"] = out["evidence_path"] or "board"

    if kind == "capture":
        tok = claim["token"]
        asserted = claim.get("asserted", True)
        if board is None:
            return _set(out, "UNVERIFIABLE", None, {"claims_capture": asserted}, None,
                        "BOARD_UNAVAILABLE", "MISSING_EVIDENCE")
        move, san = _resolve_move(board, tok)
        if move is None:
            return _set(out, "REFUTED", {"legal": False}, {"claims_capture": asserted}, None,
                        "MOVE_NOT_LEGAL_OR_UNRESOLVED")
        is_cap = board.is_capture(move)
        victim_sq = move.to_square
        victim = board.piece_at(victim_sq)
        expected = {"move": move.uci(), "is_capture": is_cap,
                    "victim_square": chess.square_name(victim_sq) if is_cap else None,
                    "victim_piece": _piece_label_ko(victim.piece_type) if (is_cap and victim) else None}
        observed = {"claims_capture": asserted}
        if claim.get("victim_square") is not None:
            observed["victim_square"] = claim["victim_square"]
        if claim.get("victim_piece") is not None:
            observed["victim_piece"] = claim["victim_piece"]
        ref = _board_ref(board, "board_state", move.uci(),
                         {"is_capture": is_cap, "victim_square": chess.square_name(victim_sq) if is_cap else None})
        if is_cap != asserted:
            reason = "NOT_A_CAPTURE" if asserted else "IS_A_CAPTURE"
            return _set(out, "REFUTED", expected, observed, ref, reason)
        if asserted:
            if claim.get("victim_square") is not None and claim["victim_square"] != chess.square_name(victim_sq):
                return _set(out, "REFUTED", expected, observed, ref, "VICTIM_SQUARE_MISMATCH")
            if claim.get("victim_piece") is not None and victim is not None:
                if _piece_type(claim["victim_piece"]) != victim.piece_type:
                    return _set(out, "REFUTED", expected, observed, ref, "VICTIM_PIECE_MISMATCH")
        return _set(out, "SUPPORTED", expected, observed, ref)
    out["evidence_path"] = out["evidence_path"] or "board"

    if kind == "check":
        tok = claim["token"]
        asserted = claim.get("asserted", True)
        if board is None:
            return _set(out, "UNVERIFIABLE", None, {"claims_check": asserted}, None,
                        "BOARD_UNAVAILABLE", "MISSING_EVIDENCE")
        move, san = _resolve_move(board, tok)
        if move is None:
            return _set(out, "REFUTED", {"legal": False}, {"claims_check": asserted}, None,
                        "MOVE_NOT_LEGAL_OR_UNRESOLVED")
        gives = board.gives_check(move)
        expected = {"move": move.uci(), "gives_check": gives}
        observed = {"claims_check": asserted}
        ref = _board_ref(board, "move_legality", move.uci(), {"gives_check": gives})
        if gives == asserted:
            return _set(out, "SUPPORTED", expected, observed, ref)
        return _set(out, "REFUTED", expected, observed, ref,
                    "NOT_CHECK" if asserted else "IS_CHECK")
    out["evidence_path"] = out["evidence_path"] or "board"

    if kind == "mate":
        tok = claim["token"]
        asserted = claim.get("asserted", True)
        if board is None:
            return _set(out, "UNVERIFIABLE", None, {"claims_mate": asserted}, None,
                        "BOARD_UNAVAILABLE", "MISSING_EVIDENCE")
        move, san = _resolve_move(board, tok)
        if move is None:
            return _set(out, "REFUTED", {"legal": False}, {"claims_mate": asserted}, None,
                        "MOVE_NOT_LEGAL_OR_UNRESOLVED")
        child = board.copy()
        child.push(move)
        is_mate = child.is_checkmate()
        expected = {"move": move.uci(), "is_checkmate": is_mate}
        observed = {"claims_mate": asserted}
        ref = _board_ref(board, "mate_status", move.uci(), {"is_checkmate": is_mate})
        if is_mate == asserted:
            return _set(out, "SUPPORTED", expected, observed, ref)
        return _set(out, "REFUTED", expected, observed, ref,
                    "NOT_CHECKMATE" if asserted else "IS_CHECKMATE")
    out["evidence_path"] = out["evidence_path"] or "board"

    if kind == "mate_score":
        score = _score_of(report, "recommendation_score")
        n = claim["value"]
        if score is None:
            return _set(out, "UNVERIFIABLE", None, {"mate": n}, None,
                        "MISSING_REPORT_EVIDENCE", "MISSING_EVIDENCE")
        if score["bound"] != "none":
            return _set(out, "UNVERIFIABLE", {"bound": score["bound"]}, {"mate": n},
                        {"kind": "engine_eval", "evidence_path": "recommendation_score"},
                        "BOUNDED_SCORE_AS_DEFINITE", "BOUNDED_SCORE")
        expected = {"mate": score["mate"], "cp": score["cp"]}
        observed = {"mate": n}
        ref = {"kind": "engine_eval", "evidence_path": "recommendation_score",
               "recompute": expected}
        if score["mate"] == n:
            return _set(out, "SUPPORTED", expected, observed, ref)
        return _set(out, "REFUTED", expected, observed, ref, "MATE_SCORE_MISMATCH")
    out["evidence_path"] = out["evidence_path"] or "recommendation_score"

    if kind == "evaluation_value":
        score = _score_of(report, "recommendation_score")
        claim_cp = claim["value_cp"]
        perspective = claim.get("perspective", "stm")
        if score is None:
            return _set(out, "UNVERIFIABLE", None, {"cp": claim_cp}, None,
                        "MISSING_REPORT_EVIDENCE", "MISSING_EVIDENCE")
        if score["bound"] != "none":
            return _set(out, "UNVERIFIABLE", {"bound": score["bound"], "cp": score["cp"]},
                        {"cp": claim_cp},
                        {"kind": "engine_eval", "evidence_path": "recommendation_score.cp"},
                        "BOUNDED_SCORE_AS_DEFINITE", "BOUNDED_SCORE")
        if score["mate"] is not None:
            expected = {"mate": score["mate"], "cp": score["cp"]}
            return _set(out, "REFUTED", expected, {"cp": claim_cp},
                        {"kind": "engine_eval", "evidence_path": "recommendation_score"},
                        "MATE_SCORE_NOT_CP")
        cp = score["cp"]
        if cp is None:
            return _set(out, "UNVERIFIABLE", None, {"cp": claim_cp}, None,
                        "MISSING_REPORT_EVIDENCE", "MISSING_EVIDENCE")
        expected_cp = cp
        if perspective == "white":
            expected_cp = cp if (board is None or board.turn == chess.WHITE) else -cp
        elif perspective == "black":
            expected_cp = cp if (board is None or board.turn == chess.BLACK) else -cp
        expected = {"cp": expected_cp, "perspective": perspective}
        observed = {"cp": claim_cp}
        ref = {"kind": "engine_eval", "evidence_path": "recommendation_score.cp",
               "recompute": {"cp": cp, "bound": score["bound"], "depth": score["depth"]}}
        if abs(claim_cp - expected_cp) <= THRESHOLDS["eval_tolerance_cp"]:
            return _set(out, "SUPPORTED", expected, observed, ref)
        return _set(out, "REFUTED", expected, observed, ref, "EVALUATION_VALUE_MISMATCH")
    out["evidence_path"] = out["evidence_path"] or "recommendation_score.cp"

    if kind == "evaluation_sign":
        score = _score_of(report, "recommendation_score")
        claimed = claim["category"]
        if score is None:
            return _set(out, "UNVERIFIABLE", None, {"category": claimed}, None,
                        "MISSING_REPORT_EVIDENCE", "MISSING_EVIDENCE")
        if score["bound"] != "none":
            return _set(out, "UNVERIFIABLE", {"bound": score["bound"]}, {"category": claimed},
                        {"kind": "engine_eval", "evidence_path": "recommendation_score"},
                        "BOUNDED_SCORE_AS_DEFINITE", "BOUNDED_SCORE")
        turn = board.turn if board is not None else chess.WHITE
        if score["mate"] is not None:
            white_mate = score["mate"] if turn == chess.WHITE else -score["mate"]
            observed = "white_better" if white_mate > 0 else "black_better" if white_mate < 0 else "equal"
        elif score["cp"] is not None:
            white_cp = score["cp"] if turn == chess.WHITE else -score["cp"]
            t = THRESHOLDS["equal_cp"]
            observed = "white_better" if white_cp >= t else "black_better" if white_cp <= -t else "equal"
        else:
            return _set(out, "UNVERIFIABLE", None, {"category": claimed}, None,
                        "MISSING_REPORT_EVIDENCE", "MISSING_EVIDENCE")
        expected = {"category": observed, "cp": score["cp"], "mate": score["mate"],
                    "equal_cp_threshold": THRESHOLDS["equal_cp"]}
        ref = {"kind": "engine_eval", "evidence_path": "recommendation_score",
               "recompute": {"observed_category": observed}}
        if claimed == observed:
            return _set(out, "SUPPORTED", expected, {"category": claimed}, ref)
        return _set(out, "REFUTED", expected, {"category": claimed}, ref, "SIGN_MISMATCH")
    out["evidence_path"] = out["evidence_path"] or "recommendation_score"

    if kind == "candidate_compare":
        if board is None:
            return _set(out, "UNVERIFIABLE", None, None, None, "BOARD_UNAVAILABLE", "MISSING_EVIDENCE")
        a_move, a_san = _resolve_move(board, claim["a"])
        b_move, b_san = _resolve_move(board, claim["b"])
        a_c = _find_candidate(report, a_move, a_san) if a_move else None
        b_c = _find_candidate(report, b_move, b_san) if b_move else None
        if not a_c or not b_c:
            return _set(out, "UNVERIFIABLE", None, {"a": claim["a"], "b": claim["b"]},
                        {"kind": "engine_eval", "evidence_path": "candidates"},
                        "CANDIDATE_NOT_IN_REPORT", "MISSING_EVIDENCE")
        sa, sb = a_c.get("score") or {}, b_c.get("score") or {}
        if sa.get("bound", "none") != "none" or sb.get("bound", "none") != "none":
            return _set(out, "UNVERIFIABLE", {"a_bound": sa.get("bound"), "b_bound": sb.get("bound")},
                        {"a": claim["a"], "b": claim["b"]},
                        {"kind": "engine_eval", "evidence_path": "candidates[*].score"},
                        "BOUNDED_SCORE_AS_DEFINITE", "BOUNDED_SCORE")

        def value(sc):
            if sc.get("mate") is not None:
                return 100000 - 100 * sc["mate"]
            return sc.get("cp") if sc.get("cp") is not None else 0
        va, vb = value(sa), value(sb)
        expected = {"a": a_c.get("uci"), "b": b_c.get("uci"), "a_value": va, "b_value": vb}
        observed = {"a_better": True, "a": claim["a"], "b": claim["b"]}
        ref = {"kind": "engine_eval", "evidence_path": "candidates[*].score",
               "recompute": {"a_score": sa, "b_score": sb}}
        if va > vb:
            return _set(out, "SUPPORTED", expected, observed, ref)
        return _set(out, "REFUTED", expected, observed, ref, "CANDIDATE_ORDER_REVERSED")
    out["evidence_path"] = out["evidence_path"] or "candidates[*].score"

    if kind == "material_change":
        cands = _candidate_list(report)
        target = cands[0] if cands else None
        if claim.get("token") and board is not None:
            mv, san = _resolve_move(board, claim["token"])
            found = _find_candidate(report, mv, san) if mv else None
            if found is not None:
                target = found
        main = (target or {}).get("main") if isinstance(target, dict) else None
        delta = main.get("material_delta") if isinstance(main, dict) else None
        if not isinstance(delta, list) or not delta:
            return _set(out, "UNVERIFIABLE", None, {"claimed_cp": claim.get("claimed_cp")},
                        {"kind": "engine_eval", "evidence_path": "candidates[0].main.material_delta"},
                        "MISSING_REPORT_EVIDENCE", "MISSING_EVIDENCE")
        observed_cp = delta[-1]
        observed = {"final_material_delta_cp": observed_cp, "series": delta}
        ref = {"kind": "engine_eval", "evidence_path": "candidates[0].main.material_delta",
               "recompute": {"final_cp": observed_cp}}
        if claim["mode"] == "value":
            claim_cp = claim["claimed_cp"]
            if abs(claim_cp - observed_cp) <= THRESHOLDS["material_tolerance_cp"]:
                return _set(out, "SUPPORTED", {"material_delta_cp": observed_cp},
                            {"claimed_cp": claim_cp}, ref)
            return _set(out, "REFUTED", {"material_delta_cp": observed_cp},
                        {"claimed_cp": claim_cp}, ref, "MATERIAL_DELTA_MISMATCH")
        sign = claim["sign"]
        if sign > 0 and observed_cp <= 0:
            return _set(out, "REFUTED", {"material_delta_cp": observed_cp},
                        {"claimed_sign": sign}, ref, "NO_MATERIAL_GAIN")
        if sign < 0 and observed_cp >= 0:
            return _set(out, "REFUTED", {"material_delta_cp": observed_cp},
                        {"claimed_sign": sign}, ref, "NO_MATERIAL_LOSS")
        return _set(out, "SUPPORTED", {"material_delta_cp": observed_cp},
                    {"claimed_sign": sign}, ref)
    out["evidence_path"] = out["evidence_path"] or "candidates[0].main.material_delta"

    if kind == "attack_target":
        cands = _candidate_list(report)
        best = cands[0] if cands else None
        if not isinstance(best, dict):
            return _set(out, "UNVERIFIABLE", None, None, None, "MISSING_REPORT_EVIDENCE", "MISSING_EVIDENCE")
        sq, piece = claim["square"], claim.get("piece")
        found = []
        main = best.get("main") or {}
        for step in main.get("targets") or []:
            for t in (step.get("targets") or []) if isinstance(step, dict) else []:
                if isinstance(t, dict):
                    found.append((t.get("square"), t.get("piece")))
        for plan in best.get("shared_plans") or []:
            if isinstance(plan, dict):
                found.append((plan.get("square"), plan.get("piece")))
        for t in best.get("recurring_targets") or []:
            if isinstance(t, dict):
                found.append((t.get("square"), t.get("piece")))
        repeated = best.get("repeated")
        if isinstance(repeated, dict):
            for t in repeated.get("targets") or []:
                if isinstance(t, dict):
                    found.append((t.get("square"), t.get("piece")))
        want_piece = _piece_type(piece) if piece else None
        observed_set = sorted({(s, p) for s, p in found if s}, key=lambda x: (x[0], str(x[1])))
        hit = any(s == sq and (want_piece is None or _piece_type(p) == want_piece)
                  for s, p in found)
        expected = {"targets": [{"square": s, "piece": p} for s, p in observed_set]}
        observed = {"square": sq, "piece": piece}
        ref = {"kind": "attack_map", "evidence_path": "candidates[0].main.targets",
               "recompute": {"matched": hit}}
        if hit:
            return _set(out, "SUPPORTED", expected, observed, ref)
        return _set(out, "REFUTED", expected, observed, ref, "TARGET_NOT_IN_REPORT")
    out["evidence_path"] = out["evidence_path"] or "candidates[0].main.targets"

    if kind == "piece_attacks":
        if board is None:
            return _set(out, "UNVERIFIABLE", None, None, None, "BOARD_UNAVAILABLE", "MISSING_EVIDENCE")
        move = None
        try:
            if claim.get("subject_square") is not None:
                from_sq = chess.parse_square(claim["subject_square"])
            else:
                move, san = _resolve_move(board, claim["token"])
                if move is None:
                    return _set(out, "REFUTED", {"legal": False}, {"token": claim["token"]}, None,
                                "MOVE_NOT_LEGAL_OR_UNRESOLVED")
                from_sq = move.to_square
        except Exception:
            return _set(out, "UNVERIFIABLE", None, None, None, "MISSING_EVIDENCE", "MISSING_EVIDENCE")
        subject_sq = chess.square_name(from_sq)
        try:
            target_sq = chess.parse_square(claim["target_square"])
        except Exception:
            return _set(out, "UNVERIFIABLE", None, None, None, "MISSING_EVIDENCE", "MISSING_EVIDENCE")
        work = board.copy()
        if move is not None:
            work.push(move)
        attacker = work.piece_at(from_sq)
        if attacker is None:
            return _set(out, "REFUTED", {"attacker_present": False},
                        {"subject": subject_sq, "target": claim["target_square"]}, None,
                        "NO_ATTACKER_ON_SUBJECT_SQUARE")
        if claim.get("subject_piece") is not None and _piece_type(claim["subject_piece"]) != attacker.piece_type:
            return _set(out, "REFUTED", {"subject_piece": _piece_label_ko(attacker.piece_type)},
                        {"subject_piece": claim["subject_piece"]}, None, "SUBJECT_PIECE_MISMATCH")
        attacked = target_sq in work.attacks(from_sq)
        target_piece_ok = True
        target_piece = work.piece_at(target_sq)
        if claim.get("target_piece") is not None:
            target_piece_ok = (target_piece is not None and
                               _piece_type(claim["target_piece"]) == target_piece.piece_type)
        expected = {"subject_square": subject_sq, "target_square": claim["target_square"],
                    "attacks": attacked, "target_piece_present": target_piece is not None if claim.get("target_piece") else None}
        observed = {"claims_attack": True, "target_square": claim["target_square"]}
        ref = _board_ref(board, "attack_map", move.uci() if move else None,
                         {"attacker_square": subject_sq, "target_square": claim["target_square"],
                          "attacks": attacked})
        if attacked and target_piece_ok:
            return _set(out, "SUPPORTED", expected, observed, ref)
        reason = "TARGET_SQUARE_NOT_ATTACKED" if not attacked else "TARGET_PIECE_MISMATCH"
        return _set(out, "REFUTED", expected, observed, ref, reason)
    out["evidence_path"] = out["evidence_path"] or "board"

    if kind == "fork":
        if board is None:
            return _set(out, "UNVERIFIABLE", None, None, None, "BOARD_UNAVAILABLE", "MISSING_EVIDENCE")
        move, san = _resolve_move(board, claim["token"])
        if move is None:
            return _set(out, "REFUTED", {"legal": False}, {"token": claim["token"]}, None,
                        "MOVE_NOT_LEGAL_OR_UNRESOLVED")
        work = board.copy()
        work.push(move)
        hit = work.piece_at(move.to_square)
        attacker_sq = move.to_square
        checks = []
        for sq_name, piece_name in ((claim["sq1"], claim.get("piece1")),
                                    (claim["sq2"], claim.get("piece2"))):
            try:
                sq = chess.parse_square(sq_name)
            except Exception:
                checks.append({"square": sq_name, "attacked": False, "piece_ok": False})
                continue
            attacked = sq in work.attacks(attacker_sq)
            piece_ok = True
            if piece_name:
                p = work.piece_at(sq)
                piece_ok = p is not None and _piece_type(piece_name) == p.piece_type
            checks.append({"square": sq_name, "attacked": attacked, "piece_ok": piece_ok})
        ok = all(c["attacked"] and c["piece_ok"] for c in checks)
        expected = {"move": move.uci(), "double_attack": checks}
        observed = {"claims_fork": True, "squares": [claim["sq1"], claim["sq2"]]}
        ref = _board_ref(board, "attack_map", move.uci(), {"double_attack": checks})
        if ok and hit is not None:
            return _set(out, "SUPPORTED", expected, observed, ref)
        return _set(out, "REFUTED", expected, observed, ref, "NOT_A_DOUBLE_ATTACK")
    out["evidence_path"] = out["evidence_path"] or "board"

    if kind == "pin":
        if board is None:
            return _set(out, "UNVERIFIABLE", None, None, None, "BOARD_UNAVAILABLE", "MISSING_EVIDENCE")
        try:
            sq = chess.parse_square(claim["square"])
        except Exception:
            return _set(out, "UNVERIFIABLE", None, None, None, "MISSING_EVIDENCE", "MISSING_EVIDENCE")
        piece = board.piece_at(sq)
        asserted = claim["asserted_pinned"]
        if piece is None:
            return _set(out, "REFUTED", {"piece_on_square": None},
                        {"square": claim["square"], "claimed_pinned": asserted}, None,
                        "NO_PIECE_ON_SQUARE")
        if claim.get("piece") is not None and _piece_type(claim["piece"]) != piece.piece_type:
            return _set(out, "REFUTED", {"piece": _piece_label_ko(piece.piece_type)},
                        {"piece": claim["piece"]}, None, "PIECE_MISMATCH")
        pinned = bool(board.is_pinned(piece.color, sq))
        expected = {"square": claim["square"], "piece": _piece_label_ko(piece.piece_type),
                    "pinned": pinned}
        observed = {"claimed_pinned": asserted}
        ref = _board_ref(board, "pin", None, {"pinned": pinned, "square": claim["square"]})
        if pinned == asserted:
            return _set(out, "SUPPORTED", expected, observed, ref)
        if asserted and relative_pin(board, sq):
            return _set(out, "UNVERIFIABLE", expected, observed, ref,
                        "RELATIVE_PIN", "UNVERIFIABLE_CLAIM")
        return _set(out, "REFUTED", expected, observed, ref, "PIN_MISMATCH")
    out["evidence_path"] = out["evidence_path"] or "board"

    if kind == "file_opened":
        if board is None:
            return _set(out, "UNVERIFIABLE", None, None, None, "BOARD_UNAVAILABLE", "MISSING_EVIDENCE")
        move, san = _resolve_move(board, claim["token"])
        if move is None:
            return _set(out, "REFUTED", {"legal": False}, {"token": claim["token"]}, None,
                        "MOVE_NOT_LEGAL_OR_UNRESOLVED")
        file_idx = ord(claim["file"]) - ord("a")
        work = board.copy()
        work.push(move)
        pawns_after = [chess.square_name(s) for s in
                       (work.pieces(chess.PAWN, chess.WHITE) | work.pieces(chess.PAWN, chess.BLACK))
                       if chess.square_file(s) == file_idx]
        opened = len(pawns_after) == 0
        expected = {"file": claim["file"], "pawns_on_file_after": pawns_after, "opened": opened}
        observed = {"claims_opened": True}
        ref = _board_ref(board, "attack_map", move.uci(),
                         {"file": claim["file"], "pawn_count_after": len(pawns_after)})
        return _set(out, "SUPPORTED" if opened else "REFUTED", expected, observed, ref,
                    None if opened else "FILE_STILL_HAS_PAWNS")
    out["evidence_path"] = out["evidence_path"] or "board"

    if kind == "bishop_geometry":
        if board is None:
            return _set(out, "UNVERIFIABLE", None, None, None, "BOARD_UNAVAILABLE", "MISSING_EVIDENCE")
        side = claim.get("side", "stm")
        color = chess.WHITE if side == "white" else chess.BLACK if side == "black" else board.turn
        bishops = sorted(board.pieces(chess.BISHOP, color))
        if len(bishops) != 2:
            return _set(out, "UNVERIFIABLE", {"bishop_count": len(bishops)},
                        {"claimed_same": claim["asserted_same"]}, None,
                        "TWO_BISHOPS_NOT_PRESENT", "MISSING_EVIDENCE")
        sq1, sq2 = bishops
        parity = lambda sq: (chess.square_file(sq) + chess.square_rank(sq)) % 2
        same_color = parity(sq1) == parity(sq2)
        same_diag = abs(chess.square_file(sq1) - chess.square_file(sq2)) == abs(
            chess.square_rank(sq1) - chess.square_rank(sq2))
        observed_same = same_diag if claim.get("about_diagonal") else same_color
        expected = {"bishops": [chess.square_name(sq1), chess.square_name(sq2)],
                    "same_color": same_color, "same_diagonal": same_diag}
        observed = {"asserted_same": claim["asserted_same"],
                    "about_diagonal": bool(claim.get("about_diagonal"))}
        ref = _board_ref(board, "square_geometry", None, expected)
        if observed_same == claim["asserted_same"]:
            return _set(out, "SUPPORTED", expected, observed, ref)
        return _set(out, "REFUTED", expected, observed, ref, "BISHOP_GEOMETRY_MISMATCH")
    out["evidence_path"] = out["evidence_path"] or "board"

    if kind == "defender_count":
        if board is None:
            return _set(out, "UNVERIFIABLE", None, None, None, "BOARD_UNAVAILABLE", "MISSING_EVIDENCE")
        try:
            sq = chess.parse_square(claim["square"])
        except Exception:
            return _set(out, "UNVERIFIABLE", None, None, None, "MISSING_EVIDENCE", "MISSING_EVIDENCE")
        piece = board.piece_at(sq)
        side = claim.get("side")
        if piece is None:
            if claim.get("piece") is not None or side is not None:
                return _set(out, "REFUTED", {"piece_on_square": None},
                            {"square": claim["square"], "claimed_defenders": claim["count"]}, None,
                            "NO_PIECE_ON_SQUARE")
            return _set(out, "UNVERIFIABLE", None, None, None, "MISSING_EVIDENCE", "MISSING_EVIDENCE")
        if claim.get("piece") is not None and _piece_type(claim["piece"]) != piece.piece_type:
            return _set(out, "REFUTED", {"piece": _piece_label_ko(piece.piece_type)},
                        {"piece": claim["piece"]}, None, "PIECE_MISMATCH")
        if side is not None:
            want = chess.WHITE if side == "white" else chess.BLACK
            if want != piece.color:
                return _set(out, "REFUTED", {"piece_color": "white" if piece.color == chess.WHITE else "black"},
                            {"side": side}, None, "PIECE_COLOR_MISMATCH")
        defenders = sorted(chess.square_name(s) for s in board.attackers(piece.color, sq))
        expected = {"square": claim["square"], "defender_count": len(defenders),
                    "defenders": defenders}
        observed = {"claimed_defenders": claim["count"]}
        ref = _board_ref(board, "attack_map", None, expected)
        if len(defenders) == claim["count"]:
            return _set(out, "SUPPORTED", expected, observed, ref)
        return _set(out, "REFUTED", expected, observed, ref, "DEFENDER_COUNT_MISMATCH")
    out["evidence_path"] = out["evidence_path"] or "board"

    if kind == "pawn_direction":
        if claim.get("mode") == "backward_move":
            if board is None:
                return _set(out, "UNVERIFIABLE", None, None, None, "BOARD_UNAVAILABLE", "MISSING_EVIDENCE")
            expected = {"legal": False, "reason": "PAWN_CANNOT_RETREAT"}
            observed = {"from": claim["square"], "to": claim["to"], "claims_retreat": True}
            ref = _board_ref(board, "square_geometry", None, expected)
            return _set(out, "REFUTED", expected, observed, ref, "PAWN_CANNOT_RETREAT")
        side = claim["side"]
        observed_dir = "위로" if side == "white" else "아래로"
        claimed = claim["direction"]
        expected = {"side": side, "forward_direction": observed_dir}
        observed = {"claimed_direction": claimed}
        ref = {"kind": "square_geometry", "recompute": expected}
        ok = claimed == "앞으로" or claimed == observed_dir
        return _set(out, "SUPPORTED" if ok else "REFUTED", expected, observed, ref,
                    None if ok else "PAWN_DIRECTION_REVERSED")
    out["evidence_path"] = out["evidence_path"] or "board"

    if kind == "center_control":
        if board is None:
            return _set(out, "UNVERIFIABLE", None, None, None, "BOARD_UNAVAILABLE", "MISSING_EVIDENCE")
        move, san = _resolve_move(board, claim["token"])
        if move is None:
            return _set(out, "REFUTED", {"legal": False}, {"token": claim["token"]}, None,
                        "MOVE_NOT_LEGAL_OR_UNRESOLVED")
        work = board.copy()
        work.push(move)
        attacked = sorted(chess.square_name(s) for s in work.attacks(move.to_square) if s in _CENTER)
        controlled = len(attacked) > 0
        expected = {"move": move.uci(), "center_squares_attacked": attacked}
        observed = {"claims_center_control": True}
        ref = _board_ref(board, "attack_map", move.uci(), expected)
        return _set(out, "SUPPORTED" if controlled else "REFUTED", expected, observed, ref,
                    None if controlled else "NO_CENTER_ATTACK")
    out["evidence_path"] = out["evidence_path"] or "board"

    if kind == "development":
        if board is None:
            return _set(out, "UNVERIFIABLE", None, None, None, "BOARD_UNAVAILABLE", "MISSING_EVIDENCE")
        move, san = _resolve_move(board, claim["token"])
        if move is None:
            return _set(out, "REFUTED", {"legal": False}, {"token": claim["token"]}, None,
                        "MOVE_NOT_LEGAL_OR_UNRESOLVED")
        mover = board.piece_type_at(move.from_square)
        color = board.color_at(move.from_square)
        home_rank = 0 if color == chess.WHITE else 7
        to_rank = chess.square_rank(move.to_square)
        develops = (mover in (chess.KNIGHT, chess.BISHOP) and
                    chess.square_rank(move.from_square) == home_rank and to_rank != home_rank)
        claimed_piece = claim.get("piece_word")
        piece_ok = True
        if claimed_piece and claimed_piece not in ("기물", "piece"):
            piece_ok = _piece_type(claimed_piece) == mover
        expected = {"move": move.uci(), "mover": _piece_label_ko(mover),
                    "from_rank": chess.square_rank(move.from_square),
                    "home_rank": home_rank, "develops_operational": develops}
        observed = {"claimed_develops": True, "claimed_piece": claimed_piece}
        ref = _board_ref(board, "square_geometry", move.uci(), expected)
        # "Develops" for a rook has no board test here, so it is neither backed nor refuted.
        if piece_ok and mover == chess.ROOK and chess.square_rank(move.from_square) == home_rank:
            return _set(out, "UNVERIFIABLE", expected, observed, ref,
                        "ROOK_DEVELOPMENT_UNTESTED", "UNVERIFIABLE_CLAIM")
        if develops and piece_ok:
            return _set(out, "SUPPORTED", expected, observed, ref)
        reason = "PIECE_TYPE_MISMATCH" if not piece_ok else "NOT_A_DEVELOPING_MOVE"
        return _set(out, "REFUTED", expected, observed, ref, reason)
    out["evidence_path"] = out["evidence_path"] or "board"

    if kind == "turn_to_move":
        if board is None:
            return _set(out, "UNVERIFIABLE", None, None, None, "BOARD_UNAVAILABLE", "MISSING_EVIDENCE")
        observed_side = "white" if board.turn == chess.WHITE else "black"
        expected = {"side_to_move": observed_side}
        observed = {"claimed_side": claim["side"]}
        ref = _board_ref(board, "board_state", None, expected)
        if claim["side"] == observed_side:
            return _set(out, "SUPPORTED", expected, observed, ref)
        return _set(out, "REFUTED", expected, observed, ref, "SIDE_TO_MOVE_MISMATCH")
    out["evidence_path"] = out["evidence_path"] or "board"

    if kind == "coverage_universal":
        cands = _candidate_list(report)
        best = cands[0] if cands else None
        if not isinstance(best, dict):
            return _set(out, "UNVERIFIABLE", None, None, None, "MISSING_REPORT_EVIDENCE", "MISSING_EVIDENCE")
        replies = best.get("replies") or []
        legal_replies = best.get("legal_replies")
        if not isinstance(legal_replies, int):
            legal_replies = len(replies)
        tok = claim.get("token")

        def reply_has(r):
            line = r.get("line") if isinstance(r, dict) else None
            if not isinstance(line, dict):
                return False
            sans = [str(x).rstrip("+#") for x in (line.get("san") or [])]
            ucis = [str(x) for x in (line.get("uci") or [])]
            if tok is None:
                return False
            token_san = tok.get("san")
            if token_san and token_san.rstrip("+#") in sans:
                return True
            if tok.get("move") is not None and tok["move"].uci() in ucis:
                return True
            return tok["token"].rstrip("+#") in sans

        hit = sum(1 for r in replies if reply_has(r))
        expected = {"sampled_replies": len(replies), "legal_replies": legal_replies,
                    "in_replies": hit if tok else None,
                    "sample_scope": "len(candidates[0].replies)/legal_replies"}
        observed = {"universal_claim": True, "token": tok["token"] if tok else None}
        ref = {"kind": "engine_eval", "evidence_path": "candidates[0].replies",
               "recompute": expected}
        if tok is None:
            if legal_replies > len(replies):
                return _set(out, "OVERCLAIMED", expected, observed, ref, "PARTIAL_REPLY_SAMPLE")
            return _set(out, "UNVERIFIABLE", expected, observed, ref,
                        "NO_EXPLICIT_UNIVERSAL_TARGET", "UNVERIFIABLE_CLAIM")
        if hit < len(replies):
            return _set(out, "REFUTED", expected, observed, ref, "NOT_IN_ALL_SAMPLED_REPLIES")
        if len(replies) < legal_replies:
            return _set(out, "OVERCLAIMED", expected, observed, ref, "PARTIAL_REPLY_SAMPLE")
        return _set(out, "SUPPORTED", expected, observed, ref)
    out["evidence_path"] = out["evidence_path"] or "candidates[0].replies"

    if kind == "reply_count":
        cands = _candidate_list(report)
        best = cands[0] if cands else None
        if not isinstance(best, dict):
            return _set(out, "UNVERIFIABLE", None, None, None, "MISSING_REPORT_EVIDENCE", "MISSING_EVIDENCE")
        replies = best.get("replies") or []
        legal_replies = best.get("legal_replies")
        if not isinstance(legal_replies, int):
            legal_replies = len(replies)
        mode = claim["mode"]
        expected = {"legal_replies": legal_replies, "sampled_replies": len(replies)}
        ref = {"kind": "engine_eval", "evidence_path": "candidates[0].replies",
               "recompute": expected}
        if mode == "both":
            observed = {"legal": claim["legal"], "sampled": claim["sampled"]}
            if claim["legal"] == legal_replies and claim["sampled"] == len(replies):
                return _set(out, "SUPPORTED", expected, observed, ref)
            return _set(out, "REFUTED", expected, observed, ref, "REPLY_COUNT_MISMATCH")
        if mode == "sampled":
            observed = {"sampled": claim["sampled"]}
            if claim["sampled"] == len(replies):
                return _set(out, "SUPPORTED", expected, observed, ref)
            return _set(out, "REFUTED", expected, observed, ref, "SAMPLED_REPLY_COUNT_MISMATCH")
        observed = {"legal": claim["legal"]}
        if claim["legal"] == legal_replies:
            return _set(out, "SUPPORTED", expected, observed, ref)
        return _set(out, "REFUTED", expected, observed, ref, "LEGAL_REPLY_COUNT_MISMATCH")
    out["evidence_path"] = out["evidence_path"] or "candidates[0].replies"

    if kind == "move_quality":
        cands = _candidate_list(report)
        best = cands[0] if cands else None
        if board is None or not isinstance(best, dict):
            return _set(out, "UNVERIFIABLE", None, None, None, "MISSING_REPORT_EVIDENCE", "MISSING_EVIDENCE")
        move, san = _resolve_move(board, claim["token"])
        if move is None:
            return _set(out, "REFUTED", {"legal": False}, {"token": claim["token"]}, None,
                        "MOVE_NOT_LEGAL_OR_UNRESOLVED")
        cand = _find_candidate(report, move, san)
        if claim.get("polarity") == "positive":
            is_best = (move.uci() == report.get("best") or
                       (cand is not None and cand.get("uci") == report.get("best")))
            expected = {"best": report.get("best"), "move": move.uci()}
            observed = {"claims_best": True}
            ref = {"kind": "engine_eval", "evidence_path": "best", "recompute": expected}
            return _set(out, "SUPPORTED" if is_best else "REFUTED", expected, observed, ref,
                        None if is_best else "NOT_THE_REPORT_BEST")
        if cand is None:
            return _set(out, "UNVERIFIABLE", None, {"token": claim["token"]},
                        {"kind": "engine_eval", "evidence_path": "candidates"},
                        "CANDIDATE_NOT_IN_REPORT", "MISSING_EVIDENCE")
        sa, sb = (cand.get("score") or {}), (best.get("score") or {})
        if sa.get("bound", "none") != "none" or sb.get("bound", "none") != "none":
            return _set(out, "UNVERIFIABLE", {"bounds": [sa.get("bound"), sb.get("bound")]},
                        {"claims_blunder": True},
                        {"kind": "engine_eval", "evidence_path": "candidates[*].score"},
                        "BOUNDED_SCORE_AS_DEFINITE", "BOUNDED_SCORE")

        def value(sc):
            if sc.get("mate") is not None:
                return 100000 - 100 * sc["mate"]
            return sc.get("cp") if sc.get("cp") is not None else 0
        drop = value(sb) - value(sa)
        expected = {"move": move.uci(), "drop_cp": drop, "blunder_threshold_cp": THRESHOLDS["blunder_cp"]}
        observed = {"claims_blunder": True}
        ref = {"kind": "engine_eval", "evidence_path": "candidates[*].score",
               "recompute": expected}
        if drop >= THRESHOLDS["blunder_cp"]:
            return _set(out, "SUPPORTED", expected, observed, ref)
        # Independent board fact: a moved piece left hanging for >=300 cp is a
        # blunder even when the report's own scores recommend the move (gap 0).
        hang = _hang_info(board, move)
        if hang["hangs"]:
            expected = dict(expected, board_hang_capture=hang["capture"],
                            board_hang_drop_cp=hang["drop_cp"])
            return _set(out, "SUPPORTED", expected, observed, ref)
        return _set(out, "REFUTED", expected, observed, ref, "DROP_BELOW_BLUNDER_THRESHOLD")
    out["evidence_path"] = out["evidence_path"] or "candidates[*].score"

    if kind == "move_hangs":
        if board is None:
            return _set(out, "UNVERIFIABLE", None, {"token": claim.get("token")}, None,
                        "BOARD_UNAVAILABLE", "MISSING_EVIDENCE")
        move, san = _resolve_move(board, claim["token"])
        if move is None:
            return _set(out, "REFUTED", {"legal": False}, {"token": claim["token"]}, None,
                        "MOVE_NOT_LEGAL_OR_UNRESOLVED")
        hang = _hang_info(board, move)
        expected = {"moved_piece_hangs": True, "threshold_cp": THRESHOLDS["blunder_cp"]}
        observed = {"capture": hang["capture"], "drop_cp": hang["drop_cp"]}
        ref = _board_ref(board, "hang_map", move.uci(), observed)
        if hang["hangs"]:
            return _set(out, "ABSTAIN", expected, observed, ref,
                        "MOVED_PIECE_HANGS_NEXT_PLY", "BLUNDER_HANGS_ABSTAIN")
        return _set(out, "UNVERIFIABLE", expected, observed, ref,
                    "NO_HANG", "UNVERIFIABLE_CLAIM")
    out["evidence_path"] = out["evidence_path"] or "board"

    if kind == "superlative_claim":
        return _verify_superlative(claim, board, report, polywdl)

    if kind == "engine_backing":
        return _verify_engine_backing(claim, polywdl)

    if kind == "obligation":
        # No forced/unique evidence path exists in c3x-assistant-v1.
        return _set(out, "OVERCLAIMED", {"forced_evidence": None}, {"asserted": claim["span"]},
                    {"kind": "engine_eval", "evidence_path": None},
                    claim.get("reason") or "MUST_WITHOUT_FORCED_EVIDENCE")
    out["evidence_path"] = out["evidence_path"]

    if kind == "strategic_intent":
        return _set(out, "UNVERIFIABLE", {"deterministic_evidence": None},
                    {"asserted": claim["span"]}, None, "NO_DETERMINISTIC_EVIDENCE",
                    "UNVERIFIABLE_CLAIM")

    if kind == "vacuous":
        return _set(out, "VACUOUS", {"checkable_predicate": None}, {"asserted": claim["span"]},
                    None, "NO_CHECKABLE_PREDICATE", "VACUOUS_CLAIM")
    out["evidence_path"] = out["evidence_path"]

    if kind == "tactical_label":
        return _set(out, "UNVERIFIABLE", {"geometry": None}, {"asserted": claim["span"]},
                    None, "TACTICAL_TERM_WITHOUT_GEOMETRY", "UNVERIFIABLE_CLAIM")

    return _set(out, "UNVERIFIABLE", None, None, None, "NO_VERIFIER_FOR_KIND", "UNVERIFIABLE_CLAIM")


# --------------------------------------------------------------------------- #
# claim extraction
# --------------------------------------------------------------------------- #
# "takes" that moves or gains something abstract is not a capture claim.
_TAKES_IDIOM = re.compile(
    r"takes\s+(?:over\b|(?:the\s+)?(?:initiative|cent(?:er|re))\b|the\s+[a-h][1-8]\s+(?:retreat\s+)?square\b"
    r"|(?:the\s+)?(?:[a-h][1-8]\s+)?(?:queen|rook|bishop|knight|king|pawn)\s+"
    r"(?:offside\b|away\b|far\b|out\s+of\b|off\b(?!\s+the\s+board)))", re.I)


def _capture_keyword(sentence):
    found = re.finditer(r"포획|캡처|\bcaptures?\b|\btakes\b", sentence, re.I)
    return next((m for m in found if not _TAKES_IDIOM.match(sentence, m.start())), None)


# "it takes", "the d8 queen takes": the capturer is not the sentence's first move.
_OTHER_CAPTURER = re.compile(r"\b(?:it|queen|rook|bishop|knight|king|pawn)\s+$", re.I)


def _last_before(tokens, position, default):
    return next((t for t in reversed(tokens) if t["end"] <= position), default)


def _extract_claims(sentence, board, report, polywdl=None):
    claims = []
    tokens = _move_tokens(sentence, board)
    move_tok = next((t for t in tokens if t["legal"]), None)
    if move_tok is None and tokens:
        move_tok = tokens[0]

    # best move
    best_claim, matched_best = _extract_best_move(sentence, tokens)
    if best_claim:
        claims.append(best_claim)

    # legality
    legal_claim = _extract_move_legal(sentence)
    if legal_claim:
        claims.append(legal_claim)

    # fork (must run before piece_attacks; requires two squares and 동시에/포크)
    fork_matched = False
    fork_kw = re.search(r"포크|\bfork", sentence, re.I)
    two_sq = re.search(
        r"(?P<tok>" + _MOVE_PAT + r")\s*(?:는|은|이|가)?\s*"
        r"(?P<sq1>[a-h][1-8])\s*(?:의\s*(?:상대\s*)?(?P<p1>" + _PIECE_NAMES + r"))?\s*"
        r"(?:와|과|,|및|and)\s*(?P<sq2>[a-h][1-8])\s*(?:의\s*(?:상대\s*)?(?P<p2>" + _PIECE_NAMES + r"))?\s*"
        r"(?:를|을|에|에게)?\s*(?:동시에|함께|모두|둘\s*다)?\s*(?:공격|위협|찌르|fork)", sentence, re.I)
    if two_sq and (fork_kw or re.search(r"동시에|함께|모두|둘\s*다", sentence)):
        claims.append({"kind": "fork", "span": two_sq.group(0), "token": two_sq.group("tok"),
                       "sq1": two_sq.group("sq1"), "piece1": two_sq.group("p1"),
                       "sq2": two_sq.group("sq2"), "piece2": two_sq.group("p2")})
        fork_matched = True
    elif fork_kw:
        claims.append({"kind": "tactical_label", "span": fork_kw.group(0), "predicate": "tactical_term"})

    # capture
    capture_kw = _capture_keyword(sentence)
    san_x = next((t for t in tokens if "x" in t["token"].lower()), None)
    if capture_kw or san_x:
        tok = san_x or move_tok
        if tok is not None:
            victim = re.search(
                r"(?P<sq>[a-h][1-8])\s*의\s*(?:상대\s*)?(?P<piece>" + _PIECE_NAMES + r")", sentence, re.I)
            neg = re.search(r"포획(?:이|가|은|는)?\s*아닙|캡처(?:가|는)?\s*아닙|not\s+(?:a\s+)?capture", sentence, re.I)
            claims.append({"kind": "capture", "span": (capture_kw.group(0) if capture_kw else tok["token"]),
                           "token": tok["token"], "asserted": not bool(neg),
                           "victim_square": victim.group("sq") if victim else None,
                           "victim_piece": victim.group("piece") if victim else None,
                           "unnamed_capturer": bool(not san_x and capture_kw and _OTHER_CAPTURER.search(
                               sentence[:capture_kw.start()]))})

    # check
    check_kw = re.search(r"체크(?!메이트)|\bcheck(?!mate)\b", sentence, re.I)
    san_plus = next((t for t in tokens if t["token"].endswith("+")), None)
    if check_kw or san_plus:
        tok = san_plus or move_tok
        with_check = re.search(r"\bwith\s+check\b", sentence, re.I)
        if not san_plus and with_check:
            tok = _last_before(tokens, with_check.start(), move_tok)
        if tok is not None:
            neg = re.search(r"체크(?:가|는)?\s*아닙|체크가\s*아니|not\s+(?:a\s+)?check", sentence, re.I)
            claims.append({"kind": "check", "span": (check_kw.group(0) if check_kw else tok["token"]),
                           "token": tok["token"], "asserted": not bool(neg)})

    # mate (numeric score)
    mate_num = re.search(r"메이트\s*(-?\d+)", sentence)
    if not mate_num:
        mate_num = re.search(r"mate\s+in\s+(-?\d+)", sentence, re.I)
    if mate_num:
        claims.append({"kind": "mate_score", "span": mate_num.group(0),
                       "predicate": "recommendation_mate_equals",
                       "value": int(mate_num.group(1))})

    # mate (move delivers mate)
    mate_kw = (re.search(r"체크메이트|\bcheckmate\b|메이트(?:입니다|이다|이에요)", sentence, re.I)
               or next((t for t in tokens if t["token"].endswith("#")), None))
    if mate_kw:
        tok = next((t for t in tokens if t["token"].endswith("#")), None) or move_tok
        if tok is not None:
            neg = re.search(r"(?:체크메이트|메이트|체크)(?:가|는)?\s*아닙|not\s+(?:a\s+)?checkmate", sentence, re.I)
            claims.append({"kind": "mate", "span": (mate_kw.group(0) if hasattr(mate_kw, "group") else tok["token"]),
                           "token": tok["token"], "asserted": not bool(neg)})

    # evaluation value (+0.88 / +88cp)
    m_dec = re.search(r"(?P<v>[+-]\d+\.\d+)", sentence)
    m_cp = re.search(r"(?P<v>[+-]?\d+)\s*cp\b", sentence, re.I)
    if m_dec or m_cp:
        if m_dec:
            value_cp = round(float(m_dec.group("v")) * 100)
            span = m_dec.group(0)
        else:
            value_cp = int(m_cp.group("v"))
            span = m_cp.group(0)
        perspective = "stm"
        if re.search(r"백\s*관점|white\s+perspective", sentence, re.I):
            perspective = "white"
        elif re.search(r"흑\s*관점|black\s*perspective", sentence, re.I):
            perspective = "black"
        claims.append({"kind": "evaluation_value", "span": span,
                       "predicate": "recommendation_score_cp_equals",
                       "value_cp": value_cp, "perspective": perspective,
                       "evidence_path": "recommendation_score.cp"})

    # evaluation sign
    m_sign = re.search(r"(?P<side>백|흑|white|black)\s*(?:이|가|은|는)?\s*(?:유리|우세|앞서|우위|better|winning)", sentence, re.I)
    m_equal = re.search(r"동등|팽팽|균형|대등|\bequal\b|balanced", sentence, re.I)
    if m_sign:
        word = m_sign.group("side").lower()
        cat = "white_better" if word in ("백", "white") else "black_better"
        claims.append({"kind": "evaluation_sign", "span": m_sign.group(0),
                       "predicate": "evaluation_sign_category", "category": cat,
                       "evidence_path": "recommendation_score"})
    elif m_equal:
        claims.append({"kind": "evaluation_sign", "span": m_equal.group(0),
                       "predicate": "evaluation_sign_category", "category": "equal",
                       "evidence_path": "recommendation_score"})

    # candidate comparison
    a_gt_b = re.search(r"(?P<a>" + _MOVE_PAT + r")\s*(?:가|이)?\s*(?P<b>" + _MOVE_PAT + r")\s*보다\s*(?:더\s*)?(?:낫|좋|우수|강|월등)", sentence)
    b_gt_a = re.search(r"(?P<b>" + _MOVE_PAT + r")\s*보다\s*(?P<a>" + _MOVE_PAT + r")\s*(?:가|이)?\s*(?:더\s*)?(?:낫|좋|우수|강|월등)", sentence)
    en_cmp = re.search(r"\b(?P<a>[A-Za-z][A-Za-z0-9+#=-]*)\s+is\s+better\s+than\s+(?P<b>[A-Za-z][A-Za-z0-9+#=-]*)\b", sentence, re.I)
    cmp_m = a_gt_b or b_gt_a or en_cmp
    if cmp_m:
        claims.append({"kind": "candidate_compare", "span": cmp_m.group(0),
                       "predicate": "candidate_score_order",
                       "a": cmp_m.group("a"), "b": cmp_m.group("b"),
                       "evidence_path": "candidates[*].score"})

    # material change
    mat_num = re.search(r"기물값(?:이|은)?\s*(?P<v>[+-]?\d+(?:\.\d+)?)\s*(?:폰|만큼)?\s*(?:바뀌|바뀝|바뀐|바꿉|변하|변합|증가|감소|늘|줄|차이)", sentence)
    if mat_num:
        claims.append({"kind": "material_change", "span": mat_num.group(0),
                       "predicate": "material_delta_equals", "mode": "value",
                       "claimed_cp": round(float(mat_num.group("v")) * 100),
                       "token": move_tok["token"] if move_tok else None,
                       "evidence_path": "candidates[0].main.material_delta"})
    else:
        gain = re.search(r"기물을\s*(?:얻|버|잃)|기물\s*(?:이득|손해)|\bwins?\s+(?:a\s+)?(" + _PIECE_NAMES + r")|\bloses?\s+(?:a\s+)?(" + _PIECE_NAMES + r")", sentence, re.I)
        if gain:
            span = gain.group(0)
            sign = -1 if re.search(r"잃|버|손해|loses", span, re.I) else 1
            claims.append({"kind": "material_change", "span": span,
                           "predicate": "material_delta_sign", "mode": "sign", "sign": sign,
                           "token": move_tok["token"] if move_tok else None,
                           "evidence_path": "candidates[0].main.material_delta"})

    # attack target ("새 공격선" on a square/piece from report targets)
    atk_t = re.search(r"(?P<sq>[a-h][1-8])\s*(?:의|에\s*있는)?\s*(?:상대\s*)?(?P<piece>" + _PIECE_NAMES + r")?\s*(?:에|를|에게)?\s*(?:새(?:로운)?\s*)?(?:공격선|공격\s*(?:추가|만듬|생김|형성))", sentence, re.I)
    if atk_t and not re.search(r"공격합니다|공격한다", sentence):
        claims.append({"kind": "attack_target", "span": atk_t.group(0),
                       "predicate": "new_attack_target_in_report",
                       "square": atk_t.group("sq"), "piece": atk_t.group("piece"),
                       "evidence_path": "candidates[0].main.targets"})

    # piece attacks a square (move subject)
    if not fork_matched:
        pa_en = re.search(r"(?P<tok>" + _MOVE_PAT + r")\s+(?:also\s+)?attacks?\s+(?:the\s+)?"
                          r"(?P<sq>[a-h][1-8])\s*(?:'s|의)?\s*(?P<piece>" + _PIECE_NAMES + r")?",
                          sentence, re.I)
        pa = re.search(r"(?P<tok>" + _MOVE_PAT + r")\s*(?:는|은|이|가)?\s*"
                       r"(?P<sq>[a-h][1-8])\s*(?:의\s*(?:상대\s*)?(?P<piece>" + _PIECE_NAMES + r"))?\s*"
                       r"(?:를|을|에|에게|칸을|칸에)?\s*(?:공격(?:합니다|한다|함|합)?|attacks?)", sentence, re.I)
        if pa_en and not atk_t:
            claims.append({"kind": "piece_attacks", "span": pa_en.group(0),
                           "predicate": "piece_attacks_square",
                           "token": pa_en.group("tok"), "target_square": pa_en.group("sq"),
                           "target_piece": pa_en.group("piece"),
                           "evidence_path": "board"})
        elif pa and not atk_t:
            claims.append({"kind": "piece_attacks", "span": pa.group(0),
                           "predicate": "piece_attacks_square",
                           "token": pa.group("tok"), "target_square": pa.group("sq"),
                           "target_piece": pa.group("piece"),
                           "evidence_path": "board"})
        else:
            pa2 = re.search(r"(?P<sq0>[a-h][1-8])\s*의\s*(?:상대\s*)?(?P<piece0>" + _PIECE_NAMES + r")\s*(?:은|는|이|가)?\s*"
                            r"(?P<sq>[a-h][1-8])\s*(?:를|을|에|에게)?\s*(?:공격(?:합니다|한다|함|합)?|attacks?)", sentence, re.I)
            if pa2 and not atk_t:
                claims.append({"kind": "piece_attacks", "span": pa2.group(0),
                               "predicate": "piece_attacks_square",
                               "subject_square": pa2.group("sq0"),
                               "subject_piece": pa2.group("piece0"),
                               "target_square": pa2.group("sq"),
                               "evidence_path": "board"})

    # pin
    pin_kw = re.search(r"핀\s*(?:되어|되어\s*있|에\s*걸려|에\s*걸리|됩|입니다|이다)|\bpinned\b|\bpin\b", sentence, re.I)
    if pin_kw:
        neg = re.search(r"핀\s*(?:되어\s*)?(?:있지\s*않|걸리지\s*않|아닙)|핀에\s*걸려\s*있지\s*않|not\s+pinned", sentence, re.I)
        square, piece_word = pin_target(sentence, pin_kw.start(), pin_kw.end())
        if square:
            claims.append({"kind": "pin", "span": sentence[pin_kw.start():pin_kw.end() + 12][:120],
                           "predicate": "square_is_pinned", "square": square,
                           "piece": piece_word, "at": pin_kw.start(),
                           "asserted_pinned": not bool(neg), "evidence_path": "board"})

    # file opened
    fo = re.search(r"(?P<tok>" + _MOVE_PAT + r")\s*(?:는|은|이|가)?\s*(?P<file>[a-h])\s*(?:-?\s*file|파일)\s*(?:을|를)?\s*(?:엽니다|연다|열립니다|열리|열어|opens?)", sentence, re.I)
    if not fo:
        fo = re.search(r"opens?\s+(?:the\s+)?(?P<file>[a-h])[-\s]?file", sentence, re.I)
        if fo:
            claims.append({"kind": "file_opened", "span": fo.group(0),
                           "predicate": "file_has_no_pawns_after_move",
                           "token": (_last_before(tokens, fo.start(), move_tok) or {}).get("token"),
                           "file": fo.group("file"), "evidence_path": "board"})
    else:
        claims.append({"kind": "file_opened", "span": fo.group(0),
                       "predicate": "file_has_no_pawns_after_move",
                       "token": fo.group("tok"), "file": fo.group("file"),
                       "evidence_path": "board"})

    # bishop pair geometry
    if re.search(r"비숍|bishop", sentence, re.I):
        same = re.search(r"같은\s*(?:대각선|색|칸)|same\s+(?:diagonal|colou?r)", sentence, re.I)
        diff = re.search(r"다른\s*(?:색|대각선)|반대\s*(?:색|대각선)|different\s+(?:colou?r|diagonal)", sentence, re.I)
        if same or diff:
            side = "black" if re.search(r"흑|black", sentence, re.I) else (
                "white" if re.search(r"백|white", sentence, re.I) else "stm")
            claims.append({"kind": "bishop_geometry", "span": (same or diff).group(0),
                           "predicate": "bishop_pair_colors", "side": side,
                           "asserted_same": bool(same),
                           "about_diagonal": bool(re.search(r"대각선|diagonal", sentence, re.I)),
                           "evidence_path": "board"})

    # defender count
    dc = re.search(r"(?P<sq>[a-h][1-8])\s*(?:의|의\s*)?\s*(?P<side>흑|백|white|black)?\s*(?P<piece>" + _PIECE_NAMES + r")?\s*(?:은|는|이|가)?\s*수비자\s*(?:가|는)?\s*(?:단|오직|딱)?\s*"
                   r"(?P<count>하나뿐|하나|한\s*개|1개|둘|두\s*개|2개|셋|세\s*개|3개|없습니다|없다|없음)", sentence, re.I)
    if dc:
        cw = re.sub(r"\s+", "", dc.group("count"))
        count = 0 if cw.startswith("없") else 1 if cw in ("하나뿐", "하나", "한개", "1개") else 2 if cw in ("둘", "두개", "2개") else 3
        side_word = dc.group("side")
        side = None
        if side_word:
            side = "white" if side_word.lower() in ("백", "white") else "black"
        claims.append({"kind": "defender_count", "span": dc.group(0),
                       "predicate": "defender_count_equals", "square": dc.group("sq"),
                       "piece": dc.group("piece"), "side": side, "count": count,
                       "evidence_path": "board"})

    # pawn direction (side-level)
    pd = re.search(r"(?P<side>흑|백|white|black)\s*폰(?:은|는)?\s*(?P<dir>위로|아래로|앞으로|뒤로)\s*(?:전진|이동|나아|진행|간다|갑니다|향합니다)?", sentence, re.I)
    if pd:
        side_word = pd.group("side").lower()
        side = "white" if side_word in ("백", "white") else "black"
        claims.append({"kind": "pawn_direction", "span": pd.group(0),
                       "predicate": "pawn_forward_direction", "mode": "side",
                       "side": side, "direction": pd.group("dir"),
                       "evidence_path": "board"})
    # pawn retreat to a square
    pr = re.search(r"(?P<sq>[a-h][1-8])(?:의)?\s*(?:흑|백)?\s*폰(?:은|는)?\s*(?P<to>[a-h][1-8])(?:로|으로)?\s*(?:후퇴|뒤로|물러|backward)", sentence, re.I)
    if pr:
        claims.append({"kind": "pawn_direction", "span": pr.group(0),
                       "predicate": "pawn_retreat_possible", "mode": "backward_move",
                       "square": pr.group("sq"), "to": pr.group("to"),
                       "evidence_path": "board"})

    # center control
    cc = re.search(r"(?P<tok>" + _MOVE_PAT + r")\s*(?:는|은|이|가)?\s*(?:중앙|센터)(?:을|에|의|을\s*향해)?\s*(?:장악|공격|지배|통제|컨트롤)", sentence)
    if cc:
        claims.append({"kind": "center_control", "span": cc.group(0),
                       "predicate": "move_attacks_center_squares", "token": cc.group("tok"),
                       "evidence_path": "board"})

    # development
    dv = re.search(r"(?P<tok>" + _MOVE_PAT + r")\s*(?:는|은|이|가)?\s*(?:(?P<piece>기물|나이트|비숍|piece|knight|bishop)\s*(?:을|를)?\s*)?(?:전개|development|develops?)(?:합니다|한다|합|시킵니다|s)?", sentence, re.I)
    if dv:
        claims.append({"kind": "development", "span": dv.group(0),
                       "predicate": "minor_piece_leaves_home_rank",
                       "token": dv.group("tok"), "piece_word": dv.group("piece"),
                       "evidence_path": "board"})

    # turn to move
    tt = re.search(r"(?:(?:지금은|현재|차례는|차례가)\s*)?(?P<side>백|흑|white|black)(?:의)?\s*(?:차례|턴)\s*(?:입니다|이다|입니까|차례)?|(?P<side2>백|흑|white|black)\s+to\s+move", sentence, re.I)
    if tt and (re.search(r"차례|턴", sentence) or tt.group("side2")):
        w = (tt.group("side") or tt.group("side2")).lower()
        side = "white" if w in ("백", "white") else "black"
        claims.append({"kind": "turn_to_move", "span": tt.group(0),
                       "predicate": "side_to_move_equals", "side": side,
                       "evidence_path": "board"})

    # coverage universal
    cu = re.search(r"모든\s*응수(?:에서)?|항상|\b(?:always|in\s+all\s+replies|every\s+reply|in\s+every\s+reply)\b", sentence, re.I)
    if cu:
        tok = move_tok or (tokens[0] if tokens else None)
        claims.append({"kind": "coverage_universal", "span": cu.group(0),
                       "predicate": "observed_in_all_sampled_replies",
                       "token": tok, "evidence_path": "candidates[0].replies"})

    # reply count
    rc = re.search(r"합법\s*응수\s*(?P<legal>\d+)\s*개\s*중\s*(?P<sampled>\d+)\s*개", sentence)
    if rc:
        claims.append({"kind": "reply_count", "span": rc.group(0),
                       "predicate": "reply_sample_counts", "mode": "both",
                       "legal": int(rc.group("legal")), "sampled": int(rc.group("sampled")),
                       "evidence_path": "candidates[0].replies"})
    else:
        rc2 = re.search(r"(?:합법\s*)?응수\s*(?P<n>\d+)\s*개(?:의)?\s*(?:를|가|는)?\s*(?:따로\s*)?(?:분석|조사|확인|탐색|살펴|다룬|다뤘)", sentence)
        rc3 = re.search(r"합법\s*응수(?:는|가|는요)?\s*(?P<n>\d+)\s*개", sentence)
        if rc2:
            claims.append({"kind": "reply_count", "span": rc2.group(0),
                           "predicate": "reply_sample_counts", "mode": "sampled",
                           "sampled": int(rc2.group("n")),
                           "evidence_path": "candidates[0].replies"})
        elif rc3:
            claims.append({"kind": "reply_count", "span": rc3.group(0),
                           "predicate": "reply_sample_counts", "mode": "legal",
                           "legal": int(rc3.group("n")),
                           "evidence_path": "candidates[0].replies"})

    # obligation / overclaim emphasis (in PolyWDL mode "only move" is judged there)
    ob = re.search(r"반드시|틀림없이|확실히|무조건|\bmust\b|유일한\s*수|\bonly\s+move\b", sentence, re.I)
    if ob:
        only = bool(re.search(r"유일한\s*수|only\s+move", ob.group(0), re.I))
        if not (only and polywdl is not None):
            reason = "ONLY_MOVE_WITHOUT_FORCED_EVIDENCE" if only else "MUST_WITHOUT_FORCED_EVIDENCE"
            claims.append({"kind": "obligation", "span": ob.group(0),
                           "predicate": "obligation_without_forced_evidence",
                           "reason": reason, "evidence_path": None})

    # strategic intent (not deterministic evidence)
    si = re.search(r"의도|노린다|노립니다|동일한\s*기물|같은\s*기물|\bintent\b|\bplans?\s+to\b|\baims?\s+to\b", sentence, re.I)
    if si:
        claims.append({"kind": "strategic_intent", "span": si.group(0),
                       "predicate": "strategic_intent_claim", "evidence_path": None})

    # move quality
    q_neg = re.search(r"블런더|악수|최악의\s*수|\bblunder\b", sentence, re.I)
    q_pos = re.search(r"최고의\s*수|최선의\s*수|최고수|\bbest\s+move\b", sentence, re.I)
    if q_neg and move_tok is not None:
        claims.append({"kind": "move_quality", "span": q_neg.group(0),
                       "predicate": "move_is_blunder", "polarity": "negative",
                       "token": move_tok["token"], "evidence_path": "candidates[*].score"})
    elif q_pos and not matched_best and move_tok is not None:
        claims.append({"kind": "move_quality", "span": q_pos.group(0),
                       "predicate": "move_is_report_best", "polarity": "positive",
                       "token": move_tok["token"], "evidence_path": "best"})
    elif not q_neg and not q_pos:
        vague = re.search(r"(?:좋은|훌륭한|멋진|괜찮은|유망한)\s*(?:수|선택)|(?:solid|good|great|nice)\s+move", sentence, re.I)
        if vague:
            claims.append({"kind": "vacuous", "span": vague.group(0),
                           "predicate": "no_checkable_predicate", "evidence_path": None})

    if polywdl is not None:
        claims.extend(_extract_polywdl_claims(sentence, board, report, polywdl))

    # independent board warning: a plan/activity sentence about a move whose
    # piece hangs next ply for >=300 cp gets an ABSTAIN claim.
    if (board is not None and move_tok is not None and move_tok.get("legal")
            and not any(c["kind"] not in ("strategic_intent", "vacuous") for c in claims)):
        hang = _hang_info(board, move_tok["move"])
        if hang["hangs"]:
            claims.append({"kind": "move_hangs", "span": move_tok["token"],
                           "predicate": "moved_piece_hangs_next_ply",
                           "token": move_tok["token"], "capture": hang["capture"],
                           "drop_cp": hang["drop_cp"]})

    # dedupe identical (kind, span) pairs only
    seen, uniq = set(), []
    for c in claims:
        key = (c["kind"], c.get("span"))
        if key in seen:
            continue
        seen.add(key)
        uniq.append(c)
    return uniq


# --------------------------------------------------------------------------- #
# hedging and verdicts
# --------------------------------------------------------------------------- #
def _hedge_sentence(sentence, claims, report):
    out = sentence
    coverage = next((c for c in claims if c["kind"] == "coverage_universal" and c["status"] == "OVERCLAIMED"), None)
    if coverage is not None:
        obs = coverage.get("observed") or {}
        exp = coverage.get("expected") or {}
        sampled, hit = exp.get("sampled_replies"), exp.get("in_replies")
        if isinstance(sampled, int) and isinstance(hit, int):
            ko = f"조사한 응수 {sampled}개 중 {hit}개에서"
            en = f"in {hit} of {sampled} sampled replies"
            for pat in (r"모든\s*응수에서", r"모든\s*응수", r"항상"):
                new = re.sub(pat, ko, out)
                if new != out:
                    out = new
            new = re.sub(r"\b(?:always|in\s+all\s+replies|in\s+every\s+reply|every\s+reply)\b", en, out, flags=re.I)
            if new != out:
                out = new
    for pattern, repl in _HEDGE_COMPILED:
        new = pattern.sub(repl, out)
        if new != out:
            out = new
    out = re.sub(r" {2,}", " ", out).strip()
    if out == sentence.strip() or not out:
        return None
    return out


_PLY_KINDS = {"move_legal", "capture", "check", "mate", "fork", "piece_attacks",
              "file_opened", "center_control", "development"}


_REPLY_CUE = re.compile(r"\b(?:answers?|accepts?|recaptur\w*|replies|reply"
                        r"|(?:it|queen|rook|bishop|knight|king|pawn)\s+takes)\b", re.I)
_MODAL_CUE = re.compile(r"\b(?:would|threat\w*)\b[^,;.]*$", re.I)
_CAPTURE_SAN = re.compile(r"([KQRBN])[a-h]?[1-8]?x([a-h][1-8])")


def _needs_unstated_move(raw, rows, board, ply, sentence):
    """True when a failed move claim can hold after moves the sentence leaves out."""
    kind, token = raw["kind"], raw["token"]
    before = sentence[:max(sentence.find(token), 0)]
    if kind == "mate" and _MODAL_CUE.search(before):
        return True
    san = _CAPTURE_SAN.match(token)
    if kind == "capture" and san and _REPLY_CUE.search(before):
        square = chess.parse_square(san.group(2))
        if any(p.symbol().upper() == san.group(1) and square in board.attacks(s)
               for s, p in board.piece_map().items()):
            return True
    # An earlier capture that could not be placed leaves this check unjudged.
    if kind == "check" and any(r["board"] is None and "x" in r["token"] and r["token"] != token
                               and r["end"] <= sentence.find(token) for r in rows):
        return True
    for position in (ply, board_after(rows, board, sentence.find(token))):
        if position.is_check():
            continue
        passed = position.copy(stack=False)
        passed.push(chess.Move.null())
        move, _ = _resolve_move(passed, token)
        if move is None:
            continue
        done = passed.is_capture(move) if kind == "capture" else passed.gives_check(move)
        if kind == "mate" and done:
            passed.push(move)
            done = passed.is_checkmate()
        if done:
            return True
    return False


def _verify_at_ply(raw, rows, board, report, polywdl, sentence=""):
    """Judge a board claim where its move stands in the sentence's line."""
    ply = board
    if raw.get("unnamed_capturer"):
        out = _base_claim(raw["kind"], raw.get("span", ""), raw.get("predicate"), "board")
        return _set(out, "UNVERIFIABLE", None, {"token": None}, None, "PLY_UNBOUND", "UNVERIFIABLE_CLAIM")
    if raw["kind"] == "pin":
        ply = board_after(rows, board, raw.get("at", 0))
    elif raw["kind"] in _PLY_KINDS and raw.get("token"):
        named = [r for r in rows if r["token"] == raw["token"]]
        row = next((r for r in named if r["board"] is not None), named[0] if named else None)
        if row is not None and row["board"] is not None:
            ply = row["board"]
        elif row is not None and row["in_line"]:
            out = _base_claim(raw["kind"], raw.get("span", ""), raw.get("predicate"), "board")
            # A capture listed while the mover is in check follows an unstated reply.
            if impossible_capture(row) and not row["tip"].is_check():
                return _set(out, "REFUTED", {"legal": True}, {"legal": False, "token": raw["token"]},
                            _board_ref(row["tip"], "line_ply"), "ILLEGAL_CAPTURE_IN_LINE")
            return _set(out, "UNVERIFIABLE", None, {"token": raw["token"]}, None,
                        "PLY_UNBOUND", "UNVERIFIABLE_CLAIM")
    out = _verify_claim(raw, ply, report, polywdl)
    if (board is not None and out["status"] == "REFUTED" and raw["kind"] in ("capture", "check", "mate")
            and raw.get("token") and _needs_unstated_move(raw, rows, board, ply, sentence)):
        out = _base_claim(raw["kind"], raw.get("span", ""), raw.get("predicate"), "board")
        return _set(out, "UNVERIFIABLE", None, {"token": raw["token"]}, None,
                    "PLY_UNBOUND", "UNVERIFIABLE_CLAIM")
    return out


def _assemble_sentences(sentences, board, report, polywdl=None):
    results = []
    for idx, original in enumerate(sentences):
        raw_claims = _extract_claims(original, board, report, polywdl)
        claims = []
        rows = bind(original, board, _TOKEN_RE)
        for k, raw in enumerate(raw_claims):
            verified = _verify_at_ply(dict(raw), rows, board, report, polywdl, original)
            verified["id"] = f"s{idx}.c{k}"
            claims.append(verified)
        statuses = [c["status"] for c in claims]

        if not claims:
            verdict, action, output, label = "UNVERIFIABLE", "keep_labeled", original, "UNVERIFIABLE_CLAIM"
        elif "REFUTED" in statuses:
            verdict, action, output, label = "REFUTED", "strip", "", None
        elif "OVERCLAIMED" in statuses:
            hedged = _hedge_sentence(original, claims, report)
            if hedged is not None:
                verdict, action, output, label = "OVERCLAIMED", "hedge", hedged, None
            else:
                verdict, action, output, label = "UNVERIFIABLE", "keep_labeled", original, "UNHEDGEABLE_OVERCLAIM"
        elif "ABSTAIN" in statuses:
            verdict, action, output, label = "ABSTAIN", "keep_labeled", original, "BLUNDER_HANGS_ABSTAIN"
        elif "VACUOUS" in statuses:
            verdict, action, output, label = "UNVERIFIABLE", "keep_labeled", original, "VACUOUS_CLAIM"
        elif "UNVERIFIABLE" in statuses:
            specific = next((c["label"] for c in claims if c["status"] == "UNVERIFIABLE" and c.get("label")), None)
            verdict, action, output, label = "UNVERIFIABLE", "keep_labeled", original, specific or "UNVERIFIABLE_CLAIM"
        else:
            verdict, action, output, label = "SUPPORTED", "keep", original, None

        checked = [{
            "id": c["id"], "predicate": c["predicate"], "kind": c["kind"],
            "result": c["observed"], "status": "SUPPORTED",
            "verifier": c["verifier"], "evidence_path": c["evidence_path"],
        } for c in claims if c["status"] == "SUPPORTED"]

        results.append({
            "index": idx, "original": original, "output": output,
            "verdict": verdict, "action": action, "label": label,
            "abstain": verdict == "ABSTAIN",
            "claims": claims, "checked_predicates": checked,
        })
    return results


def _guard(report, text, source, context, polywdl=None):
    board = _board_from_report(report)
    sentences = split_sentences(text)
    entries = _assemble_sentences(sentences, board, report, polywdl)

    changed = any(e["action"] != "keep" for e in entries)
    if not changed:
        guarded = text.strip()
    else:
        guarded = "\n".join(e["output"] for e in entries if e["action"] != "strip" and e["output"].strip())

    fallback_used = False
    if not guarded.strip():
        explanation = report.get("explanation")
        if isinstance(explanation, str) and explanation.strip():
            guarded = explanation
            fallback_used = True
        else:
            guarded = ""

    counts = {
        "total": len(entries),
        "kept": sum(1 for e in entries if e["action"] == "keep"),
        "stripped": sum(1 for e in entries if e["action"] == "strip"),
        "hedged": sum(1 for e in entries if e["action"] == "hedge"),
        "labeled": sum(1 for e in entries if e["action"] == "keep_labeled"),
    }
    result = {
        "schema": SCHEMA,
        "guard_version": GUARD_VERSION,
        "source": source,
        "source_schema": report.get("schema"),
        "input_text_sha256": _sha_text(text),
        "report_sha256": _report_sha(report),
        "sentences": entries,
        "guarded_text": guarded,
        "counts": counts,
        "fallback_used": fallback_used,
        "error": None,
        "residual_error_rate": None,
        "residual_protocol": RESIDUAL_PROTOCOL,
    }
    if isinstance(context, dict):
        result["context"] = {k: context[k] for k in sorted(context)}
    if polywdl is not None:
        result["polywdl_context_sha256"] = (polywdl.get("context_sha256")
                                            if isinstance(polywdl, dict) else None)
    return result


def _fail_open(report, text, source, exc, context):
    original = text if isinstance(text, str) else ""
    fallback = _safe_get(report, "explanation") if original.strip() == "" else None
    fallback = fallback if isinstance(fallback, str) else ""
    guarded = original if original.strip() else fallback
    return {
        "schema": SCHEMA,
        "guard_version": GUARD_VERSION,
        "source": source,
        "source_schema": _safe_get(report, "schema"),
        "input_text_sha256": _sha_text(text),
        "report_sha256": _report_sha(report),
        "sentences": [],
        "guarded_text": guarded,
        "counts": {"total": 0, "kept": 0, "stripped": 0, "hedged": 0, "labeled": 0},
        "fallback_used": bool((not (isinstance(text, str) and text.strip())) and fallback),
        "error": f"{type(exc).__name__}: {exc}",
        "residual_error_rate": None,
        "residual_protocol": RESIDUAL_PROTOCOL,
    }


def _append_log(result, text, log_path, keep_text_in_log, context):
    def digest(s):
        return "sha256:" + hashlib.sha256(s.encode("utf-8")).hexdigest()
    entries = result.get("sentences") or []
    row = {
        "schema": LOG_SCHEMA,
        "logged_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "guard_version": GUARD_VERSION,
        "source": result.get("source"),
        "input_sha256": result.get("input_text_sha256"),
        "report_sha256": result.get("report_sha256"),
        "model": (context or {}).get("model") if isinstance(context, dict) else None,
        "counts": result.get("counts"),
        "fallback_used": result.get("fallback_used"),
        "error": result.get("error"),
        "stripped": [digest(e["original"]) for e in entries if e["action"] == "strip"],
        "hedged": [digest(e["original"]) for e in entries if e["action"] == "hedge"],
        "labeled": [digest(e["original"]) for e in entries if e["action"] == "keep_labeled"],
        "residual_error_rate": None,
        "residual_protocol_version": "UNMEASURED",
    }
    if keep_text_in_log:
        row["input_text"] = text if isinstance(text, str) else None
        row["original_sentences"] = [e["original"] for e in entries]
    line = json.dumps(row, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    path = Path(log_path)
    if path.parent and not path.parent.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def guard_explanation(report, text, *, source="model_draft", log_path=None,
                      keep_text_in_log=False, context=None, polywdl=None):
    """Guard a language draft before display; fail-open, never raises.

    Returns a ``c3x-claim-guard-v1`` dict. ``sentences`` keeps one entry per
    original sentence (deletion is only ``action == "strip"``). When every
    sentence is stripped, ``guarded_text`` falls back to
    ``report["explanation"]`` and ``fallback_used`` is True.
    """
    log_error = None
    try:
        if not isinstance(text, str):
            raise TypeError("TEXT_NOT_A_STRING")
        result = _guard(report, text, source, context, polywdl)
    except Exception as exc:  # fail-open: the draft stays visible
        result = _fail_open(report, text, source, exc, context)
    if log_path:
        try:
            _append_log(result, text, log_path, keep_text_in_log, context)
        except Exception as exc:
            log_error = f"{type(exc).__name__}: {exc}"
    if log_error:
        result["log_error"] = log_error
    return result
