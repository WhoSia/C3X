"""Locks: the guard hashes the report before the context status is recorded,
and an "engine supports" claim on cloud or book evidence is TRACK_CONFUSION."""
import copy
import json
import unittest
from unittest.mock import patch

import chess

import c3x_analysis_application as application
import c3x_claim_guard as guard
from c3x_polywdl_bridge import RECORD_STRUCT, build_context, polyglot_key
from test_c3x_analysis_application_polywdl import ask

START = chess.STARTING_FEN
SENTENCE = "The engine supports e4."
# Synthetic fixtures: not engine output, not a real book.
CLOUD = {"schema": "polywdl.eval_shard.v1", "source": "lichess_cloud",
         "key": polyglot_key(START), "fen": START, "depth": 1, "multipv": 1,
         "pvs": [{"move": "e2e4", "cp": 1}]}
E2E4 = (1 << 9) | (4 << 6) | (3 << 3) | 4
BOOK = RECORD_STRUCT.pack(int(polyglot_key(START), 16), E2E4, 1, 0)


def backing(context):
    out = guard.guard_explanation({"fen": START}, SENTENCE, polywdl=context)
    return [(c["status"], c["reason"]) for s in out["sentences"]
            for c in s["claims"] if c["kind"] == "engine_backing"]


class ReportHashOrderTests(unittest.TestCase):
    def test_report_hash_is_taken_before_the_status_is_written(self):
        seen = []

        def spy(report, *args, **kwargs):
            seen.append(copy.deepcopy(report))
            return guard.guard_explanation(report, *args, **kwargs)

        with patch.object(application, "guard_explanation", spy):
            out = ask(polywdl_context=build_context(START))
        self.assertNotIn("polywdl_context_status", seen[0])
        self.assertEqual(out["polywdl_context_status"], "APPLIED")
        self.assertEqual(out["claim_guard"]["report_sha256"], guard._report_sha(seen[0]))
        late = dict(seen[0], polywdl_context_status="APPLIED")
        self.assertNotEqual(out["claim_guard"]["report_sha256"], guard._report_sha(late))


class TrackConfusionTests(unittest.TestCase):
    def test_synthetic_cloud_record_is_not_engine_backing(self):
        context = build_context(START, eval_records=[json.dumps(CLOUD)])
        self.assertEqual(context["primary_track"], "lichess_cloud")
        self.assertEqual(backing(context), [("REFUTED", "TRACK_CONFUSION")])

    def test_synthetic_book_is_not_engine_backing(self):
        context = build_context(START, book=BOOK)
        self.assertEqual(context["primary_track"], "master_frequency")
        self.assertEqual(backing(context), [("REFUTED", "TRACK_CONFUSION")])

    def test_negative_control_no_evidence_is_not_confusion(self):
        self.assertEqual(backing(build_context(START)),
                         [("UNVERIFIABLE", "NO_ENGINE_TRACK")])


if __name__ == "__main__":
    unittest.main()
