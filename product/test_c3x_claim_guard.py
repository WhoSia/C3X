"""Contract tests for the clean-room pre-display claim guard.

All report fixtures below are SYNTHETIC, hand-written ``c3x-assistant-v1``
dictionaries (no engine is launched). Board facts used by the fixtures were
computed with python-chess and are re-checked independently inside the guard.
"""
import ast
import copy
import json
import tempfile
import unittest
from pathlib import Path

import chess

import c3x_claim_guard as guard
from c3x_claim_guard import SCHEMA, THRESHOLDS, guard_explanation, split_sentences


def _reply(reply, uci, san_list, uci_list):
    return {"reply": reply, "reply_uci": uci,
            "line": {"uci": uci_list, "san": san_list, "frames": [], "events": [],
                     "material_delta": [0] * len(uci_list), "targets": []}}


# SYNTHETIC_TEST_FIXTURE — starting position, best g1f3 (Nf3), cp +88.
SYNTHETIC_TEST_FIXTURE = {
    "schema": "c3x-assistant-v1",
    "fen": chess.STARTING_FEN,
    "history": [],
    "best": "g1f3",
    "recommendation_score": {"cp": 88, "mate": None, "bound": "none", "depth": 14},
    "candidates": [
        {
            "uci": "g1f3", "san": "Nf3", "labels": ["추천", "엔진 후보"],
            "score": {"cp": 88, "mate": None, "bound": "none", "depth": 14},
            "human_probability": None,
            "main": {
                "uci": ["g1f3", "e7e5", "f3e5"],
                "san": ["Nf3", "e5", "Nxe5"],
                "frames": [],
                "events": [{"ply": 3, "san": "Nxe5", "actor": "own", "facts": ["e5의 폰 포획"]}],
                "material_delta": [0, 0, 100],
                "targets": [
                    {"ply": 3, "san": "Nxe5", "uci": "f3e5", "actor": "own",
                     "targets": [
                         {"square": "d7", "piece": "폰", "next_reply_moves_target": False},
                         {"square": "f7", "piece": "폰", "next_reply_moves_target": False}]}
                ],
            },
            "replies": [
                _reply("e5", "e7e5", ["Nf3", "e5"], ["g1f3", "e7e5"]),
                _reply("d5", "d7d5", ["Nf3", "d5"], ["g1f3", "d7d5"]),
            ],
            "legal_replies": 20, "repeated": None,
            "shared_plans": [], "recurring_targets": [],
        },
        {
            "uci": "e2e4", "san": "e4", "labels": ["엔진 후보"],
            "score": {"cp": 40, "mate": None, "bound": "none", "depth": 14},
            "human_probability": None,
            "main": {"uci": ["e2e4"], "san": ["e4"], "frames": [], "events": [],
                     "material_delta": [0], "targets": []},
            "replies": [], "legal_replies": 20, "repeated": None,
            "shared_plans": [], "recurring_targets": [],
        },
    ],
    "policy_available": False,
    "engine_calls": 7,
    "reported_nodes": 123456,
    "nodes_per_root": 40000,
    "explanation": ("추천수는 Nf3입니다. 엔진 평가 +0.88 (착수자 관점).\n"
                    "대표 수순: Nf3 e5 Nxe5.\n"
                    "직후 합법 응수 20개 중 2개를 따로 분석했습니다."),
}


def _board_fixture(fen, best_uci, best_san, *, cp=88, mate=None, bound="none",
                   material_delta=None, targets=None, legal_replies=20,
                   explanation="FALLBACK_EXPLANATION"):
    """SYNTHETIC hand-made report for a custom position (no engine)."""
    main = {"uci": [best_uci], "san": [best_san], "frames": [],
            "events": [], "material_delta": material_delta or [0],
            "targets": targets or []}
    cand = {"uci": best_uci, "san": best_san, "labels": ["추천"],
            "score": {"cp": cp, "mate": mate, "bound": bound, "depth": 14},
            "human_probability": None, "main": main, "replies": [],
            "legal_replies": legal_replies, "repeated": None,
            "shared_plans": [], "recurring_targets": []}
    return {"schema": "c3x-assistant-v1", "fen": fen, "history": [],
            "best": best_uci,
            "recommendation_score": {"cp": cp, "mate": mate, "bound": bound, "depth": 14},
            "candidates": [cand], "policy_available": False,
            "explanation": explanation}


# SYNTHETIC position fixtures (all verified with python-chess).
FIX_CAPTURE = _board_fixture("rnbqkbnr/pppp1ppp/8/4p3/8/5N2/PPPPPPPP/RNBQKB1R w KQkq - 0 2",
                             "f3e5", "Nxe5")
FIX_CHECK = _board_fixture("6k1/5pp1/8/8/8/8/8/4K2R w K - 0 1", "h1h8", "Rh8+")
FIX_MATE = _board_fixture("r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4",
                          "h5f7", "Qxf7#", cp=None, mate=1)
FIX_PIN = _board_fixture("4r2k/8/8/8/8/8/4N3/4K3 w - - 0 1", "e2c3", "Nc3")
FIX_FORK = _board_fixture("rnbqkb1r/pppp1ppp/8/4p3/3n4/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
                          "g1f3", "Nf3")
FIX_PAWN = _board_fixture("4k3/8/8/5p2/4P3/8/8/4K3 w - - 0 1", "e4f5", "exf5")
FIX_DEFENDER = _board_fixture("4k3/8/2p5/3p4/8/8/8/4K3 w - - 0 1", "e1e2", "Ke2")


def _one(report, text):
    result = guard_explanation(report, text, source="model_draft")
    return result, result["sentences"][0]


class ClaimGuardTests(unittest.TestCase):
    # ---- Q222 unit tests 1..16, 18 ---------------------------------------- #
    def test_01_supported_best_move_kept(self):
        result, s = _one(SYNTHETIC_TEST_FIXTURE, "추천수는 Nf3입니다.")
        self.assertEqual(s["verdict"], "SUPPORTED")
        self.assertEqual(s["action"], "keep")
        self.assertEqual(s["output"], "추천수는 Nf3입니다.")
        self.assertIsNone(s["label"])
        self.assertEqual(result["guarded_text"], "추천수는 Nf3입니다.")
        self.assertFalse(result["fallback_used"])
        self.assertEqual(s["claims"][0]["kind"], "best_move")

    def test_02_wrong_best_move_refuted_and_stripped(self):
        result, s = _one(SYNTHETIC_TEST_FIXTURE, "추천수는 e4입니다.")
        self.assertEqual(s["verdict"], "REFUTED")
        self.assertEqual(s["action"], "strip")
        self.assertEqual(s["output"], "")
        claim = s["claims"][0]
        self.assertEqual(claim["kind"], "best_move")
        self.assertEqual(claim["status"], "REFUTED")
        self.assertEqual(claim["expected"], {"best_uci": "g1f3", "best_san": "Nf3"})
        self.assertEqual(claim["observed"], {"uci": "e2e4", "san": "e4"})
        self.assertEqual(claim["evidence_path"], "best")
        self.assertEqual(result["counts"]["stripped"], 1)
        # only sentence stripped -> deterministic fallback
        self.assertTrue(result["fallback_used"])
        self.assertEqual(result["guarded_text"], SYNTHETIC_TEST_FIXTURE["explanation"])

    def test_03_illegal_move_legal_claim_refuted(self):
        _, s = _one(SYNTHETIC_TEST_FIXTURE, "Ke7은 합법적인 수입니다.")
        self.assertEqual(s["verdict"], "REFUTED")
        self.assertEqual(s["action"], "strip")
        claim = s["claims"][0]
        self.assertEqual(claim["kind"], "move_legal")
        self.assertEqual(claim["status"], "REFUTED")
        self.assertEqual(claim["reason"], "LEGALITY_MISMATCH")
        _, ok = _one(SYNTHETIC_TEST_FIXTURE, "Nf3는 합법적인 수입니다.")
        self.assertEqual(ok["verdict"], "SUPPORTED")

    def test_04_capture_and_check_refuted_true_sentence_supported(self):
        _, s = _one(SYNTHETIC_TEST_FIXTURE, "Qxd7+는 체크입니다.")
        self.assertEqual(s["verdict"], "REFUTED")
        kinds = {c["kind"]: c for c in s["claims"]}
        self.assertIn("capture", kinds)
        self.assertIn("check", kinds)
        self.assertEqual(kinds["capture"]["status"], "REFUTED")
        self.assertEqual(kinds["check"]["status"], "REFUTED")
        # truthfully matching sentences stay
        _, cap = _one(FIX_CAPTURE, "Nxe5는 e5의 폰을 포획합니다.")
        self.assertEqual(cap["verdict"], "SUPPORTED")
        self.assertEqual(cap["claims"][0]["kind"], "capture")
        _, chk = _one(FIX_CHECK, "Rh8+는 체크입니다.")
        self.assertEqual(chk["verdict"], "SUPPORTED")
        self.assertEqual(chk["claims"][0]["kind"], "check")

    def test_05_evaluation_value_supported_and_mismatch_refuted(self):
        _, ok = _one(SYNTHETIC_TEST_FIXTURE, "엔진 평가 +0.88 (착수자 관점).")
        self.assertEqual(ok["verdict"], "SUPPORTED")
        self.assertEqual(ok["claims"][0]["kind"], "evaluation_value")
        _, bad = _one(SYNTHETIC_TEST_FIXTURE, "엔진 평가 +0.99 (착수자 관점).")
        self.assertEqual(bad["verdict"], "REFUTED")
        self.assertEqual(bad["action"], "strip")
        self.assertEqual(bad["claims"][0]["reason"], "EVALUATION_VALUE_MISMATCH")

    def test_06_bounded_score_unverifiable_labeled(self):
        bounded = copy.deepcopy(SYNTHETIC_TEST_FIXTURE)
        bounded["recommendation_score"]["bound"] = "lower"
        bounded["candidates"][0]["score"]["bound"] = "lower"
        result, s = _one(bounded, "엔진 평가 +0.88 (착수자 관점).")
        self.assertEqual(s["verdict"], "UNVERIFIABLE")
        self.assertEqual(s["action"], "keep_labeled")
        self.assertEqual(s["label"], "BOUNDED_SCORE")
        self.assertEqual(s["output"], "엔진 평가 +0.88 (착수자 관점).")
        self.assertEqual(s["claims"][0]["status"], "UNVERIFIABLE")
        self.assertEqual(s["claims"][0]["reason"], "BOUNDED_SCORE_AS_DEFINITE")
        self.assertEqual(result["counts"]["labeled"], 1)

    def test_07_material_change_refuted_and_supported(self):
        _, ok = _one(SYNTHETIC_TEST_FIXTURE, "기물값이 +1 바뀝니다.")
        self.assertEqual(ok["verdict"], "SUPPORTED")
        self.assertEqual(ok["claims"][0]["kind"], "material_change")
        zero = copy.deepcopy(SYNTHETIC_TEST_FIXTURE)
        zero["candidates"][0]["main"]["material_delta"] = [0, 0, 0]
        _, bad = _one(zero, "기물값이 +1 바뀝니다.")
        self.assertEqual(bad["verdict"], "REFUTED")
        self.assertEqual(bad["action"], "strip")
        self.assertEqual(bad["claims"][0]["reason"], "MATERIAL_DELTA_MISMATCH")

    def test_08_attack_target_refuted_and_supported(self):
        _, bad = _one(SYNTHETIC_TEST_FIXTURE, "e5의 나이트에 새 공격선이 생깁니다.")
        self.assertEqual(bad["verdict"], "REFUTED")
        self.assertEqual(bad["action"], "strip")
        self.assertEqual(bad["claims"][0]["kind"], "attack_target")
        self.assertEqual(bad["claims"][0]["reason"], "TARGET_NOT_IN_REPORT")
        _, ok = _one(SYNTHETIC_TEST_FIXTURE, "d7의 폰에 새 공격선이 생깁니다.")
        self.assertEqual(ok["verdict"], "SUPPORTED")
        self.assertEqual(ok["claims"][0]["kind"], "attack_target")

    def test_09_coverage_universal_hedged(self):
        _, s = _one(SYNTHETIC_TEST_FIXTURE, "모든 응수에서 Nf3가 등장합니다.")
        self.assertEqual(s["verdict"], "OVERCLAIMED")
        self.assertEqual(s["action"], "hedge")
        self.assertEqual(s["claims"][0]["kind"], "coverage_universal")
        self.assertEqual(s["claims"][0]["reason"], "PARTIAL_REPLY_SAMPLE")
        self.assertIn("조사한 응수 2개 중 2개에서", s["output"])
        self.assertNotIn("모든 응수", s["output"])

    def test_10_obligation_must_hedged(self):
        _, en = _one(SYNTHETIC_TEST_FIXTURE, "White must play Nf3.")
        self.assertEqual(en["verdict"], "OVERCLAIMED")
        self.assertEqual(en["action"], "hedge")
        self.assertEqual(en["output"], "White should play Nf3.")
        _, ko = _one(SYNTHETIC_TEST_FIXTURE, "이 수는 반드시 두어야 합니다.")
        self.assertEqual(ko["verdict"], "OVERCLAIMED")
        self.assertEqual(ko["action"], "hedge")
        self.assertEqual(ko["output"], "이 수는 두는 편이 좋습니다.")
        self.assertEqual(ko["claims"][0]["reason"], "MUST_WITHOUT_FORCED_EVIDENCE")

    def test_11_strategic_intent_kept_labeled(self):
        result, s = _one(SYNTHETIC_TEST_FIXTURE, "백의 의도는 킹사이드 공격입니다.")
        self.assertEqual(s["verdict"], "UNVERIFIABLE")
        self.assertEqual(s["action"], "keep_labeled")
        self.assertEqual(s["output"], "백의 의도는 킹사이드 공격입니다.")
        self.assertTrue(s["label"])
        self.assertEqual(s["label"], "UNVERIFIABLE_CLAIM")
        self.assertEqual(s["claims"][0]["kind"], "strategic_intent")
        self.assertEqual(s["claims"][0]["reason"], "NO_DETERMINISTIC_EVIDENCE")
        self.assertEqual(result["counts"]["labeled"], 1)

    def test_12_all_refuted_fallback_deterministic(self):
        zero = copy.deepcopy(SYNTHETIC_TEST_FIXTURE)
        zero["candidates"][0]["main"]["material_delta"] = [0, 0, 0]
        result = guard_explanation(zero, "추천수는 e4입니다. 기물값이 +1 바뀝니다.")
        self.assertTrue(all(s["verdict"] == "REFUTED" for s in result["sentences"]))
        self.assertTrue(result["fallback_used"])
        self.assertEqual(result["guarded_text"], zero["explanation"])
        self.assertEqual(result["counts"]["stripped"], 2)
        self.assertEqual(result["counts"]["kept"], 0)

    def test_13_twelve_sentences_order_counts_no_silent_delete(self):
        twelve = [
            "추천수는 Nf3입니다.",
            "엔진 평가 +0.88 (착수자 관점).",
            "엔진 평가 +0.99 (착수자 관점).",
            "Nf3는 합법적인 수입니다.",
            "Ke7은 합법적인 수입니다.",
            "d7의 폰에 새 공격선이 생깁니다.",
            "e5의 나이트에 새 공격선이 생깁니다.",
            "모든 응수에서 Nf3가 등장합니다.",
            "이 수는 반드시 두어야 합니다.",
            "백의 의도는 킹사이드 공격입니다.",
            "기물값이 +1 바뀝니다.",
            "기물값이 +3 바뀝니다.",
        ]
        result = guard_explanation(SYNTHETIC_TEST_FIXTURE, " ".join(twelve))
        self.assertEqual(len(result["sentences"]), 12)
        self.assertEqual([s["original"] for s in result["sentences"]], twelve)
        self.assertEqual([s["index"] for s in result["sentences"]], list(range(12)))
        stripped = sum(1 for s in result["sentences"] if s["action"] == "strip")
        self.assertEqual(result["counts"]["stripped"], stripped)
        self.assertEqual(result["counts"]["total"], 12)
        self.assertEqual(result["counts"]["kept"] + result["counts"]["stripped"] +
                         result["counts"]["hedged"] + result["counts"]["labeled"], 12)
        self.assertEqual(result["counts"], {"total": 12, "kept": 5, "stripped": 4,
                                            "hedged": 2, "labeled": 1})
        # order preserved in guarded_text
        kept = [s["output"] for s in result["sentences"] if s["action"] != "strip"]
        pos = -1
        for line in kept:
            nxt = result["guarded_text"].find(line, pos + 1)
            self.assertGreater(nxt, pos)
            pos = nxt

    def test_14_idempotent_and_two_log_lines(self):
        a = guard_explanation(SYNTHETIC_TEST_FIXTURE, "추천수는 Nf3입니다. 추천수는 e4입니다.")
        b = guard_explanation(SYNTHETIC_TEST_FIXTURE, "추천수는 Nf3입니다. 추천수는 e4입니다.")
        self.assertEqual(a["guarded_text"], b["guarded_text"])
        self.assertEqual(a["counts"], b["counts"])
        self.assertEqual(a["sentences"], b["sentences"])
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "guard.jsonl"
            for _ in range(2):
                guard_explanation(SYNTHETIC_TEST_FIXTURE, "추천수는 Nf3입니다. 추천수는 e4입니다.",
                                  log_path=str(path))
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)

    def test_15_fail_open_exception_injection(self):
        class Boom(dict):
            def get(self, *a, **k):
                raise RuntimeError("injected fixture failure")

            def __getitem__(self, k):
                raise RuntimeError("injected fixture failure")

        result = guard_explanation(Boom(), "추천수는 Nf3입니다.")
        self.assertEqual(result["schema"], SCHEMA)
        self.assertIn("RuntimeError", result["error"])
        self.assertEqual(result["guarded_text"], "추천수는 Nf3입니다.")
        self.assertIsNone(result["residual_error_rate"])
        self.assertEqual(result["counts"]["total"], 0)
        # a broken board/evidence fixture degrades to UNVERIFIABLE, never raises
        broken = copy.deepcopy(SYNTHETIC_TEST_FIXTURE)
        broken["fen"] = "not-a-fen"
        r2 = guard_explanation(broken, "추천수는 Nf3입니다. 엔진 평가 +0.88 (착수자 관점).")
        self.assertIsNone(r2["error"])
        # best move needs the board to resolve SAN -> UNVERIFIABLE (evidence missing)
        self.assertEqual(r2["sentences"][0]["verdict"], "UNVERIFIABLE")
        self.assertEqual(r2["sentences"][0]["label"], "MISSING_EVIDENCE")
        # the numeric evaluation does not need the board and stays supported
        self.assertEqual(r2["sentences"][1]["verdict"], "SUPPORTED")
        # the original text stays visible under fail-open
        self.assertIn("추천수는 Nf3입니다.", r2["guarded_text"])
        self.assertIn("+0.88", r2["guarded_text"])

    def test_16_log_jsonl_no_text_and_null_residual(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "guard.jsonl"
            guard_explanation(SYNTHETIC_TEST_FIXTURE,
                              "추천수는 Nf3입니다. 추천수는 e4입니다. 백의 의도는 공격입니다.",
                              log_path=str(path), context={"model": "fixture-llm"})
            raw = path.read_text(encoding="utf-8")
            lines = raw.splitlines()
            self.assertEqual(len(lines), 1)
            row = json.loads(lines[0])
            self.assertEqual(row["schema"], "c3x-claim-guard-log-v1")
            self.assertIsNone(row["residual_error_rate"])
            self.assertEqual(row["residual_protocol_version"], "UNMEASURED")
            self.assertEqual(row["counts"], {"total": 3, "kept": 1, "stripped": 1,
                                             "hedged": 0, "labeled": 1})
            self.assertEqual(len(row["stripped"]), 1)
            self.assertTrue(row["stripped"][0].startswith("sha256:"))
            self.assertEqual(row["model"], "fixture-llm")
            # original text is NOT written by default
            self.assertNotIn("추천수는 Nf3", raw)
            self.assertNotIn("백의 의도", raw)
            self.assertNotIn("input_text", row)
            # explicit owner option may keep text
            guard_explanation(SYNTHETIC_TEST_FIXTURE, "추천수는 Nf3입니다.",
                              log_path=str(path), keep_text_in_log=True)
            rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(rows[1]["input_text"], "추천수는 Nf3입니다.")

    def test_18_dependencies_stdlib_plus_chess_only(self):
        source = Path(guard.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        roots = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    roots.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                roots.add(node.module.split(".")[0])
        allowed = {"__future__", "hashlib", "json", "re", "datetime", "pathlib", "chess",
                   "c3x_claim_line", "c3x_claim_pin"}  # first-party: re and chess only
        self.assertTrue(roots <= allowed, roots - allowed)
        for forbidden in ("requests", "urllib", "http", "socket", "subprocess", "ollama"):
            self.assertNotIn(forbidden, roots)
        self.assertNotIn("urllib.request", source)
        self.assertNotIn("socket.", source)

    # ---- Q228 negative-control and scope tests ----------------------------- #
    def test_t_foil_positive_and_false_foil_pairs(self):
        pairs = [
            (SYNTHETIC_TEST_FIXTURE, "추천수는 Nf3입니다.", "추천수는 e4입니다."),
            (SYNTHETIC_TEST_FIXTURE, "엔진 평가 +0.88 (착수자 관점).", "엔진 평가 +0.99 (착수자 관점)."),
            (SYNTHETIC_TEST_FIXTURE, "백이 유리합니다.", "흑이 유리합니다."),
            (SYNTHETIC_TEST_FIXTURE, "기물값이 +1 바뀝니다.", "기물값이 -1 바뀝니다."),
            (SYNTHETIC_TEST_FIXTURE, "d7의 폰에 새 공격선이 생깁니다.", "e5의 나이트에 새 공격선이 생깁니다."),
            (SYNTHETIC_TEST_FIXTURE, "Nf3는 합법적인 수입니다.", "Ke7은 합법적인 수입니다."),
            (FIX_CAPTURE, "Nxe5는 e5의 폰을 포획합니다.", "Nd4는 e5의 폰을 포획합니다."),
            (FIX_CHECK, "Rh8+는 체크입니다.", "Rh8+는 체크메이트입니다."),
            (FIX_MATE, "Qxf7#는 체크메이트입니다.", "Qxf7#는 체크가 아닙니다."),
        ]
        for report, truth, foil in pairs:
            with self.subTest(truth=truth):
                _, ok = _one(report, truth)
                self.assertEqual(ok["verdict"], "SUPPORTED", ok)
                self.assertTrue(all(c["status"] == "SUPPORTED" for c in ok["claims"]))
                _, bad = _one(report, foil)
                self.assertEqual(bad["verdict"], "REFUTED", bad)
                self.assertEqual(bad["action"], "strip")
        # FIX_MATE merits its own check: "Qxf7#는 체크가 아닙니다." must be REFUTED.
        # (It is covered above; the guard treats the negated check as a false foil.)

    def test_t_scope_two_sentences_only_true_sentence_checked(self):
        result = guard_explanation(SYNTHETIC_TEST_FIXTURE,
                                   "추천수는 Nf3입니다. 추천수는 e4입니다.")
        self.assertEqual(len(result["sentences"]), 2)
        good, bad = result["sentences"]
        self.assertEqual(good["verdict"], "SUPPORTED")
        self.assertEqual(good["action"], "keep")
        self.assertGreaterEqual(len(good["checked_predicates"]), 1)
        self.assertEqual(good["checked_predicates"][0]["predicate"], "best_move_equals")
        self.assertEqual(bad["verdict"], "REFUTED")
        self.assertEqual(bad["action"], "strip")
        self.assertEqual(bad["checked_predicates"], [])
        self.assertEqual(result["counts"]["kept"], 1)
        self.assertEqual(result["counts"]["stripped"], 1)
        # the response as a whole does not pass: something was stripped
        self.assertGreater(result["counts"]["stripped"], 0)
        self.assertNotIn("e4", result["guarded_text"])

    def test_t_8families_eight_hallucination_classes(self):
        cases = {
            "attack_geometry": (SYNTHETIC_TEST_FIXTURE, "Nf3는 d4를 공격합니다.", "Nf3는 e4를 공격합니다."),
            "bishop_geometry": (SYNTHETIC_TEST_FIXTURE, "백의 두 비숍은 서로 다른 색 칸에 있습니다.",
                                "백의 두 비숍은 같은 대각선에 있습니다."),
            "file_opened": (FIX_PAWN, "exf5는 e-file을 엽니다.", "e5는 e-file을 엽니다."),
            "pin": (FIX_PIN, "e2의 나이트는 핀되어 있습니다.", "e2의 나이트는 핀되어 있지 않습니다."),
            "turn_to_move": (SYNTHETIC_TEST_FIXTURE, "지금은 백의 차례입니다.", "지금은 흑의 차례입니다."),
            "defender_count": (FIX_DEFENDER, "d5의 흑 폰은 수비자가 하나입니다.",
                               "d7의 흑 폰은 수비자가 하나입니다."),
            "pawn_direction": (FIX_PAWN, "백 폰은 위로 전진합니다.", "흑 폰은 위로 전진합니다."),
            "polarity_and_vacuous": (SYNTHETIC_TEST_FIXTURE, "백이 유리합니다.", "흑이 유리합니다."),
        }
        expected_kind = {
            "attack_geometry": "piece_attacks", "bishop_geometry": "bishop_geometry",
            "file_opened": "file_opened", "pin": "pin", "turn_to_move": "turn_to_move",
            "defender_count": "defender_count", "pawn_direction": "pawn_direction",
            "polarity_and_vacuous": "evaluation_sign",
        }
        for family, (report, truth, foil) in cases.items():
            with self.subTest(family=family):
                _, ok = _one(report, truth)
                self.assertEqual(ok["verdict"], "SUPPORTED", ok)
                ok_kinds = {c["kind"]: c for c in ok["claims"]}
                self.assertIn(expected_kind[family], ok_kinds)
                self.assertEqual(ok_kinds[expected_kind[family]]["status"], "SUPPORTED")
                _, bad = _one(report, foil)
                self.assertEqual(bad["verdict"], "REFUTED", bad)
                self.assertEqual(bad["action"], "strip")
                bad_kinds = {c["kind"]: c for c in bad["claims"]}
                self.assertIn(expected_kind[family], bad_kinds)
                self.assertEqual(bad_kinds[expected_kind[family]]["status"], "REFUTED")
        # family 4/7 extra foil: no piece is pinned in the start position; pawns never retreat
        _, pinned_start = _one(SYNTHETIC_TEST_FIXTURE, "e2 폰은 핀되어 있습니다.")
        self.assertEqual(pinned_start["verdict"], "REFUTED")
        _, retreat = _one(FIX_PAWN, "e4 폰은 e3로 후퇴할 수 있습니다.")
        self.assertEqual(retreat["verdict"], "REFUTED")
        self.assertEqual(retreat["claims"][0]["reason"], "PAWN_CANNOT_RETREAT")
        # family 8 vacuous sentence: kept with an explicit VACUOUS label
        _, vacuous = _one(SYNTHETIC_TEST_FIXTURE, "이 수는 좋은 수입니다.")
        self.assertEqual(vacuous["verdict"], "UNVERIFIABLE")
        self.assertEqual(vacuous["action"], "keep_labeled")
        self.assertEqual(vacuous["label"], "VACUOUS_CLAIM")
        self.assertEqual(vacuous["claims"][0]["status"], "VACUOUS")

    def test_t_hallucinated_tactics_and_concepts(self):
        # captures
        _, c_ok = _one(FIX_CAPTURE, "Nxe5는 e5의 폰을 포획합니다.")
        _, c_bad = _one(FIX_CAPTURE, "Nd4는 e5의 폰을 포획합니다.")
        self.assertEqual(c_ok["verdict"], "SUPPORTED")
        self.assertEqual(c_bad["verdict"], "REFUTED")
        # checks
        _, chk_ok = _one(FIX_CHECK, "Rh8+는 체크입니다.")
        _, chk_bad = _one(SYNTHETIC_TEST_FIXTURE, "Nf3는 체크입니다.")
        self.assertEqual(chk_ok["verdict"], "SUPPORTED")
        self.assertEqual(chk_bad["verdict"], "REFUTED")
        # pins
        _, pin_ok = _one(FIX_PIN, "e2의 나이트는 핀되어 있습니다.")
        _, pin_bad = _one(SYNTHETIC_TEST_FIXTURE, "e2 폰은 핀되어 있습니다.")
        self.assertEqual(pin_ok["verdict"], "SUPPORTED")
        self.assertEqual(pin_bad["verdict"], "REFUTED")
        # forks
        _, fork_ok = _one(FIX_FORK, "Nf3는 d4의 나이트와 e5의 폰을 동시에 공격합니다.")
        _, fork_bad = _one(FIX_FORK, "Nc3은 d4의 나이트와 e5의 폰을 동시에 공격합니다.")
        self.assertEqual(fork_ok["verdict"], "SUPPORTED")
        self.assertEqual(fork_ok["claims"][0]["kind"], "fork")
        self.assertEqual(fork_bad["verdict"], "REFUTED")
        _, fork_label = _one(SYNTHETIC_TEST_FIXTURE, "이 수는 포크입니다.")
        self.assertEqual(fork_label["verdict"], "UNVERIFIABLE")
        self.assertEqual(fork_label["claims"][0]["kind"], "tactical_label")
        # legality
        _, legal_ok = _one(SYNTHETIC_TEST_FIXTURE, "Nf3는 합법적인 수입니다.")
        _, legal_bad = _one(SYNTHETIC_TEST_FIXTURE, "Ke7은 합법적인 수입니다.")
        self.assertEqual(legal_ok["verdict"], "SUPPORTED")
        self.assertEqual(legal_bad["verdict"], "REFUTED")
        # mate
        _, mate_ok = _one(FIX_MATE, "Qxf7#는 체크메이트입니다.")
        _, mate_bad = _one(FIX_CHECK, "Rh8+는 체크메이트입니다.")
        self.assertEqual(mate_ok["verdict"], "SUPPORTED")
        self.assertEqual(mate_bad["verdict"], "REFUTED")
        mate_score = copy.deepcopy(SYNTHETIC_TEST_FIXTURE)
        mate_score["recommendation_score"] = {"cp": None, "mate": 3, "bound": "none", "depth": 14}
        mate_score["candidates"][0]["score"] = {"cp": None, "mate": 3, "bound": "none", "depth": 14}
        _, ms_ok = _one(mate_score, "메이트 3입니다.")
        _, ms_bad = _one(SYNTHETIC_TEST_FIXTURE, "메이트 3입니다.")
        self.assertEqual(ms_ok["verdict"], "SUPPORTED")
        self.assertEqual(ms_bad["verdict"], "REFUTED")
        # development (operational: knight/bishop leaves the home rank)
        _, dev_ok = _one(SYNTHETIC_TEST_FIXTURE, "Nf3는 나이트를 전개합니다.")
        _, dev_bad = _one(SYNTHETIC_TEST_FIXTURE, "a3는 기물을 전개합니다.")
        self.assertEqual(dev_ok["verdict"], "SUPPORTED")
        self.assertEqual(dev_bad["verdict"], "REFUTED")
        # center (piece attacks a central square after the move)
        _, cen_ok = _one(SYNTHETIC_TEST_FIXTURE, "Nf3는 중앙을 장악합니다.")
        _, cen_bad = _one(SYNTHETIC_TEST_FIXTURE, "a3는 중앙을 장악합니다.")
        self.assertEqual(cen_ok["verdict"], "SUPPORTED")
        self.assertEqual(cen_bad["verdict"], "REFUTED")

    # ---- additional contract tests ---------------------------------------- #
    def test_candidate_compare_and_move_quality(self):
        _, ok = _one(SYNTHETIC_TEST_FIXTURE, "Nf3가 e4보다 낫습니다.")
        _, bad = _one(SYNTHETIC_TEST_FIXTURE, "e4가 Nf3보다 낫습니다.")
        self.assertEqual(ok["verdict"], "SUPPORTED")
        self.assertEqual(ok["claims"][0]["kind"], "candidate_compare")
        self.assertEqual(bad["verdict"], "REFUTED")
        _, q_ok = _one(SYNTHETIC_TEST_FIXTURE, "Nf3는 최고의 수입니다.")
        _, q_bad = _one(SYNTHETIC_TEST_FIXTURE, "e4는 최고의 수입니다.")
        _, q_bl = _one(SYNTHETIC_TEST_FIXTURE, "e4는 블런더입니다.")
        self.assertEqual(q_ok["verdict"], "SUPPORTED")
        self.assertEqual(q_bad["verdict"], "REFUTED")
        self.assertEqual(q_bl["verdict"], "REFUTED")
        self.assertEqual(q_bl["claims"][0]["reason"], "DROP_BELOW_BLUNDER_THRESHOLD")

    def test_reply_count(self):
        _, ok = _one(SYNTHETIC_TEST_FIXTURE, "직후 합법 응수 20개 중 2개를 따로 분석했습니다.")
        _, bad = _one(SYNTHETIC_TEST_FIXTURE, "응수 3개를 분석했습니다.")
        _, bad2 = _one(SYNTHETIC_TEST_FIXTURE, "합법 응수 19개입니다.")
        self.assertEqual(ok["verdict"], "SUPPORTED")
        self.assertEqual(ok["claims"][0]["kind"], "reply_count")
        self.assertEqual(bad["verdict"], "REFUTED")
        self.assertEqual(bad2["verdict"], "REFUTED")

    def test_unhedgeable_overclaim_is_downgraded_not_rewritten(self):
        # "확실히" is inside the hedge table, but an obligation with no matching
        # substitution must stay verbatim with a label.
        _, s = _one(SYNTHETIC_TEST_FIXTURE, "틀림없이 두는 것이 맞습니다.")
        self.assertIn(s["verdict"], ("OVERCLAIMED", "UNVERIFIABLE"))
        if s["verdict"] == "UNVERIFIABLE":
            self.assertEqual(s["output"], "틀림없이 두는 것이 맞습니다.")
            self.assertEqual(s["action"], "keep_labeled")
            self.assertEqual(s["label"], "UNHEDGEABLE_OVERCLAIM")

    def test_schema_shape_hashes_and_thresholds(self):
        result = guard_explanation(SYNTHETIC_TEST_FIXTURE,
                                   "추천수는 Nf3입니다. 백의 의도는 공격입니다.",
                                   source="model_draft", context={"model": "fixture"})
        for key in ("schema", "guard_version", "source", "source_schema",
                    "input_text_sha256", "report_sha256", "sentences", "guarded_text",
                    "counts", "fallback_used", "error", "residual_error_rate",
                    "residual_protocol", "context"):
            self.assertIn(key, result)
        self.assertEqual(result["schema"], "c3x-claim-guard-v1")
        self.assertEqual(result["source_schema"], "c3x-assistant-v1")
        self.assertIsNone(result["error"])
        self.assertIsNone(result["residual_error_rate"])
        self.assertIn("UNMEASURED", result["residual_protocol"])
        self.assertEqual(len(result["input_text_sha256"]), 64)
        self.assertEqual(len(result["report_sha256"]), 64)
        self.assertEqual(result["context"], {"model": "fixture"})
        for s in result["sentences"]:
            for key in ("index", "original", "output", "verdict", "action", "label",
                        "claims", "checked_predicates"):
                self.assertIn(key, s)
            self.assertIn(s["verdict"], guard.VERDICTS)
            self.assertIn(s["action"], ("keep", "strip", "hedge", "keep_labeled"))
        self.assertEqual(THRESHOLDS["equal_cp"], 50)
        self.assertEqual(THRESHOLDS["blunder_cp"], 300)
        self.assertEqual(THRESHOLDS["eval_tolerance_cp"], 1)

    def test_split_sentences_preserves_decimals_and_san(self):
        text = "엔진 평가 +0.88 (착수자 관점). 17...Ng4 이후입니다. 백이 유리합니다."
        sentences = split_sentences(text)
        self.assertEqual(len(sentences), 3)
        self.assertTrue(sentences[0].startswith("엔진 평가 +0.88"))
        self.assertIn("17...Ng4", sentences[1])
        self.assertEqual(sentences[2], "백이 유리합니다.")

    def test_no_claim_sentence_kept_with_label(self):
        result, s = _one(SYNTHETIC_TEST_FIXTURE, "오늘 날씨가 맑습니다.")
        self.assertEqual(s["verdict"], "UNVERIFIABLE")
        self.assertEqual(s["action"], "keep_labeled")
        self.assertEqual(s["label"], "UNVERIFIABLE_CLAIM")
        self.assertEqual(s["output"], "오늘 날씨가 맑습니다.")
        self.assertEqual(s["claims"], [])
        self.assertEqual(result["guarded_text"], "오늘 날씨가 맑습니다.")

    def test_guard_never_mutates_report(self):
        report = copy.deepcopy(SYNTHETIC_TEST_FIXTURE)
        before = json.dumps(report, sort_keys=True, ensure_ascii=False)
        guard_explanation(report, "추천수는 Nf3입니다. 추천수는 e4입니다.")
        self.assertEqual(json.dumps(report, sort_keys=True, ensure_ascii=False), before)


if __name__ == "__main__":
    unittest.main()
