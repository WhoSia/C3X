import asyncio
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import chess
from c3x_analysis_application import AnalysisApplication
from c3x_harness import ChessStudyHarness
from test_c3x_harness import FixtureSessions
from test_c3x_assistant import rec

class ResearchHarnessTests(unittest.TestCase):
    def setUp(self):
        self.sessions=FixtureSessions()
        self.h=ChessStudyHarness(AnalysisApplication(self.sessions,language_model=lambda _:self.fail("LLM invoked")))
    def test_analysis_is_evidence_only(self):
        with patch("c3x_assistant.recommendation",rec):
            result=self.h.analyze_position(chess.STARTING_FEN)
        self.assertNotIn("model_explanation",result)
    def test_adaptive_budget_and_provenance(self):
        r=self.h.adaptive_reply(chess.STARTING_FEN,"e2e4","e7e5")
        self.assertEqual(r["schema"],"c3x-adaptive-reply-v1")
        self.assertEqual(r["requested_ceiling"],80000)
        self.assertEqual(r["requested_nodes"],80000)
        self.assertEqual(r["engine_calls"],2)
        self.assertEqual(r["receipt"]["line"]["uci"][:2],["e2e4","e7e5"])
        self.assertEqual(r["attempts"][0]["receipt"]["scope"]["mate_distance_origin"],"after_candidate")
        self.assertEqual(r["attempts"][1]["receipt"]["scope"]["mate_distance_origin"],"after_pair")
        self.assertTrue(r["evidence_id"].startswith("sha256:"))
        self.assertEqual(self.sessions.calls,1)
    def test_contrast_is_bounded_and_model_optional(self):
        r=self.h.compare_policies(chess.STARTING_FEN,"e2e4","d2d4")
        self.assertEqual(r["schema"],"c3x-policy-contrast-v1")
        self.assertEqual(r["requested_ceiling"],720000)
        self.assertLessEqual(r["requested_nodes"],400000)
        self.assertEqual(set(r["comparisons"]),{"uniform_full","engine_rank_conditional"})
        self.assertEqual([b["uci"] for b in r["branches"]],["e2e4","d2d4"])
        self.assertIsNone(r["elo"])
        self.assertEqual(self.sessions.calls,1)
    def test_human_policy_evaluated_on_each_child(self):
        boards=[]
        def policy(b,elo):
            boards.append((b.peek().uci(),elo))
            return {m.uci():1/b.legal_moves.count() for m in b.legal_moves}
        h=ChessStudyHarness(AnalysisApplication(self.sessions,human_policy=policy))
        r=h.compare_policies(chess.STARTING_FEN,"e2e4","d2d4",elo=1200)
        self.assertEqual(boards,[("e2e4",1200),("d2d4",1200)])
        self.assertIn("human_1200",r["comparisons"])
        self.assertLessEqual(r["requested_nodes"],720000)
    def test_reject_before_session(self):
        for a,b in (("e2e4","e2e4"),("e2e5","d2d4"),("0000","d2d4")):
            with self.assertRaises(ValueError):self.h.compare_policies(chess.STARTING_FEN,a,b)
        with self.assertRaises(ValueError):self.h.adaptive_reply(chess.STARTING_FEN,"e2e4","0000")
        self.assertEqual(self.sessions.calls,0)

@unittest.skipUnless(importlib.util.find_spec("mcp"),"optional MCP SDK")
class ResearchStdioTests(unittest.TestCase):
    def test_opt_in_round_trip(self):
        from mcp import ClientSession,StdioServerParameters
        from mcp.client.stdio import stdio_client
        async def run():
            p=StdioServerParameters(command=sys.executable,args=[str(Path(__file__).resolve()),"--fixture"])
            async with stdio_client(p) as (reader,writer):
                async with ClientSession(reader,writer) as s:
                    await s.initialize()
                    names={t.name for t in (await s.list_tools()).tools}
                    self.assertEqual(names,{"legal_moves","tell_game","why_better","analyze_position","probe_reply","compare_moves","study_game","study_plan","adaptive_reply","compare_policies"})
                    from c3x_mcp import RESEARCH_TOOLS
                    self.assertEqual(names,RESEARCH_TOOLS)
                    r=await s.call_tool("adaptive_reply",{"fen":chess.STARTING_FEN,"candidate":"e2e4","reply":"e7e5"})
                    self.assertFalse(r.isError)
                    r=await s.call_tool("compare_policies",{"fen":chess.STARTING_FEN,"candidate_a":"e2e4","candidate_b":"d2d4"})
                    self.assertFalse(r.isError)
                    self.assertEqual(r.structuredContent["schema"],"c3x-policy-contrast-v1")
                    bad=await s.call_tool("compare_policies",{"fen":chess.STARTING_FEN,"candidate_a":"e2e4","candidate_b":"e2e4"})
                    self.assertTrue(bad.isError)
        asyncio.run(asyncio.wait_for(run(),40))

if __name__=="__main__":
    if sys.argv[1:]==["--fixture"]:
        from c3x_mcp import build_server
        build_server(ChessStudyHarness(AnalysisApplication(FixtureSessions())),research=True).run(transport="stdio")
    else:unittest.main()
