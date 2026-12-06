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
from c3x_harness import ChessStudyHarness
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
                                     {"legal_moves", "analyze_position"})
                    result = await session.call_tool("legal_moves", {"fen": chess.STARTING_FEN})
                    self.assertFalse(result.isError)
                    self.assertEqual(len(result.structuredContent["legal_moves"]), 20)
                    result = await session.call_tool(
                        "analyze_position", {"fen": chess.STARTING_FEN, "manual": "d2d4"})
                    self.assertFalse(result.isError)
                    self.assertEqual(result.structuredContent["best"], "e2e4")
                    self.assertEqual(result.structuredContent["schema"], "c3x-harness-evidence-v1")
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
