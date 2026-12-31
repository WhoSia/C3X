"""Read-only bridge from WhoSia/PolyWDL evidence to C3X commentary context.

Clean-room consumer (no PolyWDL code copied, no network, no engine launched).
It reads either:

  * a standard Polyglot opening book (``.bin``: 16-byte big-endian records
    ``>QHHI`` = key, packed move, weight, learn), or
  * PolyWDL v0.7 eval-shard JSONL records (``polywdl.eval_shard.v1``) whose
    ``source`` (alias ``source_track``) is ``pinned_sf`` or ``lichess_cloud``.

A Polyglot book is reported under the ``master_frequency`` track: its weights
are book frequency, never an engine evaluation (``cp``/``u`` stay ``None``).
Records whose source track is missing, unknown, conflicting or mixed within a
position are rejected with an explicit reason, never silently filled in.

Output is a plain JSON-serialisable dict (``c3x-polywdl-bridge-v1``):
  schema, bridge_version, fen, polyglot_key, evidence_status, primary_track,
  tracks, book | None, eval | None, candidates, near_alternatives,
  entropy_bits, warnings, rejected, context_sha256

``near_alternatives`` counts candidates inside the PolyWDL retention box
(``delta_u <= 5.0 AND delta_cp <= 150``, the top move included). A count of 2
or more therefore means a near alternative exists and "the only move" /
"the best move" claims are not free.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import struct

import chess
import chess.polyglot

SCHEMA = "c3x-polywdl-bridge-v1"
BRIDGE_VERSION = "0.1.0"
EVAL_RECORD_SCHEMA = "polywdl.eval_shard.v1"
RECORD_STRUCT = struct.Struct(">QHHI")
RECORD_BYTES = RECORD_STRUCT.size
ENGINE_TRACK = "pinned_sf"
CLOUD_TRACK = "lichess_cloud"
BOOK_TRACK = "master_frequency"
EVAL_SOURCES = (ENGINE_TRACK, CLOUD_TRACK)
TRACKS = (ENGINE_TRACK, CLOUD_TRACK, BOOK_TRACK)
NEAR_ALT_DU = 5.0
NEAR_ALT_CP = 150
TAU = 1.0
DEFAULT_WDL_MODEL = "sf19"
WDL_COEFFS = {
    "sf19": ([-142.72052667, 372.35176398, -340.71073572, 415.23490212],
             [5.93832785, 15.61267078, -30.57816876, 69.63866711]),
    "sf171": ([-13.50030198, 40.92780883, -36.82753545, 386.83004070],
              [96.53354896, -165.79058388, 90.89679019, 49.29561889]),
}
_MOVE_RE = re.compile(r"^[a-h][1-8][a-h][1-8][qrbn]?$")
_PROMO = {1: chess.KNIGHT, 2: chess.BISHOP, 3: chess.ROOK, 4: chess.QUEEN}


class BridgeError(ValueError):
    """Raised when PolyWDL input violates the standard layout or schema."""


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def material_from_board(board):
    """PolyWDL / Stockfish WDL material count: P + 3N + 3B + 5R + 9Q (both sides)."""
    value = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
    return sum(value.get(p.piece_type, 0) for p in board.piece_map().values())


def wdl_from_cp(cp, material, model=DEFAULT_WDL_MODEL):
    """Stockfish material-based WDL fit, matching PolyWDL's src/wdl.rs."""
    if model not in WDL_COEFFS:
        raise BridgeError("WDL_MODEL_UNKNOWN")
    if not _finite(cp):
        raise BridgeError("WDL_CP_NOT_FINITE")
    m = min(max(int(material), 17), 78) / 58.0
    as_, bs = WDL_COEFFS[model]
    a = ((as_[0] * m + as_[1]) * m + as_[2]) * m + as_[3]
    b = ((bs[0] * m + bs[1]) * m + bs[2]) * m + bs[3]
    v = float(cp) * a / 100.0
    win = 1.0 / (1.0 + math.exp((a - v) / b))
    loss = 1.0 / (1.0 + math.exp((a + v) / b))
    draw = max(0.0, 1.0 - win - loss)
    return {"w": win, "d": draw, "l": loss}


def expected_u_from_cp(cp, material, model=DEFAULT_WDL_MODEL):
    """Expected score u (0..100) from a White-POV cp and the position material."""
    wdl = wdl_from_cp(cp, material, model)
    return 100.0 * (wdl["w"] + 0.5 * wdl["d"])


def expected_u_from_wdl(eval_wdl):
    """Convert permille WDL [w, d, l] (sum 1000) to u (0..100)."""
    if (not isinstance(eval_wdl, (list, tuple)) or len(eval_wdl) != 3
            or not all(_finite(x) for x in eval_wdl) or sum(eval_wdl) != 1000):
        raise BridgeError("EVAL_WDL_INVALID")
    return (float(eval_wdl[0]) + 0.5 * float(eval_wdl[1])) / 10.0


def polyglot_key(fen):
    """Standard Polyglot Zobrist key (16 lowercase hex) for a FEN."""
    return f"{chess.polyglot.zobrist_hash(chess.Board(fen)):016x}"


def decode_polyglot_move(raw, board=None):
    """Decode a packed Polyglot move; castling aliases resolve when a board is given."""
    if not isinstance(raw, int) or raw < 0 or raw > 0xFFFF:
        raise BridgeError("POLYGLOT_MOVE_RANGE")
    to_file, to_rank = raw & 7, (raw >> 3) & 7
    from_file, from_rank = (raw >> 6) & 7, (raw >> 9) & 7
    promo = (raw >> 12) & 7
    if promo > 4:
        raise BridgeError("POLYGLOT_PROMO_INVALID")
    move = chess.Move(chess.square(from_file, from_rank), chess.square(to_file, to_rank),
                      _PROMO.get(promo))
    if board is None:
        return move
    piece = board.piece_at(move.from_square)
    if piece is not None and piece.piece_type == chess.KING and chess.square_file(move.from_square) == 4:
        rank = chess.square_rank(move.from_square)
        for rook_file, king_file in ((7, 6), (0, 2)):
            if move.to_square == chess.square(rook_file, rank):
                alt = chess.Move(move.from_square, chess.square(king_file, rank))
                if alt in board.legal_moves:
                    return alt
    return move


def parse_polyglot_book(data):
    """Validate plain Polyglot bytes; return record dicts (key, move_raw, weight, learn)."""
    if not isinstance(data, (bytes, bytearray)):
        raise BridgeError("BOOK_BYTES_TYPE")
    if len(data) == 0:
        raise BridgeError("BOOK_EMPTY")
    if len(data) % RECORD_BYTES != 0:
        raise BridgeError("BOOK_LENGTH_NOT_MULTIPLE_OF_16")
    rows, prev_key, prev_weight = [], None, None
    totals = {}
    for offset in range(0, len(data), RECORD_BYTES):
        key, move_raw, weight, learn = RECORD_STRUCT.unpack_from(data, offset)
        if weight == 0:
            raise BridgeError("BOOK_WEIGHT_NONPOSITIVE")
        if learn != 0:
            raise BridgeError("BOOK_LEARN_NONZERO")
        if prev_key is not None:
            if key < prev_key:
                raise BridgeError("BOOK_KEY_ORDER_VIOLATION")
            if key == prev_key and weight > prev_weight:
                raise BridgeError("BOOK_WEIGHT_ORDER_VIOLATION")
        rows.append({"key": key, "move_raw": move_raw, "weight": weight, "learn": learn})
        totals[key] = totals.get(key, 0) + weight
        prev_key, prev_weight = key, weight
    if any(total > 65535 for total in totals.values()):
        raise BridgeError("BOOK_WEIGHT_SUM_OVER_65535")
    return rows


def _key_range(rows, key):
    lo, hi = 0, len(rows)
    while lo < hi:
        mid = (lo + hi) // 2
        if rows[mid]["key"] < key:
            lo = mid + 1
        else:
            hi = mid
    start = lo
    while lo < len(rows) and rows[lo]["key"] == key:
        lo += 1
    return start, lo


def _shares(weights):
    total = sum(weights)
    return [w / total for w in weights], total


def _entropy_bits(shares):
    return -sum(p * math.log2(p) for p in shares if p > 0)


def book_context(board, rows):
    """Position-level book view: in_book vs out_of_book plus the move distribution."""
    key = chess.polyglot.zobrist_hash(board)
    start, end = _key_range(rows, key)
    if start == end:
        return {"in_book": False, "entries": [], "total_weight": 0,
                "entropy_bits": None, "top_share": None}
    entries = []
    for row in rows[start:end]:
        move = decode_polyglot_move(row["move_raw"], board)
        if move not in board.legal_moves:
            raise BridgeError("BOOK_MOVE_ILLEGAL")
        entries.append({"move": move.uci(), "san": board.san(move), "weight": row["weight"]})
    entries.sort(key=lambda e: (-e["weight"], e["move"]))
    shares, total = _shares([e["weight"] for e in entries])
    for entry, share in zip(entries, shares):
        entry.update({"share": round(share, 6), "source_track": BOOK_TRACK,
                      "cp": None, "mate": None, "u": None,
                      "delta_u": None, "delta_cp": None})
    entropy = _entropy_bits(shares)
    return {"in_book": True, "entries": entries, "total_weight": total,
            "entropy_bits": round(entropy, 6), "top_share": round(shares[0], 6)}


def record_source_track(record):
    """Return (track, reason). ``source`` is canonical; ``source_track`` is an alias."""
    if not isinstance(record, dict):
        return None, "EVAL_RECORD_TYPE"
    primary, alias = record.get("source"), record.get("source_track")
    if primary is not None and alias is not None and primary != alias:
        return None, "SOURCE_FIELD_CONFLICT"
    track = primary if primary is not None else alias
    if track is None:
        return None, "SOURCE_TRACK_MISSING"
    if track not in EVAL_SOURCES:
        return None, "SOURCE_TRACK_UNKNOWN"
    return track, None


def validate_eval_record(record):
    """Return a list of rejection reasons; empty list means the record is valid."""
    if not isinstance(record, dict):
        return ["EVAL_RECORD_TYPE"]
    reasons = []
    track, track_reason = record_source_track(record)
    if track_reason:
        reasons.append(track_reason)
    if record.get("schema") != EVAL_RECORD_SCHEMA:
        reasons.append("EVAL_SCHEMA_MISMATCH")
    key = record.get("key")
    key_ok = isinstance(key, str) and bool(re.fullmatch(r"[0-9a-f]{16}", key))
    if not key_ok:
        reasons.append("EVAL_KEY_INVALID")
    board = None
    fen = record.get("fen")
    if not isinstance(fen, str) or not fen.strip():
        reasons.append("EVAL_FEN_INVALID")
    else:
        try:
            board = chess.Board(fen)
            if key_ok and f"{chess.polyglot.zobrist_hash(board):016x}" != key:
                reasons.append("KEY_FEN_MISMATCH")
        except Exception:
            reasons.append("EVAL_FEN_INVALID")
            board = None
    depth, multipv = record.get("depth"), record.get("multipv")
    if type(depth) is not int or depth < 1:
        reasons.append("EVAL_DEPTH_INVALID")
    if type(multipv) is not int or multipv < 1:
        reasons.append("EVAL_MULTIPV_INVALID")
    if track == ENGINE_TRACK:
        for field in ("engine_name", "engine_version", "engine_sha256", "contributor", "shard_id"):
            if not isinstance(record.get(field), str) or not record.get(field):
                reasons.append("ENGINE_FIELD_MISSING_" + field.upper())
        for field in ("nodes", "hash_mb", "threads"):
            if type(record.get(field)) is not int or record.get(field) < 0:
                reasons.append("ENGINE_FIELD_MISSING_" + field.upper())
        sha = record.get("engine_sha256")
        if isinstance(sha, str) and not re.fullmatch(r"[0-9a-f]{64}", sha):
            reasons.append("ENGINE_SHA256_INVALID")
    pvs = record.get("pvs")
    if not isinstance(pvs, list) or not pvs:
        reasons.append("EVAL_PVS_EMPTY")
        return reasons
    if track == ENGINE_TRACK and len(pvs) != multipv:
        reasons.append("EVAL_PV_COUNT_NE_MULTIPV")
    seen_moves = set()
    for pv in pvs:
        if not isinstance(pv, dict):
            reasons.append("EVAL_PV_TYPE")
            continue
        moved = pv.get("move")
        if not isinstance(moved, str) or not _MOVE_RE.match(moved):
            reasons.append("EVAL_PV_MOVE_INVALID")
            continue
        if moved in seen_moves:
            reasons.append("EVAL_PV_MOVE_DUPLICATED")
        seen_moves.add(moved)
        if board is not None:
            try:
                if chess.Move.from_uci(moved) not in board.legal_moves:
                    reasons.append("EVAL_PV_MOVE_ILLEGAL")
            except Exception:
                reasons.append("EVAL_PV_MOVE_INVALID")
        has_cp = "cp" in pv and pv.get("cp") is not None
        has_mate = "mate" in pv and pv.get("mate") is not None
        if has_cp == has_mate:
            reasons.append("EVAL_PV_SCORE_AMBIGUOUS")
        elif has_cp and type(pv.get("cp")) is not int:
            reasons.append("EVAL_PV_CP_INVALID")
        elif has_mate and type(pv.get("mate")) is not int:
            reasons.append("EVAL_PV_MATE_INVALID")
        wdl = pv.get("eval_wdl")
        if track == ENGINE_TRACK:
            if not (isinstance(wdl, list) and len(wdl) == 3
                    and all(type(x) is int for x in wdl) and sum(wdl) == 1000):
                reasons.append("EVAL_PV_WDL_INVALID")
        elif wdl is not None and not (isinstance(wdl, list) and len(wdl) == 3
                                      and all(type(x) is int for x in wdl) and sum(wdl) == 1000):
            reasons.append("EVAL_PV_WDL_INVALID")
    return reasons


def parse_eval_jsonl(payload):
    """Parse JSONL text (or an iterable of lines/dicts) into accepted + rejected records."""
    items = payload.splitlines() if isinstance(payload, str) else list(payload or [])
    accepted, rejected = [], []
    for index, item in enumerate(items):
        if isinstance(item, str):
            if not item.strip():
                continue
            try:
                record = json.loads(item)
            except Exception:
                rejected.append({"index": index, "reason": "JSON_DECODE_ERROR"})
                continue
        else:
            record = item
        reasons = validate_eval_record(record)
        track = record_source_track(record)[0] if isinstance(record, dict) else None
        if reasons:
            rejected.append({"index": index, "reason": reasons[0], "reasons": reasons,
                             "key": record.get("key") if isinstance(record, dict) else None,
                             "source_track": track})
        else:
            accepted.append({"index": index, "record": record, "source_track": track})
    return accepted, rejected


def _strength_key(candidate):
    u = candidate["u"]
    return (-(u if u is not None else -1e9), candidate["order"])


def _wdl_u(pv, cp, mate, material, wdl_model):
    wdl = pv.get("eval_wdl")
    if isinstance(wdl, list) and len(wdl) == 3 and all(type(x) is int for x in wdl) and sum(wdl) == 1000:
        return expected_u_from_wdl(wdl), "eval_wdl"
    if cp is not None:
        return expected_u_from_cp(cp, material, wdl_model), "wdl_from_cp"
    if mate is not None:
        return (100.0 if mate > 0 else 0.0), "mate_sign"
    return None, None


def eval_context_for_fen(fen, accepted, wdl_model=DEFAULT_WDL_MODEL):
    """Position-level eval view; rejects mixed source tracks for the same key."""
    board = chess.Board(fen)
    key_hex = f"{chess.polyglot.zobrist_hash(board):016x}"
    matches = [item for item in accepted if item["record"].get("key") == key_hex]
    if not matches:
        return None, None, [], []
    tracks = sorted({item["source_track"] for item in matches})
    if len(tracks) > 1:
        rejected = [{"kind": "eval", "reason": "MIXED_SOURCE_TRACKS", "key": key_hex,
                     "source_tracks": tracks, "indexes": [m["index"] for m in matches]}]
        return None, None, tracks, rejected
    track = tracks[0]
    matches.sort(key=lambda m: (-m["record"]["depth"], -m["record"]["multipv"],
                                -(m["record"].get("nodes") or 0), m["index"]))
    chosen = matches[0]
    record = chosen["record"]
    material = material_from_board(board)
    candidates = []
    for order, pv in enumerate(record["pvs"]):
        cp, mate = pv.get("cp"), pv.get("mate")
        u, u_source = _wdl_u(pv, cp, mate, material, wdl_model)
        move = chess.Move.from_uci(pv["move"])
        candidates.append({"order": order, "move": pv["move"], "san": board.san(move),
                           "cp": cp, "mate": mate,
                           "eval_wdl": list(pv["eval_wdl"]) if isinstance(pv.get("eval_wdl"), list) else None,
                           "u": round(u, 6) if u is not None else None,
                           "u_source": u_source, "source_track": track,
                           "delta_u": None, "delta_cp": None})
    candidates.sort(key=_strength_key)
    top = candidates[0]
    for candidate in candidates:
        if top["u"] is not None and candidate["u"] is not None:
            candidate["delta_u"] = round(top["u"] - candidate["u"], 4)
        if top["cp"] is not None and candidate["cp"] is not None:
            candidate["delta_cp"] = top["cp"] - candidate["cp"]
    near = sum(1 for c in candidates
               if c["delta_u"] is not None and c["delta_u"] <= NEAR_ALT_DU
               and (c["delta_cp"] is None or c["delta_cp"] <= NEAR_ALT_CP))
    u_values = [c["u"] for c in candidates if c["u"] is not None]
    if u_values:
        u_max = max(u_values)
        weights = [math.exp((u - u_max) / TAU) for u in u_values]
        shares, _ = _shares(weights)
        entropy = round(_entropy_bits(shares), 6)
    else:
        entropy = None
    legal_count = len(list(board.legal_moves))
    view = {
        "source_track": track,
        "record_index": chosen["index"],
        "pov": "white",
        "depth": record["depth"],
        "multipv": record["multipv"],
        "nodes": record.get("nodes"),
        "engine_name": record.get("engine_name"),
        "engine_version": record.get("engine_version"),
        "engine_sha256": record.get("engine_sha256"),
        "candidates": candidates,
        "near_alternatives": near,
        "best_move": top["move"],
        "best_san": top["san"],
        "delta_u": top["delta_u"],
        "cp_gap": top["delta_cp"],
        "entropy_bits": entropy,
        "legal_moves": legal_count,
        "full_legal_coverage": len(candidates) >= legal_count,
    }
    return view, track, tracks, []


def _context_digest(context):
    body = {k: v for k, v in context.items() if k != "context_sha256"}
    blob = json.dumps(body, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def build_context(fen, *, book=None, eval_records=None, wdl_model=DEFAULT_WDL_MODEL):
    """Build the read-only ``c3x-polywdl-bridge-v1`` context for one FEN."""
    board = chess.Board(fen)
    key_hex = f"{chess.polyglot.zobrist_hash(board):016x}"
    warnings, rejected = [], []
    book_view = None
    if book is not None:
        try:
            book_view = book_context(board, parse_polyglot_book(book))
        except BridgeError as exc:
            rejected.append({"kind": "book", "reason": str(exc)})
        except Exception:
            rejected.append({"kind": "book", "reason": "BOOK_PARSE_ERROR"})
    eval_view, track, tracks, mixed = None, None, [], []
    if eval_records is not None:
        accepted, parse_rejected = parse_eval_jsonl(eval_records)
        for item in parse_rejected:
            rejected.append(dict(item, kind="eval_record"))
        eval_view, track, tracks, mixed = eval_context_for_fen(fen, accepted, wdl_model)
        rejected.extend(mixed)
    in_book = bool(book_view and book_view["in_book"])
    if book_view is not None and not in_book:
        warnings.append("OUT_OF_BOOK")
    if mixed:
        warnings.append("MIXED_SOURCE_TRACKS")
    if in_book:
        tracks = sorted(set(tracks) | {BOOK_TRACK})
        if track is None:
            track = BOOK_TRACK
    if eval_view is not None or in_book:
        status = "ok"
    elif rejected:
        status = "rejected"
    else:
        status = "empty"
    for item in rejected:
        warnings.append("REJECTED:" + str(item.get("reason")))
    candidates = eval_view["candidates"] if eval_view is not None else (
        book_view["entries"] if in_book else [])
    context = {
        "schema": SCHEMA,
        "bridge_version": BRIDGE_VERSION,
        "fen": board.fen(en_passant="fen"),
        "polyglot_key": key_hex,
        "evidence_status": status,
        "primary_track": track,
        "tracks": tracks,
        "book": book_view,
        "eval": eval_view,
        "candidates": candidates,
        "near_alternatives": eval_view["near_alternatives"] if eval_view is not None else None,
        "entropy_bits": (eval_view["entropy_bits"] if eval_view is not None
                         else (book_view["entropy_bits"] if in_book else None)),
        "warnings": warnings,
        "rejected": rejected,
    }
    context["context_sha256"] = _context_digest(context)
    return context
