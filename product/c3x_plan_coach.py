"""P10: bounded history-aware plan comparison for post-game review.

The same engine selects both sides of a two-layer tree. Goal observations
are descriptive, not optimized goal costs, independent values or intentions.
"""
from __future__ import annotations
import chess
from c3x_recursive_strategy import tree_for_root
from c3x_game_review import line_frames
from c3x_strategy_narrative import replay, balance, center
from c3x_reply_bounds import first_reply_bounds, compare_bounds
from c3x_goal_certificate import GOALS, measures, observed_goals, sampled_certificates
from c3x_comparison_identity import ComparisonIdentity, EvidenceReceipt

SCHEMA="c3x-p10-plan-coach-v1"
LABELS={"central":"중앙 공격 범위 확대","material":"기물값 유지 또는 증가","mobility":"마이너피스의 기하학적 활동 범위 확대"}

def verify_root(board,root):
    move=chess.Move.from_uci(root["root_uci"])
    if move not in board.legal_moves or board.san(move)!=root["root_san"]:
        raise ValueError("P10_ROOT_IDENTITY")
    b=board.copy(stack=True);b.push(move)
    color=board.turn
    first_count=b.legal_moves.count() if not b.is_game_over(claim_draw=False) else 0
    first=[];all_paths=[];seen=set()
    for node in root["tree"]:
        if node["terminal"]:
            if not b.is_game_over(claim_draw=False) or node["trace_uci"]!=[move.uci()]:
                raise ValueError("P10_BAD_TERMINAL_ROOT")
            all_paths.append({"trace_uci":[move.uci()],"frames":line_frames(board,[move.uci()]),"terminal":b.result(claim_draw=False),"goals":None})
            continue
        v=node["opponent_move"]["action_uci"]
        if v in seen:raise ValueError("P10_DUPLICATE_FIRST_REPLY")
        seen.add(v)
        after_reply=b.copy(stack=True);after_reply.push_uci(v)
        if b.san(chess.Move.from_uci(v))!=node["opponent_move"]["action_san"]:raise ValueError("P10_REPLY_IDENTITY")
        base=measures(after_reply,color)
        branch_paths=[]
        # Collect leaf paths from actual second layer, not from arbitrary client text.
        children=node["next_opponent_replies"] or [node]
        for leaf in children:
            trace=leaf["trace_uci"]
            if trace[:2]!=[move.uci(),v] or trace[:len(node["trace_uci"])]!=node["trace_uci"] or len(trace)>5:raise ValueError("P10_PATH_IDENTITY")
            frames=line_frames(board,trace);events=replay(board,frames)
            end=board.copy(stack=True)
            for u in trace:end.push_uci(u)
            terminal=end.result(claim_draw=False) if end.is_game_over(claim_draw=False) else None
            # Only compare full five-ply nonterminal continuations; early terminal is a separate result.
            goals=observed_goals(base,measures(end,color)) if len(trace)==5 and terminal is None else None
            path={"trace_uci":trace,"frames":frames,"terminal":terminal,"goals":goals,
                  "material_delta_cp":balance(end,color)-balance(board,color),
                  "captures":[e for e in events if e["capture"]]}
            branch_paths.append(path);all_paths.append(path)
        second_board=after_reply.copy(stack=True)
        own=node["own_best_move_or_null"]
        if own is not None:second_board.push_uci(own["action_uci"])
        second_total=0 if second_board.is_game_over(claim_draw=False) else second_board.legal_moves.count()
        second_sampled=sum(not child["terminal"] for child in node["next_opponent_replies"])
        if second_sampled>second_total:raise ValueError("P10_SECOND_COVERAGE")
        first.append({"reply_uci":v,"reply_san":node["opponent_move"]["action_san"],
                      "second_total":second_total,"second_sampled":second_sampled,"paths":branch_paths})
    expected=sorted(tuple(x["trace_uci"]) for x in root["leaf_paths"])
    actual=sorted(tuple(x["trace_uci"]) for x in all_paths)
    if actual!=expected or len(actual)!=len(set(actual)) or len(first)>first_count:
        raise ValueError("P10_LEAF_IDENTITY")
    comparable=[p for p in all_paths if p["goals"] is not None]
    counts={g:sum(g in p["goals"] for p in comparable) for g in GOALS}
    # A repeated outcome across the sampled branches is not an all-response guarantee.
    uniform=[g for g in GOALS if len(first)>=2 and len(comparable)==len(all_paths) and counts[g]==len(comparable)]
    return {"uci":move.uci(),"san":root["root_san"],"first_total":first_count,"first_sampled":len(first),
            "first_replies":first,"paths":all_paths,"comparable_paths":len(comparable),
            "terminal_paths":sum(p["terminal"] is not None for p in all_paths),
            "counts":counts,"repeated_in_samples":uniform,"source_work":root["source_work_estimate"]}

def answer_pack(roots):
    a,b=roots
    comparison=[]
    for g in GOALS:
        comparison.append({"goal":g,"label":LABELS[g],
                           "counts":[a["counts"][g],b["counts"][g]],
                           "denominators":[a["comparable_paths"],b["comparable_paths"]]})
    bounds = []
    for g in GOALS:
        ba, bb = (first_reply_bounds(r, g) for r in roots)
        bounds.append({"goal":g,"label":LABELS[g],"roots":[ba,bb],**compare_bounds(ba,bb)})
    def coverage(r):
        return f"{r['san']}: 첫 응수 {r['first_sampled']}/{r['first_total']}개, 전체 관측 경로 {len(r['paths'])}개, 동일 길이 비종료 경로 {r['comparable_paths']}개."
    def repeat(r):
        labels=[LABELS[g] for g in r["repeated_in_samples"]]
        return f"{r['san']}: "+(", ".join(labels)+"가 모든 비교 가능 표본 경로에 나타났다." if labels else "여러 첫 응수에 걸쳐 모든 표본에서 반복되는 목표를 확정하지 못했다.")
    return {"coverage":[coverage(r) for r in roots],"common_plan":[repeat(r) for r in roots],
            "comparison":comparison,
            "first_reply_bounds":bounds,
            "limitations":"첫 상대 응수 최대 2개, 다음 상대 응수 최대 2개, 원래 착수자의 후속 수는 엔진 선택 한 개씩이다. 5반수 비종료 경로만 목표 비교에 사용하며 조기 종료는 별도 표시한다. 목표는 첫 응수 직후 기준의 관측 결과이지 전략적 의도, 강제성, 확률 또는 목표 달성 비용이 아니다. 공격 범위와 활동 범위는 기하학적 지표이며 합법 포획, 기물 안전, 전략적 가치의 증명이 아니다."}

def produce(board, ua, ub, engine):
    if not isinstance(board,chess.Board) or not board.is_valid() or board.is_game_over(claim_draw=False):
        raise ValueError("P10_INVALID_BOARD")
    if ua==ub:raise ValueError("P10_IDENTICAL_PAIR")
    moves=[chess.Move.from_uci(u) for u in (ua,ub)]
    if any(m not in board.legal_moves for m in moves):raise ValueError("P10_ILLEGAL_PAIR")
    identity=ComparisonIdentity.from_board(board,ua,ub)
    roots=[verify_root(board,tree_for_root(board,m,engine,k=2,depth=8)) for m in moves]
    for root in roots:
        root["local_certificates"]=sampled_certificates(board,root)
    identity.check_plan_roots(roots)
    receipt=EvidenceReceipt(identity,"SAMPLED_PLAN","selected two-layer replies and local legal proofs")
    return {"evidence_receipt":receipt.payload(),"schema":SCHEMA,"fen":board.fen(en_passant="fen"),"history_ply_count":len(board.move_stack),
            "pair":[ua,ub],"roots":roots,"answers":answer_pack(roots),
            "all_replies_covered":False,"independent_referee":False,"human_utility_validated":False}
