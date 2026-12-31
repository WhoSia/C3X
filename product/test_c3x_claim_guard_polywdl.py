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


class TheoryAndDomainTests(unittest.TestCase):
    def test_theory_claim_supported_by_book(self):
        result = guard.guard_explanation(_report(), "Nf3는 이론상 정석입니다.", polywdl=BOOK_CTX)
        s = result["sentences"][0]
        self.assertEqual(s["verdict"], "SUPPORTED")
        claim = next(c for c in s["claims"] if c["kind"] == "superlative_claim")
        self.assertEqual(claim["scope"], "theory")
        self.assertEqual(claim["domain"], "opening_theory")
        self.assertEqual(claim["status"], "SUPPORTED")

    def test_theory_claim_move_not_in_book_refuted(self):
        result = guard.guard_explanation(_report(), "a3는 이론상 정석입니다.", polywdl=BOOK_CTX)
        s = result["sentences"][0]
        self.assertEqual(s["verdict"], "REFUTED")
        claim = next(c for c in s["claims"] if c["kind"] == "superlative_claim")
        self.assertEqual(claim["reason"], "MOVE_NOT_IN_BOOK")

    def test_theory_claim_out_of_book_refuted(self):
        report = _report(fen=AFTER_E4_FEN, best="e7e5", cp=22)
        ctx = bridge.build_context(AFTER_E4_FEN, book=START_BOOK)
        result = guard.guard_explanation(report, "e5는 이론상 정석입니다.", polywdl=ctx)
        s = result["sentences"][0]
        self.assertEqual(s["verdict"], "REFUTED")
        claim = next(c for c in s["claims"] if c["kind"] == "superlative_claim")
        self.assertEqual(claim["reason"], "OUT_OF_BOOK_THEORY")

    def test_theory_claim_without_book_is_labeled(self):
        result = guard.guard_explanation(_report(), "Nf3는 이론상 정석입니다.", polywdl=PINNED_CTX)
        s = result["sentences"][0]
        self.assertEqual(s["verdict"], "UNVERIFIABLE")
        self.assertEqual(s["action"], "keep_labeled")
        self.assertEqual(s["label"], "UNVERIFIABLE_CLAIM")
        claim = next(c for c in s["claims"] if c["kind"] == "superlative_claim")
        self.assertEqual(claim["reason"], "THEORY_CLAIM_WITHOUT_BOOK")

    def test_theory_claim_without_move_subject_is_labeled(self):
        result = guard.guard_explanation(_report(), "이론상 정석입니다.", polywdl=BOOK_CTX)
        claim = next(c for c in result["sentences"][0]["claims"]
                     if c["kind"] == "superlative_claim")
        self.assertEqual(claim["status"], "UNVERIFIABLE")
        self.assertEqual(claim["reason"], "NO_MOVE_SUBJECT")

    def test_book_weights_cannot_support_best_claim(self):
        result = guard.guard_explanation(_report(), "e4가 최선수입니다.", polywdl=BOOK_CTX)
        claim = next(c for c in result["sentences"][0]["claims"]
                     if c["kind"] == "superlative_claim")
        self.assertEqual(claim["status"], "UNVERIFIABLE")
        self.assertEqual(claim["reason"], "NO_ENGINE_EVAL_EVIDENCE")

    def test_commentary_domain_classification(self):
        self.assertEqual(guard._commentary_domain("이론상 정석입니다.", "theory"), "opening_theory")
        self.assertEqual(guard._commentary_domain("이 수는 포크를 만듭니다.", "unique"), "middlegame_tactic")
        self.assertEqual(guard._commentary_domain("기물 전개가 좋습니다.", "best"), "middlegame_strategy")
        self.assertEqual(guard._commentary_domain("e4가 최선입니다.", "best"), "general")
        result = guard.guard_explanation(_report(), "기물 전개가 좋아서 e4는 최선의 수입니다.",
                                         polywdl=PINNED_CTX)
        claim = next(c for c in result["sentences"][0]["claims"]
                     if c["kind"] == "superlative_claim")
        self.assertEqual(claim["domain"], "middlegame_strategy")

    def test_hedged_grammar_for_other_superlatives(self):
        for sentence, expected in (
            ("e4가 최고의 수입니다.", "e4가 유력한 후보입니다."),
            ("e4가 최선의 수입니다.", "e4가 유력한 후보입니다."),
        ):
            result = guard.guard_explanation(_report(), sentence, polywdl=PINNED_CTX)
            self.assertEqual(result["sentences"][0]["output"], expected)


class TrackConfusionTests(unittest.TestCase):
    def test_engine_backing_supported_only_on_pinned_sf(self):
        result = guard.guard_explanation(
            _report(), "엔진이 이 수를 지지합니다.", polywdl=PINNED_CTX)
        s = result["sentences"][0]
        self.assertEqual(s["verdict"], "SUPPORTED")
        claim = next(c for c in s["claims"] if c["kind"] == "engine_backing")
        self.assertEqual(claim["observed"]["source_track"], "pinned_sf")
        self.assertEqual(claim["observed"]["engine_name"], "Stockfish")
        self.assertEqual(claim["observed"]["depth"], 22)

    def test_engine_backing_refuted_on_cloud_track(self):
        result = guard.guard_explanation(
            _report(), "엔진이 이 수를 지지합니다.", polywdl=CLOUD_CTX)
        s = result["sentences"][0]
        self.assertEqual(s["verdict"], "REFUTED")
        self.assertEqual(s["action"], "strip")
        claim = next(c for c in s["claims"] if c["kind"] == "engine_backing")
        self.assertEqual(claim["reason"], "TRACK_CONFUSION")
        self.assertEqual(claim["observed"]["source_track"], "lichess_cloud")

    def test_engine_backing_refuted_on_book_frequency_track(self):
        result = guard.guard_explanation(
            _report(), "엔진이 이 수를 지지합니다.", polywdl=BOOK_CTX)
        s = result["sentences"][0]
        self.assertEqual(s["verdict"], "REFUTED")
        claim = next(c for c in s["claims"] if c["kind"] == "engine_backing")
        self.assertEqual(claim["reason"], "TRACK_CONFUSION")
        self.assertEqual(claim["observed"]["source_track"], "master_frequency")

    def test_engine_backing_english_phrase_caught(self):
        result = guard.guard_explanation(
            _report(), "The engine supports this move.", polywdl=CLOUD_CTX)
        self.assertEqual(result["sentences"][0]["verdict"], "REFUTED")
        claim = next(c for c in result["sentences"][0]["claims"]
                     if c["kind"] == "engine_backing")
        self.assertEqual(claim["reason"], "TRACK_CONFUSION")

    def test_mixed_source_records_block_claims(self):
        self.assertEqual(MIXED_CTX["evidence_status"], "rejected")
        r1 = guard.guard_explanation(
            _report(), "엔진이 이 수를 지지합니다.", polywdl=MIXED_CTX)
        s1 = r1["sentences"][0]
        self.assertEqual(s1["verdict"], "REFUTED")
        claim = next(c for c in s1["claims"] if c["kind"] == "engine_backing")
        self.assertEqual(claim["reason"], "REJECTED_POLYWDL_EVIDENCE")
        r2 = guard.guard_explanation(_report(), "e4가 최선수입니다.", polywdl=MIXED_CTX)
        s2 = r2["sentences"][0]
        self.assertEqual(s2["verdict"], "REFUTED")
        claim2 = next(c for c in s2["claims"] if c["kind"] == "superlative_claim")
        self.assertEqual(claim2["reason"], "REJECTED_POLYWDL_EVIDENCE")


class EndToEndAndCompatibilityTests(unittest.TestCase):
    def test_mixed_sentence_document_with_book_and_eval_context(self):
        ctx = _ctx(book=START_BOOK, eval_records=[_pinned_record()])
        text = "Nf3는 이론상 정석입니다. e4는 유일한 수입니다. 엔진이 이 수를 지지합니다."
        result = guard.guard_explanation(_report(), text, polywdl=ctx)
        s = _sentences(result)
        self.assertEqual([x["verdict"] for x in s], ["SUPPORTED", "REFUTED", "SUPPORTED"])
        self.assertEqual(result["guarded_text"],
                         "Nf3는 이론상 정석입니다.\n엔진이 이 수를 지지합니다.")
        self.assertEqual(result["counts"], {"total": 3, "kept": 2, "stripped": 1,
                                            "hedged": 0, "labeled": 0})

    def test_book_only_document_mixes_supported_and_track_confusion(self):
        text = "Nf3는 이론상 정석입니다. 엔진이 이 수를 지지합니다."
        result = guard.guard_explanation(_report(), text, polywdl=BOOK_CTX)
        s = _sentences(result)
        self.assertEqual([x["verdict"] for x in s], ["SUPPORTED", "REFUTED"])
        self.assertEqual(result["guarded_text"], "Nf3는 이론상 정석입니다.")
        self.assertEqual(result["counts"], {"total": 2, "kept": 1, "stripped": 1,
                                            "hedged": 0, "labeled": 0})

    def test_book_and_eval_context_keeps_engine_track(self):
        ctx = _ctx(book=START_BOOK, eval_records=[_pinned_record()])
        self.assertEqual(ctx["primary_track"], "pinned_sf")
        result = guard.guard_explanation(
            _report(), "엔진이 이 수를 지지합니다. e4가 최선수입니다.", polywdl=ctx)
        s = _sentences(result)
        self.assertEqual(s[0]["verdict"], "SUPPORTED")
        self.assertEqual(s[1]["verdict"], "OVERCLAIMED")
        self.assertEqual(s[1]["output"], "e4가 유력한 후보입니다.")

    def test_without_polywdl_legacy_behaviour_is_unchanged(self):
        result = guard.guard_explanation(_report(), "e4가 최고의 수입니다.")
        s = result["sentences"][0]
        self.assertEqual(s["verdict"], "SUPPORTED")
        self.assertEqual(s["action"], "keep")
        self.assertFalse(any(c["kind"] in ("superlative_claim", "engine_backing")
                             for c in s["claims"]))
        self.assertNotIn("polywdl_context_sha256", result)

    def test_cloud_eval_still_checks_counterexamples(self):
        # lichess_cloud has u/cp evidence, so near-alternative checks still work.
        result = guard.guard_explanation(_report(), "e4는 유일한 수입니다.", polywdl=CLOUD_CTX)
        claim = next(c for c in result["sentences"][0]["claims"]
                     if c["kind"] == "superlative_claim")
        self.assertEqual(claim["status"], "REFUTED")
        self.assertEqual(claim["reason"], "NEAR_ALTERNATIVE_EXISTS")
        self.assertEqual(claim["expected"]["source_track"], "lichess_cloud")

    def test_deterministic_and_inputs_not_mutated(self):
        report = _report()
        ctx = copy.deepcopy(PINNED_CTX)
        text = "e4가 최선수입니다. 엔진이 이 수를 지지합니다."
        before_report = json.dumps(report, sort_keys=True, ensure_ascii=False)
        before_ctx = json.dumps(ctx, sort_keys=True, ensure_ascii=False)
        r1 = guard.guard_explanation(report, text, polywdl=ctx)
        r2 = guard.guard_explanation(report, text, polywdl=ctx)
        self.assertEqual(json.dumps(r1, sort_keys=True, ensure_ascii=False),
                         json.dumps(r2, sort_keys=True, ensure_ascii=False))
        self.assertEqual(json.dumps(report, sort_keys=True, ensure_ascii=False), before_report)
        self.assertEqual(json.dumps(ctx, sort_keys=True, ensure_ascii=False), before_ctx)
        self.assertEqual(r1["polywdl_context_sha256"], PINNED_CTX["context_sha256"])

    def test_claims_keep_checked_predicates_scope(self):
        result = guard.guard_explanation(_report(), "엔진이 이 수를 지지합니다.", polywdl=PINNED_CTX)
        s = result["sentences"][0]
        self.assertEqual(len(s["checked_predicates"]), 1)
        self.assertEqual(s["checked_predicates"][0]["kind"], "engine_backing")
        self.assertEqual(s["checked_predicates"][0]["status"], "SUPPORTED")

    def test_invalid_polywdl_object_is_fail_closed(self):
        result = guard.guard_explanation(_report(), "e4가 최선수입니다.", polywdl={"bad": 1})
        s = result["sentences"][0]
        # move_quality (report best) is SUPPORTED, the unjudgeable superlative
        # claim is UNVERIFIABLE -> the sentence is kept with a label.
        self.assertEqual(s["verdict"], "UNVERIFIABLE")
        self.assertEqual(s["action"], "keep_labeled")
        claim = next(c for c in s["claims"] if c["kind"] == "superlative_claim")
        self.assertEqual(claim["reason"], "NO_POLYWDL_CONTEXT")


if __name__ == "__main__":
    unittest.main()
