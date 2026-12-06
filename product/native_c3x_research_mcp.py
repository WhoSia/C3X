"""Native opt-in research MCP acceptance. No learner/host quality claim."""
import argparse
import asyncio
import json
from pathlib import Path
import sys
import chess
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
from native_c3x_mcp_diagnostic import B5,QC3,replay
from c3x_policy_effect_bounds import effect_bounds,difference,coverage
from c3x_effect_trajectory import trajectory

async def run(args):
    base=[str(Path(__file__).with_name("c3x_mcp.py")),"--stockfish",args.stockfish,
          "--evaluation-mode","nnue","--nnue-file",args.nnue]
    if args.maia_checkpoint:base+=["--maia-checkpoint",args.maia_checkpoint]
    async with stdio_client(StdioServerParameters(command=sys.executable,args=base)) as (r,w):
        async with ClientSession(r,w) as s:
            await s.initialize()
            assert {t.name for t in (await s.list_tools()).tools}=={"legal_moves","analyze_position","probe_reply"}
    async with stdio_client(StdioServerParameters(command=sys.executable,args=base+["--research"])) as (r,w):
        async with ClientSession(r,w) as s:
            await s.initialize()
            assert {t.name for t in (await s.list_tools()).tools}=={"legal_moves","analyze_position","probe_reply","adaptive_reply","compare_policies"}
            async def call(name,payload):
                x=await s.call_tool(name,payload)
                assert not x.isError,x
                return x.structuredContent
            async def invalid(name,payload):
                assert (await s.call_tool(name,payload)).isError
            def check_acquisition(fen,candidate,reply,a):
                assert 1<=a["engine_calls"]<=2 and a["requested_nodes"]<=80000
                assert a["requested_ceiling"]==80000
                assert a["requested_nodes"]==sum(x["receipt"]["nodes_requested"] for x in a["attempts"])
                assert a["receipt"]==a["attempts"][a["selected"]]["receipt"]
                assert a["complete"]==(len(a["receipt"]["line"]["uci"])>=8)
                for x in a["attempts"]:
                    p=x["receipt"]
                    assert p["line"]["uci"][:2]==[candidate,reply]
                    replay(fen,p["line"])
                    assert p["scope"]["mate_distance_origin"]==("after_candidate" if x["method"]=="forced" else "after_pair")
            await invalid("adaptive_reply",{"fen":B5,"candidate":"b7b5","reply":"0000"})
            await invalid("compare_policies",{"fen":B5,"candidate_a":"b7b5","candidate_b":"b7b5"})
            probes=[]
            for reply in ("h2h3","d1e1","f2f3"):
                if chess.Move.from_uci(reply) not in (lambda b:(b.push_uci("b7b5"),b)[1])(chess.Board(B5)).legal_moves:
                    continue
                p=await call("adaptive_reply",{"fen":B5,"candidate":"b7b5","reply":reply})
                check_acquisition(B5,"b7b5",reply,p)
                assert p["engine_provenance"]["engine_name"].startswith("Stockfish 16")
                probes.append(p)
            assert probes
            reports=[]
            for fen,a,b in [(B5,"b7b5","b7b6"),(QC3,"a3c3","a3a7")]:
                board=chess.Board(fen)
                assert all(chess.Move.from_uci(x) in board.legal_moves for x in (a,b))
                q=await call("compare_policies",{"fen":fen,"candidate_a":a,"candidate_b":b})
                assert q["requested_nodes"]<=q["requested_ceiling"]==720000
                assert q["engine_provenance"]["evaluation_mode"]=="nnue"
                assert q["scope"]["causal_explanation_validated"] is False
                assert q["evidence_id"].startswith("sha256:")
                assert [z["uci"] for z in q["branches"]]==[a,b]
                if args.maia_checkpoint:assert "human_1800" in q["comparisons"]
                for z in q["branches"]:
                    child=board.copy();child.push_uci(z["uci"])
                    assert set(z["policies"]["uniform_full"])=={m.uci() for m in child.legal_moves}
                    assert len(z["paths"])<=4
                    for p in z["paths"]:
                        check_acquisition(fen,z["uci"],p["reply"],p["acquisition"])
                        assert z["observations"][p["reply"]]==trajectory(board,p["acquisition"]["receipt"]["line"]["uci"],8)
                x,y=q["branches"]
                for name,c in q["comparisons"].items():
                    assert c["a_coverage"]==coverage(x["policies"][name],x["observations"])
                    assert c["b_coverage"]==coverage(y["policies"][name],y["observations"])
                    for e in c["events"]:
                        event=(e["metric"],e["direction"])
                        v=effect_bounds(x["policies"][name],x["observations"],event)
                        u=effect_bounds(y["policies"][name],y["observations"],event)
                        assert e["a"]==v and e["b"]==u and e["difference"]==difference(v,u)
                reports.append(q)
            receipt={"schema":"c3x-research-mcp-acceptance-v1","default_tools":3,"research_tools":5,
                     "invalid_requests_rejected":2,"maia_configured":bool(args.maia_checkpoint),
                     "probes":probes,"contrasts":reports,
                     "engine_calls":sum(r["engine_calls"] for r in probes+reports),
                     "reported_nodes":sum(r["reported_nodes"] for r in probes+reports),
                     "requested_nodes":sum(r["requested_nodes"] for r in probes+reports)}
            Path(args.output).write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
            print("RESEARCH_MCP_SUMMARY",json.dumps({k:v for k,v in receipt.items() if k not in ("probes","contrasts")}),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--stockfish",required=True);p.add_argument("--nnue",required=True)
    p.add_argument("--maia-checkpoint")
    p.add_argument("--output",default="research-mcp-receipt.json")
    asyncio.run(asyncio.wait_for(run(p.parse_args()),timeout=900))
