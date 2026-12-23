import asyncio
import importlib.util
import json
from contextlib import contextmanager
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import chess
from c3x_analysis_application import AnalysisApplication
from c3x_harness import ChessStudyHarness, evidence_id
from c3x_focused_probe import root_score
from test_c3x_assistant import Engine, rec


class FixtureSessions:
    def __init__(self):
        self.calls = 0

    @contextmanager
    def session(self):
        self.calls += 1
        yield Engine(), {"engine_name": "fixture", "evaluation_mode": "fixture"}


class HarnessTests(unittest.TestCase):
    def setUp(self):
        self.sessions = FixtureSessions()
        self.harness = ChessStudyHarness(AnalysisApplication(self.sessions))

    def test_legal_moves_without_engine(self):
        result = self.harness.legal_moves(chess.STARTING_FEN)
        self.assertEqual(len(result["legal_moves"]), 20)
        self.assertIn({"uci": "e2e4", "san": "e4"}, result["legal_moves"])
        self.assertEqual(self.sessions.calls, 0)

    def test_compact_evidence(self):
        with patch("c3x_assistant.recommendation", rec):
            result = self.harness.analyze_position(chess.STARTING_FEN, manual="d2d4")
        self.assertEqual(result["schema"], "c3x-harness-evidence-v1")
        self.assertEqual(result["best"], "e2e4")
        self.assertEqual(result["engine_provenance"]["engine_name"], "fixture")
        self.assertEqual(result["scope"]["score_pov"], "root_side_to_move")
        self.assertFalse(result["scope"]["causal_explanation_validated"])
        self.assertNotIn("language_prompt", result)
        self.assertNotIn("model_explanation", result)
        self.assertNotIn("frames", result["candidates"][0]["main"])
        self.assertEqual(self.sessions.calls, 1)
        for candidate in result["candidates"]:
            self.assertEqual(candidate["sampled_replies"], len(candidate["replies"]))
            self.assertLessEqual(candidate["sampled_replies"], candidate["legal_replies"])

    def test_probe_single_search_and_root_perspective(self):
        result = self.harness.probe_reply(chess.STARTING_FEN, "e2e4", "e7e5")
        self.assertEqual(result["line"]["uci"][:2], ["e2e4", "e7e5"])
        self.assertEqual(result["forced_reply_score"]["cp"], -20)
        self.assertEqual(result["engine_calls"], 1)
        self.assertEqual(result["sampled_replies"], 1)
        self.assertEqual(result["legal_replies"], 20)
        self.assertIsNone(result["history"])
        self.assertEqual(self.sessions.calls, 1)
        self.assertTrue(result["evidence_id"].startswith("sha256:"))
        self.assertNotIn("frames", result["line"])

    def test_probe_invalid_reply_before_engine(self):
        for candidate, reply in (("e2e4", "e2e3"), ("e2e5", "e7e5"), ("e2e4", "0000")):
            with self.subTest(candidate=candidate, reply=reply), self.assertRaises(ValueError):
                self.harness.probe_reply(chess.STARTING_FEN, candidate, reply)
        self.assertEqual(self.sessions.calls, 0)

    def test_score_mate_bound_conversion(self):
        self.assertEqual(root_score({"cp": None, "mate": 3, "bound": "lower", "depth": 12}),
                         {"cp": None, "mate": -3, "bound": "upper", "depth": 12})
        self.assertEqual(root_score({"cp": -40, "mate": None, "bound": "upper", "depth": 9}),
                         {"cp": 40, "mate": None, "bound": "lower", "depth": 9})

    def test_evidence_id_canonical_and_context_sensitive(self):
        a = evidence_id({"fen": "position-a"}, {"a": 1, "b": 2})
        self.assertEqual(a, evidence_id({"fen": "position-a"}, {"b": 2, "a": 1}))
        self.assertNotEqual(a, evidence_id({"fen": "position-b"}, {"a": 1, "b": 2}))
        self.assertNotEqual(a, evidence_id({"fen": "position-a"}, {"a": 1, "b": 3}))
        with patch("c3x_assistant.recommendation", rec):
            r = self.harness.analyze_position(chess.STARTING_FEN)
        self.assertFalse(r["history_supplied"])
        self.assertEqual(len({c["evidence_id"] for c in r["candidates"]}), len(r["candidates"]))

    def test_invalid_request_before_search(self):
        for kwargs in ({"nodes": 1}, {"manual": "e2e5"}, {"history": ["e2e4"]}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.harness.analyze_position(chess.STARTING_FEN, **kwargs)
        self.assertEqual(self.sessions.calls, 0)


@unittest.skipUnless(importlib.util.find_spec("mcp"), "optional MCP SDK not installed")
class StdioTests(unittest.TestCase):
    def test_sdk_round_trip(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        async def round_trip():
            params = StdioServerParameters(
                command=sys.executable,
                args=[str(Path(__file__).resolve()), "--serve-fixture"],
            )
            async with stdio_client(params) as (reader, writer):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    self.assertEqual({t.name for t in tools.tools},
                                     {"legal_moves","tell_game","why_better", "analyze_position", "probe_reply", "compare_moves", "study_game", "study_plan"})
                    from c3x_mcp import DEFAULT_TOOLS
                    self.assertEqual({t.name for t in tools.tools}, DEFAULT_TOOLS)
                    result = await session.call_tool("legal_moves", {"fen": chess.STARTING_FEN})
                    self.assertFalse(result.isError)
                    self.assertEqual(len(result.structuredContent["legal_moves"]), 20)
                    result = await session.call_tool(
                        "analyze_position", {"fen": chess.STARTING_FEN, "manual": "d2d4"})
                    self.assertFalse(result.isError)
                    self.assertEqual(result.structuredContent["best"], "e2e4")
                    self.assertEqual(result.structuredContent["schema"], "c3x-harness-evidence-v1")
                    cmp = await session.call_tool("compare_moves", {"fen": chess.STARTING_FEN,"candidate_a":"e2e4","candidate_b":"d2d4"})
                    self.assertFalse(cmp.isError)
                    self.assertEqual([c["uci"] for c in cmp.structuredContent["candidates"]],["e2e4","d2d4"])
                    probe = await session.call_tool("probe_reply", {"fen": chess.STARTING_FEN, "candidate": "e2e4", "reply": "e7e5"})
                    self.assertFalse(probe.isError)
                    self.assertEqual(probe.structuredContent["engine_calls"], 1)
                    self.assertEqual(probe.structuredContent["line"]["uci"][:2], ["e2e4", "e7e5"])
                    invalid = await session.call_tool(
                        "analyze_position", {"fen": chess.STARTING_FEN, "nodes": 1})
                    self.assertTrue(invalid.isError)

        asyncio.run(asyncio.wait_for(round_trip(), 40))


if __name__ == "__main__":
    if sys.argv[1:] == ["--serve-fixture"]:
        from c3x_mcp import build_server
        with patch("c3x_assistant.recommendation", rec):
            build_server(ChessStudyHarness(AnalysisApplication(FixtureSessions()))).run(
                transport="stdio")
    else:
        unittest.main()
