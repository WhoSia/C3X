"""Optional polywdl_context on the application: additive, position-bound."""
import json
import unittest
from unittest.mock import patch

import chess

from c3x_analysis_application import AnalysisApplication
from c3x_polywdl_bridge import build_context
from test_c3x_claim_guard_application import Sessions, rec

ONLY = "e4 is the only move."
AFTER_E4 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"


def ask(**kwargs):
    with patch("c3x_assistant.recommendation", rec):
        app = AnalysisApplication(Sessions(), language_model=lambda p: ONLY, **kwargs)
        body = json.dumps({"fen": chess.STARTING_FEN, "question": "왜?"}).encode()
        return app.assistant(body)


def reasons(report):
    return [c["reason"] for s in report["claim_guard"]["sentences"] for c in s["claims"]]


class PolywdlContextTests(unittest.TestCase):
    def test_no_argument_and_none_give_the_same_report(self):
        plain, explicit = ask(), ask(polywdl_context=None)
        self.assertEqual(plain, explicit)
        self.assertNotIn("polywdl_context_status", plain)
        self.assertNotIn("polywdl_context_sha256", plain["claim_guard"])

    def test_matching_context_reaches_the_guard(self):
        ctx = build_context(chess.STARTING_FEN)
        out = ask(polywdl_context=ctx)
        self.assertEqual(out["polywdl_context_status"], "APPLIED")
        self.assertEqual(out["claim_guard"]["polywdl_context_sha256"], ctx["context_sha256"])
        self.assertIn("NO_ENGINE_EVAL_EVIDENCE", reasons(out))

    def test_negative_control_other_position_is_not_applied(self):
        out = ask(polywdl_context=build_context(AFTER_E4))
        self.assertEqual(out["polywdl_context_status"], "IGNORED_POSITION_MISMATCH")
        self.assertNotIn("polywdl_context_sha256", out["claim_guard"])
        self.assertEqual(out["claim_guard"], ask()["claim_guard"])

    def test_negative_control_foreign_dict_is_rejected(self):
        for bad in ({}, {"schema": "other"}, "text"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                AnalysisApplication(Sessions(), polywdl_context=bad)


if __name__ == "__main__":
    unittest.main()
