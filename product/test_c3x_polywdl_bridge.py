"""Fixture tests for the read-only PolyWDL -> C3X evidence bridge.

All books and eval records here are SYNTHETIC (built in-memory, no engine, no
network). Polyglot books are packed with the standard ``>QHHI`` layout so the
repository never carries a ``.bin`` artifact.
"""
import copy
import json
import unittest

import chess

import c3x_polywdl_bridge as bridge

START_FEN = chess.STARTING_FEN
START_KEY = "463b96181691fc9c"
AFTER_E4_FEN = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
CASTLE_FEN = "r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R3K2R w KQkq - 0 1"


def _pack_move(uci):
    move = chess.Move.from_uci(uci)
    raw = (move.to_square & 7) | (((move.to_square >> 3) & 7) << 3)
    raw |= ((move.from_square & 7) << 6) | (((move.from_square >> 3) & 7) << 9)
    if move.promotion:
        raw |= {chess.KNIGHT: 1, chess.BISHOP: 2, chess.ROOK: 3, chess.QUEEN: 4}[move.promotion] << 12
    return raw


def _book(entries, learn=0):
    return b"".join(bridge.RECORD_STRUCT.pack(key, _pack_move(uci), weight, learn)
                    for key, uci, weight in entries)


START_BOOK = _book([
    (int(START_KEY, 16), "e2e4", 30000),
    (int(START_KEY, 16), "d2d4", 20000),
    (int(START_KEY, 16), "g1f3", 15000),
])


def _pinned_record(**overrides):
    record = {
        "schema": "polywdl.eval_shard.v1", "shard_id": "s0001", "key": START_KEY,
        "fen": START_FEN, "source": "pinned_sf",
        "engine_name": "Stockfish", "engine_version": "19",
        "engine_sha256": "a" * 64, "depth": 22, "multipv": 3, "nodes": 120000,
        "hash_mb": 16, "threads": 1, "timestamp": "2026-12-31T00:00:00Z",
        "contributor": "grid-worker",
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


class WdlModelTests(unittest.TestCase):
    def test_cp_100_is_exactly_fifty_percent_win(self):
        for material in (17, 40, 58, 78, 99):
            wdl = bridge.wdl_from_cp(100, material)
            self.assertAlmostEqual(wdl["w"], 0.5, places=12)
            self.assertAlmostEqual(wdl["w"] + wdl["d"] + wdl["l"], 1.0, places=12)

    def test_sf19_start_material_table(self):
        self.assertAlmostEqual(bridge.expected_u_from_cp(19, 78), 51.4796, places=4)
        self.assertAlmostEqual(bridge.expected_u_from_cp(50, 78), 55.8864, places=4)
        self.assertAlmostEqual(bridge.expected_u_from_cp(100, 78), 74.9825, places=4)

    def test_symmetric_and_clamped(self):
        pos = bridge.expected_u_from_cp(30, 78)
        neg = bridge.expected_u_from_cp(-30, 78)
        self.assertAlmostEqual(pos + neg, 100.0, places=9)
        self.assertEqual(bridge.wdl_from_cp(0, 0), bridge.wdl_from_cp(0, 17))
        self.assertEqual(bridge.wdl_from_cp(0, 200), bridge.wdl_from_cp(0, 78))

    def test_eval_wdl_permille_conversion(self):
        self.assertAlmostEqual(bridge.expected_u_from_wdl([300, 500, 200]), 55.0, places=9)
        for bad in ([300, 500], [300, 500, 199], [300, 500, 200, 0], None, "300,500,200"):
            with self.assertRaises(bridge.BridgeError):
                bridge.expected_u_from_wdl(bad)

    def test_material_count(self):
        self.assertEqual(bridge.material_from_board(chess.Board(START_FEN)), 78)
        self.assertEqual(bridge.material_from_board(chess.Board(AFTER_E4_FEN)), 78)
        self.assertEqual(bridge.material_from_board(
            chess.Board("4k3/8/8/8/8/8/4P3/4K3 w - - 0 1")), 1)

    def test_unknown_model_and_non_finite_cp_rejected(self):
        with self.assertRaises(bridge.BridgeError):
            bridge.wdl_from_cp(0, 78, "sf99")
        with self.assertRaises(bridge.BridgeError):
            bridge.wdl_from_cp(float("nan"), 78)
        with self.assertRaises(bridge.BridgeError):
            bridge.wdl_from_cp(float("inf"), 78)


