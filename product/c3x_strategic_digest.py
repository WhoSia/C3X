"""Replay-derived strategic digest for the default assistant and MCP.
No extra engine work. Four-ply comparisons use equal parity and horizons.
A repeated observed effect is not a plan, value, or universal guarantee.
"""
import chess
from c3x_effect_trajectory import measure,trajectory,recurring_effects
from c3x_strategy_narrative import NAMES,center
from c3x_strategy_timeline import snapshot

HORIZON=4
METRICS={"material_balance":"기물값 균형","center_attacks":"중앙 공격 칸 수",
         "passed_pawns":"통과폰 수","absolute_pins":"절대 핀에 걸린 기물 수",
         "open_file_rooks":"열린 파일의 룩 수","nonpawn_destinations":"비폰 기물의 기하학적 활동 범위",
         "king_centrality":"킹의 중앙까지 거리"}

def metric_text(m):
    if "." not in m:return METRICS[m]
    side,key=m.split(".",1)
    return ("우리 쪽 " if side=="own" else "상대 ")+METRICS[key]

def immediate(board,u):
    m=chess.Move.from_uci(u)
    if m not in board.legal_moves:raise ValueError("DIGEST_MOVE")
    color=board.turn;before=snapshot(board,color);old=center(board,color)
    piece=board.piece_at(m.from_square);castle=board.is_castling(m)
    victim_square=m.to_square+(-8 if color else 8) if board.is_en_passant(m) else m.to_square
    victim=board.piece_at(victim_square) if board.is_capture(m) else None
    child=board.copy(stack=True);child.push(m)
    after=snapshot(child,color);new=center(child,color)
    return {"piece":NAMES[piece.piece_type],"from":chess.square_name(m.from_square),"to":chess.square_name(m.to_square),
            "castling":castle,"promotion":None if m.promotion is None else NAMES[m.promotion],
            "capture":None if victim is None else {"piece":NAMES[victim.piece_type],"square":chess.square_name(victim_square)},
            "check":child.is_check(),"outcome":None if child.outcome(claim_draw=False) is None else child.outcome(claim_draw=False).result(),
            "center_added":sorted(new-old),"center_removed":sorted(old-new),
            "new_opponent_pins":sorted(set(after["pins"][1])-set(before["pins"][1])),
            "released_own_pins":sorted(set(before["pins"][0])-set(after["pins"][0])),
            "material_delta":after["material"]-before["material"]}

def digest_candidate(board,c):
    u=c["uci"]
    rows=[];paths=[]
    for r in c["replies"]:
        seq=r["line"]["uci"]
        if seq[:2]!=[u,r["reply_uci"]]:raise ValueError("DIGEST_REPLY_SCOPE")
        t=trajectory(board,seq,HORIZON)
        paths.append({"reply":r["reply_uci"],"trajectory":t})
        rows.append({"reply_uci":r["reply_uci"],"reply":r["reply"],
                     "continuation":r["line"]["san"][2:HORIZON],
                     "observed_plies":min(len(seq),HORIZON),"complete":t["complete"],
                     "endpoint_material_delta":r["line"]["material_delta"][HORIZON-1] if t["complete"] else None})
    recurring=recurring_effects(paths)
    if c["main"]["uci"][:1]!=[u]:raise ValueError("DIGEST_MAIN_SCOPE")
    main=trajectory(board,c["main"]["uci"],HORIZON)
    # Retain all recurrent observations. An explanation can prioritize them,
    # but must not silently discard opposing sampled effects.
    return {"schema":"c3x-strategic-digest-v1","horizon":HORIZON,"immediate":immediate(board,u),
            "sampled_replies":len(rows),"legal_replies":c["legal_replies"],
            "complete_replies":recurring["complete"],"recurrent_effects":recurring["recurring"],
            "reply_plans":rows,"main_complete":main["complete"],
            "main_endpoint":main["checkpoints"][-1]["values"] if main["complete"] else None,
            "scope":"observed selected PVs only; geometric measures not legality or value; no causal or learner certification"}

def immediate_text(d):
    x=d["immediate"]
    if x["castling"]:parts=["캐슬링으로 킹과 룩을 이동"]
    else:parts=[x["piece"]+"을(를) "+x["to"]+"에 배치"]
    if x["promotion"]:parts.append(x["promotion"]+"으로 승격")
    if x["capture"]:parts.append(x["capture"]["square"]+"의 상대 "+x["capture"]["piece"]+" 포획")
    if x["check"]:parts.append("체크")
    if x["outcome"]:parts.append("대국 종료 "+x["outcome"])
    if x["center_added"]:parts.append("중앙 "+", ".join(x["center_added"])+"에 기하학적 공격 추가")
    if x["center_removed"]:parts.append("중앙 "+", ".join(x["center_removed"])+"의 기하학적 공격 소멸")
    if x["new_opponent_pins"]:parts.append("상대 "+", ".join(x["new_opponent_pins"])+"에 절대 핀 발생")
    if x["released_own_pins"]:parts.append("우리 "+", ".join(x["released_own_pins"])+"의 절대 핀 해소")
    return "; ".join(parts)+"."

def recurrence_text(d,limit=3):
    rows=sorted(d["recurrent_effects"],key=lambda r:(-r["support"],r["metric"],r["direction"]))
    return [f"{metric_text(r['metric'])} {'증가' if r['direction']>0 else '감소'}: "
            f"완전한 {d['horizon']}반수 응수 변형 {d['complete_replies']}개 중 {r['support']}개에서 "
            "마지막 두 짝수 반수 시점에 관측" for r in rows[:limit]]

def compare_digest(a,b):
    """Equal-horizon main-line fact differences, not a causal score explanation."""
    x,y=a["strategic_digest"],b["strategic_digest"]
    if x["horizon"]!=y["horizon"]:raise ValueError("DIGEST_HORIZON")
    if not x["main_complete"] or not y["main_complete"]:
        return {"status":"SHORT_LINE","horizon":x["horizon"],"differences":[]}
    diffs=[{"metric":m,"a":v,"b":y["main_endpoint"][m]} for m,v in x["main_endpoint"].items() if v!=y["main_endpoint"][m]]
    return {"status":"OBSERVED","horizon":x["horizon"],"differences":diffs}
