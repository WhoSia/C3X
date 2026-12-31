"""Application integration: claim_guard is additive and keeps the old contract."""
import json
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import chess

from c3x_analysis_application import AnalysisApplication


class Engine:
    """Minimal fake engine with the same contract as test_c3x_assistant.Engine."""

    def analyse(self, b, limit, multipv=1, root_moves=None, **kw):
        legal = list(b.legal_moves)
        first = root_moves or legal[:multipv]
        out = []
        for m in first:
            q = b.copy()
            q.push(m)
            pv = [m]
            for _ in range(3):
                if q.is_game_over(claim_draw=False):
                    break
                x = next(iter(q.legal_moves))
                pv.append(x)
                q.push(x)
            out.append({"pv": pv, "score": chess.engine.PovScore(chess.engine.Cp(20), b.turn),
                        "depth": 8, "nodes": 100})
        return out


def rec(b, e, n):
    m = chess.Move.from_uci("e2e4")
    return {"uci": m.uci(), "san": b.san(m), "pv": ["e2e4", "e7e5", "g1f3"],
            "cp": 30, "mate": None, "bound": "none", "depth": 8, "nodes": 100}


class Sessions:
    @contextmanager
    def session(self):
        yield Engine(), {"engine_name": "fixture"}


def _raw(obj):
    return json.dumps(obj).encode()


class ApplicationClaimGuardTests(unittest.TestCase):
    def test_17_model_output_explicit_draft_contract_preserved(self):
        # mirrors product/test_c3x_assistant.py::test_model_output_explicit_draft
        with patch("c3x_assistant.recommendation", rec):
            r = AnalysisApplication(Sessions(), language_model=lambda p: "fixture draft").assistant(
                _raw({"fen": chess.STARTING_FEN, "question": "왜?"}))
        self.assertEqual(r["language_status"], "MODEL_DRAFT_UNVERIFIED")
        self.assertEqual(r["model_explanation"], "fixture draft")
        # additive fields only
        self.assertIn("claim_guard", r)
        self.assertIn("guarded_explanation", r)
        guard = r["claim_guard"]
        self.assertEqual(guard["schema"], "c3x-claim-guard-v1")
        self.assertEqual(guard["source"], "model_draft")
        self.assertEqual(guard["source_schema"], "c3x-assistant-v1")
        self.assertIsNone(guard["error"])
        self.assertIsNone(guard["residual_error_rate"])
        self.assertEqual(r["guarded_explanation"], guard["guarded_text"])
        self.assertEqual(r["guarded_explanation"], "fixture draft")
        s = guard["sentences"][0]
        self.assertEqual(s["verdict"], "UNVERIFIABLE")
        self.assertEqual(s["action"], "keep_labeled")
        self.assertEqual(s["label"], "UNVERIFIABLE_CLAIM")
        self.assertEqual(r["schema"], "c3x-assistant-v1")

    def test_draft_guard_fields_and_raw_draft_preserved(self):
        draft = "추천수는 d4입니다. 엔진 평가 +0.30 (착수자 관점). 이 수는 반드시 두어야 합니다."
        with patch("c3x_assistant.recommendation", rec):
            r = AnalysisApplication(Sessions(), language_model=lambda p: draft).assistant(
                _raw({"fen": chess.STARTING_FEN}))
        self.assertEqual(r["language_status"], "MODEL_DRAFT_UNVERIFIED")
        self.assertEqual(r["model_explanation"], draft)  # raw draft is not overwritten
        g = r["claim_guard"]
        self.assertEqual(g["counts"], {"total": 3, "kept": 1, "stripped": 1, "hedged": 1, "labeled": 0})
        self.assertEqual(g["sentences"][0]["verdict"], "REFUTED")
        self.assertEqual(g["sentences"][0]["claims"][0]["kind"], "best_move")
        self.assertEqual(g["sentences"][1]["verdict"], "SUPPORTED")
        self.assertEqual(g["sentences"][2]["action"], "hedge")
        self.assertNotIn("추천수는 d4입니다", r["guarded_explanation"])
        self.assertIn("엔진 평가 +0.30 (착수자 관점).", r["guarded_explanation"])
        self.assertIn("이 수는 두는 편이 좋습니다.", r["guarded_explanation"])
        self.assertEqual(r["guarded_explanation"], g["guarded_text"])
        # deterministic explanation is untouched
        self.assertIn("추천수는 e4", r["explanation"])

    def test_deterministic_and_failure_paths_do_not_add_claim_guard(self):
        with patch("c3x_assistant.recommendation", rec):
            r = AnalysisApplication(Sessions()).assistant(_raw({"fen": chess.STARTING_FEN}))
        self.assertEqual(r["language_status"], "DETERMINISTIC")
        self.assertNotIn("claim_guard", r)
        self.assertNotIn("model_explanation", r)

        def fail(p):
            raise OSError("fixture")
        with patch("c3x_assistant.recommendation", rec):
            f = AnalysisApplication(Sessions(), language_model=fail).assistant(
                _raw({"fen": chess.STARTING_FEN}))
        self.assertEqual(f["language_status"], "MODEL_UNAVAILABLE_DETERMINISTIC_RETAINED")
        self.assertNotIn("claim_guard", f)
        self.assertIn("추천수는 e4", f["explanation"])

    def test_claim_guard_log_wired_through_application(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "guard.jsonl"
            draft = "추천수는 d4입니다."
            with patch("c3x_assistant.recommendation", rec):
                r = AnalysisApplication(Sessions(), language_model=lambda p: draft,
                                        claim_guard_log=str(path)).assistant(
                    _raw({"fen": chess.STARTING_FEN}))
            self.assertEqual(r["claim_guard"]["counts"]["stripped"], 1)
            rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["schema"], "c3x-claim-guard-log-v1")
            self.assertIsNone(rows[0]["residual_error_rate"])
            self.assertEqual(rows[0]["model"], "fixture")
            self.assertNotIn("추천수는 d4", path.read_text(encoding="utf-8"))
            # all sentences stripped -> deterministic explanation fallback
            self.assertTrue(r["claim_guard"]["fallback_used"])
            self.assertEqual(r["guarded_explanation"], r["explanation"])


if __name__ == "__main__":
    unittest.main()
