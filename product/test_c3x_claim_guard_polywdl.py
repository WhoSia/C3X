"""End-to-end tests: PolyWDL bridge context -> claim guard (Q261).

Fixtures are SYNTHETIC (hand-made c3x-assistant-v1 reports, in-memory Polyglot
books and polywdl.eval_shard.v1 records; no engine, no network).
"""
import copy
import json
import unittest

import chess

import c3x_claim_guard as guard
import c3x_polywdl_bridge as bridge

START_FEN = chess.STARTING_FEN
START_KEY = "463b96181691fc9c"
AFTER_E4_FEN = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"


def _pack_move(uci):
    move = chess.Move.from_uci(uci)
    raw = (move.to_square & 7) | (((move.to_square >> 3) & 7) << 3)
    raw |= ((move.from_square & 7) << 6) | (((move.from_square >> 3) & 7) << 9)
    return raw


def _book(entries):
    return b"".join(bridge.RECORD_STRUCT.pack(key, _pack_move(uci), weight, 0)
                    for key, uci, weight in entries)


START_BOOK = _book([
    (int(START_KEY, 16), "e2e4", 30000),
    (int(START_KEY, 16), "d2d4", 20000),
    (int(START_KEY, 16), "g1f3", 15000),
])


def _candidate(uci, san, cp, depth=22, legal_replies=20):
    return {
        "uci": uci, "san": san, "labels": ["추천"], "human_probability": None,
        "score": {"cp": cp, "mate": None, "bound": "none", "depth": depth},
        "main": {"uci": [uci], "san": [san], "frames": [], "events": [],
                 "material_delta": [0], "targets": []},
        "replies": [], "legal_replies": legal_replies, "repeated": None,
        "shared_plans": [], "recurring_targets": [],
    }


def _report(fen=START_FEN, best="e2e4", cp=19):
    board = chess.Board(fen)
    best_san = board.san(chess.Move.from_uci(best))
    return {
        "schema": "c3x-assistant-v1", "fen": fen, "history": [], "best": best,
        "recommendation_score": {"cp": cp, "mate": None, "bound": "none", "depth": 22},
        "candidates": [_candidate(best, best_san, cp),
                       _candidate("g1f3", "Nf3", cp - 5)],
        "policy_available": False, "explanation": "FALLBACK_EXPLANATION",
    }


def _pinned_record(**overrides):
    record = {
        "schema": "polywdl.eval_shard.v1", "shard_id": "s0001", "key": START_KEY,
        "fen": START_FEN, "source": "pinned_sf",
        "engine_name": "Stockfish", "engine_version": "19", "engine_sha256": "a" * 64,
        "depth": 22, "multipv": 3, "nodes": 120000, "hash_mb": 16, "threads": 1,
        "timestamp": "2026-12-31T00:00:00Z", "contributor": "grid-worker",
        "pvs": [
            {"move": "e2e4", "cp": 19, "eval_wdl": [300, 500, 200]},
            {"move": "d2d4", "cp": 15, "eval_wdl": [290, 520, 190]},
            {"move": "g1f3", "cp": 14, "eval_wdl": [285, 525, 190]},
        ],
    }
    record.update(overrides)
    return record


def _cloud_record(**overrides):
    record = {
        "schema": "polywdl.eval_shard.v1", "shard_id": None, "key": START_KEY,
        "fen": START_FEN, "source": "lichess_cloud",
        "engine_name": None, "engine_version": None, "engine_sha256": None,
        "depth": 40, "multipv": 3, "nodes": None, "hash_mb": None, "threads": None,
        "timestamp": "2026-12-31T00:00:00Z", "contributor": None,
        "pvs": [
            {"move": "e2e4", "cp": 22, "eval_wdl": None},
            {"move": "d2d4", "cp": 18, "eval_wdl": None},
            {"move": "g1f3", "cp": 20, "eval_wdl": None},
        ],
    }
    record.update(overrides)
    return record


