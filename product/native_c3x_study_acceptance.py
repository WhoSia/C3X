"""Actual default MCP study acceptance, no exhaustive sweep or learner claim."""
import argparse,asyncio,json,sys
from pathlib import Path
import chess
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
from c3x_strategic_digest import immediate
from c3x_ray_fibers import candidate_delta,contrast_projection
from c3x_assistant_questions import answer_question

POSITIONS=(
    ("r1bqr1k1/pp1n1pbp/2p2np1/3p4/3Pp3/1PN1P1P1/PBPNQPBP/2KR3R b - - 1 11","b7b5"),
    ("8/3r1p2/2R1pkp1/8/3r1P2/Q6P/5P2/6K1 w - - 3 51","a3c3"),
    (chess.STARTING_FEN,"d2d4"),
)
PGN='[Result "1-0"]\n\n1. e4 e5 2. Nf3 d6 3. d4 Bg4 4. dxe5 Bxf3 5. Qxf3 dxe5 6. Bc4 Nf6 7. Qb3 Qe7 8. Nc3 c6 9. Bg5 b5 10. Nxb5 cxb5 11. Bxb5+ Nbd7 12. O-O-O Rd8 13. Rxd7 Rxd7 14. Rd1 Qe6 15. Bxd7+ Nxd7 16. Qb8+ Nxb8 17. Rd8# 1-0'

async def run(args):
    rows=[];comparisons=[];plans=[];game=None;fiber_case=None
    server=StdioServerParameters(command=sys.executable,args=[str(Path(__file__).with_name("c3x_mcp.py")),
        "--stockfish",args.stockfish,"--evaluation-mode","nnue","--nnue-file",args.nnue])
    async with stdio_client(server) as (rd,wr):
        async with ClientSession(rd,wr) as s:
            await s.initialize()
            tools=await s.list_tools()
            assert {"compare_moves","study_game","study_plan"}<={t.name for t in tools.tools}
            for fen,manual in POSITIONS:
                r=await s.call_tool("analyze_position",{"fen":fen,"manual":manual,"question":"추천수의 계획은?"})
                if r.isError:raise RuntimeError(str(r))
                p=r.structuredContent;board=chess.Board(fen)
                assert p["question_answer"]["status"]=="EVIDENCE_ANSWER"
                assert p["engine_provenance"]["evaluation_mode"]=="nnue"
                for c in p["candidates"]:
                    d=c["strategic_digest"]
                    assert d["immediate"]==immediate(board,c["uci"])
                    assert d["ray_fibers"]==candidate_delta(board,c["uci"])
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
                    assert c["concept_comparison"]==contrast_projection(*(x["strategic_digest"]["ray_fibers"] for x in c["candidates"]))
                    comparisons.append(c)
                print("STUDY_CASE",p["best"],len(p["candidates"]),len(answers),flush=True)
            result=await s.call_tool("study_game",{"pgn":PGN,"side":"black","max_lessons":3})
            assert not result.isError,result
            game=result.structuredContent
            assert game["summary"]["plies"]==33 and game["summary"]["selected_side_plies"]==16
            assert len(game["lessons"])==3 and len(game["timeline"])==33
            assert game["coaching"]["lesson_count"]==len(game["lessons"])
            assert sum(game["coaching"]["detail_status_counts"].values())==len(game["lessons"])
            for lesson,index in zip(game["lessons"],game["coaching"]["lesson_index"],strict=True):
                b=chess.Board()
                for u in lesson["history"]:b.push_uci(u)
                assert b.fen(en_passant="fen")==lesson["fen"] and b.turn==chess.BLACK
                assert lesson["evidence_id"].startswith("sha256:")
                candidate=lesson["detail"]["candidates"][1]["uci"]
                action=index["next_study"][0]
                assert action["tool"]=="study_plan" and action["arguments"]=={"fen":lesson["fen"],"history":lesson["history"],"candidate":candidate}
                result=await s.call_tool(action["tool"],action["arguments"])
                assert not result.isError,result
                plan=result.structuredContent
                assert plan["candidate"]==candidate and plan["history"]==lesson["history"]
                assert len(plan["paths"])<=4 and plan["engine_calls"]<=9
                for path in plan["paths"]:
                    q=b.copy(stack=True)
                    for u,san in zip(path["line"]["uci"],path["line"]["san"],strict=True):
                        m=chess.Move.from_uci(u);assert m in q.legal_moves and q.san(m)==san;q.push(m)
                plans.append(plan)
            result=await s.call_tool("compare_moves",{"fen":"4k3/3n1n2/8/5B2/2B5/8/8/4K3 w - - 0 1","candidate_a":"c4b5","candidate_b":"f5g6"})
            assert not result.isError,result
            fiber_case=result.structuredContent
            r=next(r for r in fiber_case["concept_comparison"]["rows"] if r["label"]=="absolute_pin" and r["role"]=="mover_attacks")
            assert r["status"]=="DIFFERENT_SHAPE_MULTISET"
            assert r["a"][0]["distances"]==[2,1] and r["b"][0]["distances"]==[1,1]
            invalid=await s.call_tool("study_game",{"pgn":"1. e4 *"})
            assert invalid.isError
    summary={"fiber_case_calls":fiber_case["engine_calls"],"fiber_case_nodes":fiber_case["reported_nodes"],"game_summary":game["summary"],"coaching_status":game["coaching"]["detail_status_counts"],"coaching_themes":len(game["coaching"]["themes"]),
        "new_ray_witnesses":sum(len(c["strategic_digest"]["ray_fibers"]["created"]) for r in rows for c in r["report"]["candidates"])+sum(len(c["strategic_digest"]["ray_fibers"]["created"]) for l in game["lessons"] for c in l["detail"]["candidates"]),"game_calls":game["engine_calls"],"game_nodes":game["reported_nodes"],
        "plan_count":len(plans),"plan_paths":sum(len(p["paths"]) for p in plans),
        "plan_calls":sum(p["engine_calls"] for p in plans),"plan_nodes":sum(p["reported_nodes"] for p in plans),
        "positions":len(rows),"candidates":sum(len(r["report"]["candidates"]) for r in rows),
        "questions_answered":sum(1+len(r["answers"]) for r in rows),
        "focused_comparisons":len(comparisons),"comparison_sources":[c["comparison"]["source"] for c in comparisons],"engine_calls":sum(r["report"]["engine_calls"] for r in rows)+sum(c["engine_calls"] for c in comparisons),
        "reported_nodes":sum(r["report"]["reported_nodes"] for r in rows)+sum(c["reported_nodes"] for c in comparisons),
        "scope":"actual default MCP, three exposed positions; question contract acceptance not semantic or learner quality"}
    Path(args.output).write_text(json.dumps({"summary":summary,"records":rows,"comparisons":comparisons,"game":game,"plans":plans,"fiber_case":fiber_case},ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("STUDY_ACCEPTANCE",json.dumps(summary),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("stockfish","nnue","output"):p.add_argument("--"+k,required=True)
    asyncio.run(asyncio.wait_for(run(p.parse_args()),300))
