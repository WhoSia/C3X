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


class PolyglotBookTests(unittest.TestCase):
    def test_startpos_polyglot_key(self):
        self.assertEqual(bridge.polyglot_key(START_FEN), START_KEY)

    def test_in_book_distribution_and_book_track(self):
        context = bridge.build_context(START_FEN, book=START_BOOK)
        self.assertEqual(context["evidence_status"], "ok")
        self.assertEqual(context["primary_track"], bridge.BOOK_TRACK)
        self.assertEqual(context["tracks"], [bridge.BOOK_TRACK])
        self.assertIsNone(context["eval"])
        book = context["book"]
        self.assertTrue(book["in_book"])
        self.assertEqual(book["total_weight"], 65000)
        self.assertEqual([e["move"] for e in book["entries"]], ["e2e4", "d2d4", "g1f3"])
        self.assertAlmostEqual(book["entries"][0]["share"], 30000 / 65000, places=6)
        self.assertAlmostEqual(book["top_share"], 30000 / 65000, places=6)
        self.assertAlmostEqual(book["entropy_bits"], 1.526235, places=4)
        for entry in book["entries"]:
            self.assertEqual(entry["source_track"], bridge.BOOK_TRACK)
            self.assertIsNone(entry["cp"])
            self.assertIsNone(entry["u"])
            self.assertIsNone(entry["delta_u"])
        self.assertEqual(context["candidates"], book["entries"])
        self.assertIsNone(context["near_alternatives"])
        self.assertAlmostEqual(context["entropy_bits"], book["entropy_bits"], places=9)

    def test_out_of_book_position_is_explicit(self):
        context = bridge.build_context(AFTER_E4_FEN, book=START_BOOK)
        self.assertEqual(context["evidence_status"], "empty")
        self.assertFalse(context["book"]["in_book"])
        self.assertEqual(context["book"]["entries"], [])
        self.assertIsNone(context["book"]["entropy_bits"])
        self.assertIn("OUT_OF_BOOK", context["warnings"])
        self.assertEqual(context["candidates"], [])

    def test_unsorted_or_mixed_book_rejected(self):
        key = int(START_KEY, 16)
        descending = _book([(key + 1, "e2e4", 100), (key, "d2d4", 100)])
        context = bridge.build_context(START_FEN, book=descending)
        self.assertEqual(context["evidence_status"], "rejected")
        self.assertEqual(context["rejected"][0]["reason"], "BOOK_KEY_ORDER_VIOLATION")
        self.assertIsNone(context["book"])
        self.assertIn("REJECTED:BOOK_KEY_ORDER_VIOLATION", context["warnings"])
        mixed_weights = _book([(key, "d2d4", 100), (key, "e2e4", 500)])
        context2 = bridge.build_context(START_FEN, book=mixed_weights)
        self.assertEqual(context2["rejected"][0]["reason"], "BOOK_WEIGHT_ORDER_VIOLATION")

    def test_malformed_book_layouts_rejected(self):
        key = int(START_KEY, 16)
        cases = {
            "BOOK_LENGTH_NOT_MULTIPLE_OF_16": START_BOOK[:-1],
            "BOOK_EMPTY": b"",
            "BOOK_WEIGHT_NONPOSITIVE": _book([(key, "e2e4", 0)]),
            "BOOK_LEARN_NONZERO": _book([(key, "e2e4", 100)], learn=1),
            "BOOK_WEIGHT_SUM_OVER_65535": _book([(key, "e2e4", 40000), (key, "d2d4", 30000)]),
            "BOOK_MOVE_ILLEGAL": _book([(key, "e2e5", 100)]),
        }
        for reason, data in cases.items():
            context = bridge.build_context(START_FEN, book=data)
            self.assertEqual(context["evidence_status"], "rejected", reason)
            self.assertEqual(context["rejected"][0]["reason"], reason)
        with self.assertRaises(bridge.BridgeError):
            bridge.parse_polyglot_book("not-bytes")

    def test_castling_alias_resolves_to_legal_castle(self):
        key = int(bridge.polyglot_key(CASTLE_FEN), 16)
        book = _book([(key, "e1h1", 100), (key, "e1a1", 90)])
        context = bridge.build_context(CASTLE_FEN, book=book)
        self.assertEqual(context["evidence_status"], "ok")
        entries = context["book"]["entries"]
        self.assertEqual([e["move"] for e in entries], ["e1g1", "e1c1"])
        self.assertEqual([e["san"] for e in entries], ["O-O", "O-O-O"])
        direct = _book([(key, "e1g1", 100)])
        context2 = bridge.build_context(CASTLE_FEN, book=direct)
        self.assertEqual(context2["book"]["entries"][0]["san"], "O-O")
        with self.assertRaises(bridge.BridgeError):
            bridge.decode_polyglot_move(0x5000)

    def test_book_context_is_deterministic_and_digest_changes(self):
        first = bridge.build_context(START_FEN, book=START_BOOK)
        second = bridge.build_context(START_FEN, book=START_BOOK)
        self.assertEqual(first["context_sha256"], second["context_sha256"])
        other = bridge.build_context(START_FEN, book=_book([
            (int(START_KEY, 16), "e2e4", 65000)]))
        self.assertNotEqual(first["context_sha256"], other["context_sha256"])


class EvalRecordTests(unittest.TestCase):
    def test_pinned_eval_context(self):
        context = bridge.build_context(START_FEN, eval_records=[_pinned_record()])
        self.assertEqual(context["evidence_status"], "ok")
        self.assertEqual(context["primary_track"], bridge.ENGINE_TRACK)
        view = context["eval"]
        self.assertEqual(view["depth"], 22)
        self.assertEqual(view["multipv"], 3)
        self.assertEqual(view["source_track"], "pinned_sf")
        self.assertEqual(view["pov"], "white")
        self.assertEqual(view["best_move"], "e2e4")
        self.assertEqual(context["near_alternatives"], 3)
        self.assertAlmostEqual(context["entropy_bits"], 1.575547, places=4)
        self.assertFalse(view["full_legal_coverage"])
        self.assertEqual(view["legal_moves"], 20)
        moves = [(c["move"], c["u"], c["delta_u"], c["delta_cp"]) for c in view["candidates"]]
        self.assertEqual(moves[0], ("e2e4", 55.0, 0.0, 0))
        self.assertEqual(moves[1], ("d2d4", 55.0, 0.0, 4))
        self.assertEqual(moves[2], ("g1f3", 54.75, 0.25, 5))
        self.assertEqual(context["candidates"], view["candidates"])

    def test_cloud_eval_uses_cp_when_wdl_is_null(self):
        context = bridge.build_context(START_FEN, eval_records=[_cloud_record()])
        self.assertEqual(context["primary_track"], bridge.CLOUD_TRACK)
        view = context["eval"]
        self.assertEqual(view["best_move"], "e2e4")
        by_move = {c["move"]: c for c in view["candidates"]}
        self.assertEqual(by_move["e2e4"]["u_source"], "wdl_from_cp")
        self.assertIsNone(by_move["e2e4"]["eval_wdl"])
        self.assertEqual(by_move["g1f3"]["delta_cp"], 2)
        self.assertEqual(by_move["d2d4"]["delta_cp"], 4)
        self.assertEqual(context["near_alternatives"], 3)
        self.assertTrue(all(c["source_track"] == "lichess_cloud" for c in view["candidates"]))

    def test_source_track_alias_and_conflict(self):
        aliased = _pinned_record()
        aliased["source_track"] = aliased.pop("source")
        context = bridge.build_context(START_FEN, eval_records=[aliased])
        self.assertEqual(context["primary_track"], "pinned_sf")
        conflict = _pinned_record(source_track="lichess_cloud")
        context2 = bridge.build_context(START_FEN, eval_records=[conflict])
        self.assertEqual(context2["evidence_status"], "rejected")
        self.assertEqual(context2["rejected"][0]["reason"], "SOURCE_FIELD_CONFLICT")

    def test_missing_and_unknown_source_track_rejected(self):
        missing = _pinned_record()
        missing.pop("source")
        context = bridge.build_context(START_FEN, eval_records=[missing])
        self.assertEqual(context["evidence_status"], "rejected")
        self.assertIsNone(context["eval"])
        self.assertEqual(context["rejected"][0]["reason"], "SOURCE_TRACK_MISSING")
        self.assertIn("REJECTED:SOURCE_TRACK_MISSING", context["warnings"])
        unknown = _pinned_record(source="engine_local")
        context2 = bridge.build_context(START_FEN, eval_records=[unknown])
        self.assertEqual(context2["rejected"][0]["reason"], "SOURCE_TRACK_UNKNOWN")

    def test_mixed_source_tracks_for_same_position_rejected(self):
        records = [json.dumps(_pinned_record()), json.dumps(_cloud_record())]
        context = bridge.build_context(START_FEN, eval_records=records)
        self.assertEqual(context["evidence_status"], "rejected")
        self.assertIsNone(context["eval"])
        reject = context["rejected"][0]
        self.assertEqual(reject["reason"], "MIXED_SOURCE_TRACKS")
        self.assertEqual(reject["source_tracks"], ["lichess_cloud", "pinned_sf"])
        self.assertIn("MIXED_SOURCE_TRACKS", context["warnings"])


class EvalRecordValidationTests(unittest.TestCase):
    def test_record_validation_rejections(self):
        bad_cases = [
            (dict(_pinned_record(schema="polywdl.eval_shard.v0")), "EVAL_SCHEMA_MISMATCH"),
            (dict(_pinned_record(key="XYZ")), "EVAL_KEY_INVALID"),
            (dict(_pinned_record(fen=AFTER_E4_FEN)), "KEY_FEN_MISMATCH"),
            (dict(_pinned_record(engine_name=None)), "ENGINE_FIELD_MISSING_ENGINE_NAME"),
            (dict(_pinned_record(engine_sha256="abc")), "ENGINE_SHA256_INVALID"),
            (dict(_pinned_record(depth=0)), "EVAL_DEPTH_INVALID"),
            (dict(_pinned_record(multipv=0)), "EVAL_MULTIPV_INVALID"),
            (dict(_pinned_record(multipv=2)), "EVAL_PV_COUNT_NE_MULTIPV"),
            (dict(_pinned_record(pvs=[])), "EVAL_PVS_EMPTY"),
            (dict(_pinned_record(pvs=[{"move": "e2e5", "cp": 1, "eval_wdl": [1, 1, 998]}])),
             "EVAL_PV_MOVE_ILLEGAL"),
            (dict(_pinned_record(pvs=[{"move": "e2e4", "cp": 1, "eval_wdl": [1, 1, 998]},
                                      {"move": "e2e4", "cp": 2, "eval_wdl": [1, 1, 998]}])),
             "EVAL_PV_MOVE_DUPLICATED"),
            (dict(_pinned_record(pvs=[{"move": "e2e4", "cp": 1, "mate": 1,
                                       "eval_wdl": [1, 1, 998]}])), "EVAL_PV_SCORE_AMBIGUOUS"),
            (dict(_pinned_record(pvs=[{"move": "e2e4", "cp": 1, "eval_wdl": [1, 1, 1]}])),
             "EVAL_PV_WDL_INVALID"),
        ]
        for record, reason in bad_cases:
            context = bridge.build_context(START_FEN, eval_records=[record])
            self.assertEqual(context["evidence_status"], "rejected", reason)
            self.assertIn(reason, context["rejected"][0]["reasons"])
            self.assertEqual(context["rejected"][0]["reason"], context["rejected"][0]["reasons"][0])

    def test_single_pv_record_and_mate_score(self):
        single = _pinned_record(multipv=1, pvs=[
            {"move": "e2e4", "cp": 19, "eval_wdl": [300, 500, 200]}])
        context = bridge.build_context(START_FEN, eval_records=[single])
        self.assertEqual(context["near_alternatives"], 1)
        self.assertEqual(context["entropy_bits"], 0.0)
        self.assertFalse(context["eval"]["full_legal_coverage"])
        mate = _pinned_record(multipv=2, pvs=[
            {"move": "d2d4", "mate": 3, "eval_wdl": [990, 10, 0]},
            {"move": "e2e4", "cp": 19, "eval_wdl": [300, 500, 200]}])
        context2 = bridge.build_context(START_FEN, eval_records=[mate])
        top = context2["eval"]["candidates"][0]
        self.assertEqual(top["move"], "d2d4")
        self.assertEqual(top["u"], 99.5)
        self.assertIsNone(top["delta_cp"])
        self.assertEqual(context2["eval"]["candidates"][1]["delta_cp"], None)

    def test_highest_depth_record_selected(self):
        shallow = _pinned_record(depth=18, multipv=1, pvs=[
            {"move": "d2d4", "cp": 99, "eval_wdl": [400, 500, 100]}])
        deep = _pinned_record(depth=22)
        context = bridge.build_context(START_FEN, eval_records=[shallow, deep])
        self.assertEqual(context["eval"]["depth"], 22)
        self.assertEqual(context["eval"]["best_move"], "e2e4")

    def test_jsonl_parsing_skips_blank_and_keeps_valid_after_bad_line(self):
        payload = "\n{not json}\n" + json.dumps(_pinned_record()) + "\n\n"
        context = bridge.build_context(START_FEN, eval_records=payload)
        self.assertEqual(context["evidence_status"], "ok")
        reasons = [r["reason"] for r in context["rejected"]]
        self.assertEqual(reasons, ["JSON_DECODE_ERROR"])


class ContextIntegrationTests(unittest.TestCase):
    def test_book_and_eval_keep_tracks_separate(self):
        context = bridge.build_context(START_FEN, book=START_BOOK,
                                       eval_records=[_pinned_record()])
        self.assertEqual(context["evidence_status"], "ok")
        self.assertEqual(context["primary_track"], "pinned_sf")
        self.assertEqual(context["tracks"], ["master_frequency", "pinned_sf"])
        self.assertTrue(context["book"]["in_book"])
        self.assertIsNotNone(context["eval"])
        self.assertEqual(context["candidates"], context["eval"]["candidates"])
        self.assertEqual(context["near_alternatives"], 3)

    def test_out_of_book_plus_eval_is_still_ok(self):
        key = bridge.polyglot_key(AFTER_E4_FEN)
        record = _cloud_record(
            key=key, fen=AFTER_E4_FEN, multipv=2,
            pvs=[{"move": "e7e5", "cp": 22, "eval_wdl": None},
                 {"move": "c7c5", "cp": 20, "eval_wdl": None}])
        context = bridge.build_context(AFTER_E4_FEN, book=START_BOOK, eval_records=[record])
        self.assertEqual(context["evidence_status"], "ok")
        self.assertEqual(context["primary_track"], "lichess_cloud")
        self.assertIn("OUT_OF_BOOK", context["warnings"])

    def test_digest_is_stable_and_excludes_itself(self):
        context = bridge.build_context(START_FEN, eval_records=[_pinned_record()])
        body = copy.deepcopy(context)
        digest = body.pop("context_sha256")
        self.assertEqual(bridge._context_digest(body), digest)
        tampered = copy.deepcopy(context)
        tampered["eval"]["candidates"][0]["cp"] = 999
        self.assertNotEqual(bridge._context_digest(tampered), digest)

    def test_invalid_fen_raises(self):
        with self.assertRaises(ValueError):
            bridge.build_context("not a fen", book=START_BOOK)

    def test_context_is_plain_json_and_does_not_mutate_inputs(self):
        record = _pinned_record()
        data = json.dumps(record, sort_keys=True)
        context = bridge.build_context(START_FEN, book=START_BOOK,
                                       eval_records=[record])
        json.dumps(context, allow_nan=False)
        self.assertEqual(json.dumps(record, sort_keys=True), data)
        self.assertEqual(context["schema"], bridge.SCHEMA)
        self.assertEqual(context["bridge_version"], bridge.BRIDGE_VERSION)
        for key in ("fen", "polyglot_key", "evidence_status", "primary_track", "tracks",
                    "book", "eval", "candidates", "near_alternatives", "entropy_bits",
                    "warnings", "rejected", "context_sha256"):
            self.assertIn(key, context)


if __name__ == "__main__":
    unittest.main()
