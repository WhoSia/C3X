"""Actual default MCP study acceptance, no exhaustive sweep or learner claim."""
import argparse,asyncio,json,sys
from pathlib import Path
import chess
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
from c3x_strategic_digest import immediate
from c3x_assistant_questions import answer_question

POSITIONS=(
    ("r1bqr1k1/pp1n1pbp/2p2np1/3p4/3Pp3/1PN1P1P1/PBPNQPBP/2KR3R b - - 1 11","b7b5"),
    ("8/3r1p2/2R1pkp1/8/3r1P2/Q6P/5P2/6K1 w - - 3 51","a3c3"),
    (chess.STARTING_FEN,"d2d4"),
)
async def run(args):
    rows=[];comparisons=[]
    server=StdioServerParameters(command=sys.executable,args=[str(Path(__file__).with_name("c3x_mcp.py")),
        "--stockfish",args.stockfish,"--evaluation-mode","nnue","--nnue-file",args.nnue])
    async with stdio_client(server) as (rd,wr):
        async with ClientSession(rd,wr) as s:
            await s.initialize()
            tools=await s.list_tools()
            assert "compare_moves" in {t.name for t in tools.tools}
            for fen,manual in POSITIONS:
                r=await s.call_tool("analyze_position",{"fen":fen,"manual":manual,"question":"추천수의 계획은?"})
                if r.isError:raise RuntimeError(str(r))
                p=r.structuredContent;board=chess.Board(fen)
                assert p["question_answer"]["status"]=="EVIDENCE_ANSWER"
                assert p["engine_provenance"]["evaluation_mode"]=="nnue"
                for c in p["candidates"]:
                    d=c["strategic_digest"]
                    assert d["immediate"]==immediate(board,c["uci"])
                    assert d["sampled_replies"]==len(c["replies"])
                    assert d["complete_replies"]==sum(len(q["line"]["uci"])>=4 for q in c["replies"])
                    assert c["evidence_id"].startswith("sha256:")
                    for q in c["replies"]:
                        assert q["line"]["uci"][:2]==[c["uci"],q["reply_uci"]]
                a=p["candidates"][0];b=next((c for c in p["candidates"] if c["uci"]!=a["uci"]),None)
                questions=["왜 "+a["uci"]+"인가요?"]
                if b:questions.append(a["uci"]+"와 "+b["uci"]+"의 차이?")
                if a["replies"]:questions.append("상대 "+a["replies"][0]["reply_uci"]+"에는?")
                answers=[{"question":q,**answer_question(p,q)} for q in questions]
                assert all(x["status"]=="EVIDENCE_ANSWER" for x in answers)
                rows.append({"report":p,"answers":answers})
                if b:
                    cr=await s.call_tool("compare_moves",{"fen":fen,"candidate_a":a["uci"],"candidate_b":b["uci"]})
                    assert not cr.isError,cr
                    c=cr.structuredContent
                    assert [x["uci"] for x in c["candidates"]]==[a["uci"],b["uci"]]
                    assert 2<=c["engine_calls"]<=6 and c["requested_ceiling"]==160000
                    assert c["evidence_id"].startswith("sha256:")
                    d=c["comparison"]
                    if d["status"]=="OBSERVED":assert all(len(x)==4 for x in d["witnesses"])
                    comparisons.append(c)
                print("STUDY_CASE",p["best"],len(p["candidates"]),len(answers),flush=True)
    summary={"positions":len(rows),"candidates":sum(len(r["report"]["candidates"]) for r in rows),
        "questions_answered":sum(1+len(r["answers"]) for r in rows),
        "focused_comparisons":len(comparisons),"comparison_sources":[c["comparison"]["source"] for c in comparisons],"engine_calls":sum(r["report"]["engine_calls"] for r in rows)+sum(c["engine_calls"] for c in comparisons),
        "reported_nodes":sum(r["report"]["reported_nodes"] for r in rows)+sum(c["reported_nodes"] for c in comparisons),
        "scope":"actual default MCP, three exposed positions; question contract acceptance not semantic or learner quality"}
    Path(args.output).write_text(json.dumps({"summary":summary,"records":rows,"comparisons":comparisons},ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("STUDY_ACCEPTANCE",json.dumps(summary),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("stockfish","nnue","output"):p.add_argument("--"+k,required=True)
    asyncio.run(asyncio.wait_for(run(p.parse_args()),300))
