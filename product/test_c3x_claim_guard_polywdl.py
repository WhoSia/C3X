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


def _ctx(**kwargs):
    return bridge.build_context(START_FEN, **kwargs)


PINNED_CTX = _ctx(eval_records=[_pinned_record()])
CLOUD_CTX = _ctx(eval_records=[_cloud_record()])
BOOK_CTX = _ctx(book=START_BOOK)
MIXED_CTX = _ctx(eval_records=[_pinned_record(), _cloud_record()])


def _sentences(result):
    return result["sentences"]


class SuperlativeCounterexampleTests(unittest.TestCase):
    def test_best_claim_hedged_when_near_alternative_exists(self):
        report = _report()
        result = guard.guard_explanation(
            report, "e4가 최선수입니다.", polywdl=PINNED_CTX)
        s = result["sentences"][0]
        self.assertEqual(s["verdict"], "OVERCLAIMED")
        self.assertEqual(s["action"], "hedge")
        self.assertEqual(s["output"], "e4가 유력한 후보입니다.")
        claim = next(c for c in s["claims"] if c["kind"] == "superlative_claim")
        self.assertEqual(claim["status"], "OVERCLAIMED")
        self.assertEqual(claim["reason"], "NEAR_ALTERNATIVE_EXISTS")
        self.assertEqual(claim["scope"], "best")
        self.assertEqual(claim["expected"]["near_alternatives"], 3)
        self.assertEqual(result["polywdl_context_sha256"], PINNED_CTX["context_sha256"])

    def test_perfect_move_overclaimed_and_hedged(self):
        result = guard.guard_explanation(_report(), "e4는 완벽한 수입니다.", polywdl=PINNED_CTX)
        s = result["sentences"][0]
        self.assertEqual(s["verdict"], "OVERCLAIMED")
        self.assertEqual(s["output"], "e4는 추천 후보입니다.")

    def test_unique_claim_refuted_when_near_alternative_exists(self):
        result = guard.guard_explanation(_report(), "e4는 유일한 수입니다.", polywdl=PINNED_CTX)
        s = result["sentences"][0]
        self.assertEqual(s["verdict"], "REFUTED")
        self.assertEqual(s["action"], "strip")
        claim = next(c for c in s["claims"] if c["kind"] == "superlative_claim")
        self.assertEqual(claim["scope"], "unique")
        self.assertEqual(claim["status"], "REFUTED")
        self.assertEqual(claim["reason"], "NEAR_ALTERNATIVE_EXISTS")
        self.assertEqual(claim["domain"], "general")
        self.assertEqual(s["checked_predicates"], [])

    def test_subject_not_top_candidate_refuted(self):
        result = guard.guard_explanation(_report(), "Nf3가 최선수입니다.", polywdl=PINNED_CTX)
        s = result["sentences"][0]
        self.assertEqual(s["verdict"], "REFUTED")
        reasons = {c["reason"] for c in s["claims"] if c["kind"] == "superlative_claim"}
        self.assertIn("NOT_TOP_CANDIDATE", reasons)

    def test_unique_without_full_legal_coverage_is_hedged(self):
        single = _pinned_record(multipv=1, pvs=[
            {"move": "e2e4", "cp": 19, "eval_wdl": [300, 500, 200]}])
        ctx = _ctx(eval_records=[single])
        result = guard.guard_explanation(_report(), "e4는 유일한 수입니다.", polywdl=ctx)
        s = result["sentences"][0]
        self.assertEqual(s["verdict"], "OVERCLAIMED")
        self.assertEqual(s["action"], "hedge")
        self.assertEqual(s["output"], "e4는 추천수입니다.")
        claim = next(c for c in s["claims"] if c["kind"] == "superlative_claim")
        self.assertEqual(claim["reason"], "UNIQUENESS_NOT_ESTABLISHED")

    def test_unique_supported_only_with_full_legal_coverage(self):
        legal = sorted(m.uci() for m in chess.Board(START_FEN).legal_moves)
        legal.remove("e2e4")
        pvs = [{"move": "e2e4", "cp": 300, "eval_wdl": [900, 100, 0]}]
        pvs += [{"move": mv, "cp": -200, "eval_wdl": [100, 800, 100]} for mv in legal]
        record = _pinned_record(multipv=len(pvs), pvs=pvs)
        ctx = _ctx(eval_records=[record])
        self.assertEqual(ctx["near_alternatives"], 1)
        self.assertTrue(ctx["eval"]["full_legal_coverage"])
        result = guard.guard_explanation(_report(), "e4는 유일한 수입니다.", polywdl=ctx)
        s = result["sentences"][0]
        self.assertEqual(s["verdict"], "SUPPORTED")
        self.assertEqual(s["action"], "keep")
        claim = next(c for c in s["claims"] if c["kind"] == "superlative_claim")
        self.assertEqual(claim["status"], "SUPPORTED")

    def test_high_entropy_blocks_unique_claim(self):
        ctx = copy.deepcopy(PINNED_CTX)
        ctx["near_alternatives"] = 1
        ctx["entropy_bits"] = 1.5
        result = guard.guard_explanation(_report(), "e4는 유일한 수입니다.", polywdl=ctx)
        claim = next(c for c in result["sentences"][0]["claims"]
                     if c["kind"] == "superlative_claim")
        self.assertEqual(claim["status"], "REFUTED")
        self.assertEqual(claim["reason"], "HIGH_ENTROPY_ALTERNATIVE")
        self.assertEqual(claim["expected"]["entropy_bits"], 1.5)


