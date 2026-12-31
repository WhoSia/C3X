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


