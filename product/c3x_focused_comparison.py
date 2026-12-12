"""Explicit two-move study comparison using the same candidate analyzer.

No unrestricted recommendation, no claim about all other legal candidates.
Separate forced searches at equal requested nodes; depths may differ.
"""
import json
import chess
from c3x_request_contracts import assistant_request
from c3x_assistant import analyze_candidate,score_text
from c3x_reply_structure import from_board, narration
from c3x_strategic_digest import observed_comparison,comparison_text,concrete_plan_text,microstructure_text,concept_comparison,concept_comparison_text,immediate_text,recurrence_text

def comparison_request(raw):
    if not isinstance(raw,bytes) or len(raw)>4096:raise ValueError("COMPARE_REQUEST_SIZE")
    data=json.loads(raw.decode("utf-8"))
    required={"fen","candidate_a","candidate_b"}
    if not isinstance(data,dict) or not required<=set(data) or set(data)-(required|{"history","nodes"}):
        raise ValueError("COMPARE_FIELDS")
    req,b=assistant_request(json.dumps({k:v for k,v in data.items() if k in ("fen","history","nodes")}).encode())
    pair=[data[k] for k in ("candidate_a","candidate_b")]
    if any(not isinstance(u,str) or len(u) not in (4,5) or chess.Move.from_uci(u) not in b.legal_moves for u in pair) or pair[0]==pair[1]:
        raise ValueError("COMPARE_CANDIDATES")
    return req,b,pair

def compare_moves(board,pair,engine,nodes):
    if len(pair)!=2 or len(set(pair))!=2 or nodes not in (40000,120000) or any(chess.Move.from_uci(u) not in board.legal_moves for u in pair):
        raise ValueError("COMPARE_INPUT")
    candidates=[];calls=reported=0
    for u in pair:
        c,k,n=analyze_candidate(board,engine,u,["직접 비교"],nodes,8)
        candidates.append(c);calls+=k;reported+=n
    a,b=candidates
    diff=observed_comparison(a,b)
    first=[c['main']['uci'][1] if len(c['main']['uci'])>1 else None for c in candidates]
    reply_structure=from_board(board,pair,first)
    reply_display=narration(reply_structure)
    for c in candidates:
        for line in [c["main"]]+[r["line"] for r in c["replies"]]:line.pop("frames",None)
    scores=[c["score"] for c in candidates]
    # Equal depth is a conservative gate for numerical CP contrast.
    comparable=all(s["bound"]=="none" and s["mate"] is None and type(s["cp"]) is int and type(s["depth"]) is int for s in scores) and scores[0]["depth"]==scores[1]["depth"]
    out=[]
    for c in candidates:
        d=c["strategic_digest"]
        out.extend([f"{c['san']} (개별 강제 탐색 {score_text(c['score'])}): "+immediate_text(d),*recurrence_text(d)])
        out.extend(microstructure_text(d))
        plan=concrete_plan_text(c)
        if plan:out.append(plan)
        out.append("대표 수순: "+" ".join(c["main"]["san"])+".")
    out.extend(concept_comparison_text(a,b))
    out.append(comparison_text(diff))
    out.append("전체 합법 응수 구조 (탐색하지 않은 응수도 포함):\n" + reply_display['text'])
    if not comparable:out.append("평가 깊이 또는 점수 형식이 달라 정확한 CP 차이를 제시하지 않습니다.")
    out.append("두 후보의 표본 수순 비교이며, 모든 합법수의 순위나 엔진 선호의 원인을 증명하지 않습니다.")
    return {"schema":"c3x-focused-comparison-v1","fen":board.fen(en_passant="fen"),"candidates":candidates,
            "comparison":diff,"reply_structure":reply_structure,"reply_display":reply_display,"concept_comparison":concept_comparison(a,b),"gap_cp":scores[0]["cp"]-scores[1]["cp"] if comparable else None,
            "engine_calls":calls,"reported_nodes":reported,"requested_ceiling":4*nodes,
            "explanation":"\n".join(out),"scope":{"score_pov":"root_side_to_move","equal_requested_nodes":True,
            "independent_forced_searches":True,"all_legal_candidates_ranked":False,"sampled_replies_only":True,
            "causal_explanation_validated":False,"learner_transfer_validated":False}}
