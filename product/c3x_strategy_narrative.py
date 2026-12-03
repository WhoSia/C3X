"""P9: deterministic contrastive narrative from legally replayed finite lines.

Every claim is bound to a candidate and an explicit replay horizon. No language
model, inference of player intentions, safe-capture theorem, or causal claim.
"""
from __future__ import annotations
import chess

SCHEMA = "c3x-p9-strategy-narrative-v1"
VALUES = {chess.PAWN:100,chess.KNIGHT:300,chess.BISHOP:300,chess.ROOK:500,chess.QUEEN:900}
NAMES = {chess.PAWN:"폰",chess.KNIGHT:"나이트",chess.BISHOP:"비숍",chess.ROOK:"룩",chess.QUEEN:"퀸",chess.KING:"킹"}
CENTER = (chess.D4,chess.E4,chess.D5,chess.E5)


def balance(board, color):
    return sum(v*(len(board.pieces(p,color))-len(board.pieces(p,not color))) for p,v in VALUES.items())


def center(board, color):
    # Geometric attacks (including pinned pieces), not legal capture or safety.
    return {chess.square_name(s) for s in CENTER if board.attackers(color,s)}


def replay(board, frames):
    b=board.copy(stack=True)
    color=board.turn
    initial=balance(board,color)
    events=[]
    for i,frame in enumerate(frames,1):
        m=chess.Move.from_uci(frame["uci"])
        if b.is_game_over(claim_draw=False) or m not in b.legal_moves or b.san(m)!=frame["san"]:
            raise ValueError("P9_REPLAY_MOVE_MISMATCH")
        actor=b.turn
        victim_square=m.to_square
        if b.is_en_passant(m):
            victim_square += -8 if actor else 8
        victim=b.piece_at(victim_square) if b.is_capture(m) else None
        mover=b.piece_at(m.from_square)
        before=balance(b,color)
        castling=b.is_castling(m)
        b.push(m)
        if b.fen(en_passant="fen")!=frame["fen"]:
            raise ValueError("P9_REPLAY_FRAME_MISMATCH")
        after=balance(b,color)
        events.append({"ply":i,"san":frame["san"],"uci":frame["uci"],
                       "actor":"own" if actor==color else "opponent",
                       "mover":NAMES[mover.piece_type],
                       "capture":None if victim is None else NAMES[victim.piece_type],
                       "capture_square":None if victim is None else chess.square_name(victim_square),
                       "castling":castling,"check":b.is_check(),"mate":b.is_checkmate(),
                       "material_change_cp":after-before,"material_from_root_cp":after-initial,
                       "center":sorted(center(b,color))})
    return events


def delta_text(cp):
    return f"{cp:+d}cp" if cp else "0cp"


def late_material_witness(roots, horizon):
    """First later difference at an equal observed ply, preserving final common endpoint."""
    common=min(len(r["pv"]) for r in roots)
    for i in range(horizon,common):
        vals=[r["pv"][i]["material_from_root_cp"] for r in roots]
        if vals[0]!=vals[1]:
            return {"ply":i+1,"material_cp":vals,"moves":[r["pv"][i]["san"] for r in roots],
                    "common_end_ply":common,"common_end_material_cp":[r["pv"][common-1]["material_from_root_cp"] for r in roots]}
    return None


def narrative(board, branches, *, deepest_gap_cp=None):
    if len(branches)!=2:
        raise ValueError("P9_TWO_BRANCHES_REQUIRED")
    roots=[]
    for branch in branches:
        pv=replay(board,branch["pv"])
        if not pv or pv[0]["san"]!=branch["san"]:
            raise ValueError("P9_ROOT_PV_MISMATCH")
        replies=[]
        seen=set()
        for line in branch["replies"]:
            trace=replay(board,line["frames"])
            if len(trace) not in (2,3) or trace[0]["uci"]!=pv[0]["uci"] or trace[1]["uci"] in seen:
                raise ValueError("P9_REPLY_SCOPE_MISMATCH")
            seen.add(trace[1]["uci"])
            last=trace[-1]
            loss=[e for e in trace[1:] if e["actor"]=="opponent" and e["capture"]]
            words=f"{trace[0]['san']} 다음 {trace[1]['san']}"
            if len(trace)==3:
                words+=f"에 {last['san']}로 대응하는 예시가 있다."
            else:
                words+="까지의 응수 예시가 있다."
            if loss:
                e=loss[0]
                words+=f" 이 수순에서 상대가 {e['capture_square']}의 우리 {e['capture']}을(를) 잡는다."
            if last["mate"]:
                words+=" 마지막 수에서 체크메이트가 실제로 성립한다."
            words+=f" 여기까지의 원래 착수자 기준 기물값 변화는 {delta_text(last['material_from_root_cp'])}이다."
            replies.append({"trace":trace,"text":words,"material_from_root_cp":last["material_from_root_cp"]})
        if branch["sampled"]!=len(replies) or not 0<=branch["sampled"]<=branch["total"]:
            raise ValueError("P9_REPLY_COUNT_MISMATCH")
        first=pv[0]
        immediate=[]
        if first["castling"]:
            immediate.append("캐슬링으로 킹과 룩을 함께 옮긴다")
        else:
            immediate.append(f"{first['mover']}을(를) {chess.square_name(chess.Move.from_uci(first['uci']).to_square)}에 둔다")
        if first["capture"]:
            immediate.append(f"{first['capture_square']}의 상대 {first['capture']}을(를) 잡는다")
        if first["mate"]:
            immediate.append("체크메이트로 대국을 끝낸다")
        elif first["check"]:
            immediate.append("체크를 건다")
        old=center(board,board.turn);new=set(first["center"])
        added=sorted(new-old);removed=sorted(old-new)
        if added:
            immediate.append("중앙 4칸 중 "+", ".join(added)+"에 대한 공격 그래프상 제어가 추가된다")
        if removed:
            immediate.append("중앙 4칸 중 "+", ".join(removed)+"에 대한 공격 그래프상 제어가 사라진다")
        roots.append({"uci":first["uci"],"san":first["san"],"immediate":first,
                      "immediate_text":first["san"]+"는 "+"; ".join(immediate)+".",
                      "pv":pv,"replies":replies,"sampled":branch["sampled"],"total":branch["total"]})
    if roots[0]["uci"]==roots[1]["uci"]:
        raise ValueError("P9_IDENTICAL_ROOTS")
    # Equal replay horizon for comparison. Endpoints are not expected value.
    horizon=min(6,len(roots[0]["pv"]),len(roots[1]["pv"]))
    endpoints=[r["pv"][horizon-1] for r in roots]
    a,b=roots
    ma,mb=[x["material_from_root_cp"] for x in endpoints]
    if ma!=mb:
        comparison=f"같은 {horizon}반수의 주 변형에서 {a['san']}의 기물값 변화는 {delta_text(ma)}, {b['san']}는 {delta_text(mb)}이다. 기물값 차이는 위치적 보상이나 강제 결과를 뜻하지 않는다."
    else:
        comparison=f"같은 {horizon}반수의 주 변형에서 두 후보의 기물값 변화는 모두 {delta_text(ma)}이다. 이 물질 비교만으로 우열을 설명할 수 없다."
    # Keep the original six-ply endpoint, and expose an exact later witness separately.
    late=late_material_witness(roots,horizon) if ma==mb else None
    late_highlight=False
    if late:
        i=late["ply"];x,y=late["material_cp"];u,v=late["moves"]
        end=late["common_end_ply"];ex,ey=late["common_end_material_cp"]
        late["text"]=f"공통 PV의 {i}반수째 {a['san']} 변형의 {u}, {b['san']} 변형의 {v} 이후 기물값 변화가 각각 {delta_text(x)}, {delta_text(y)}로 달라진다. 공통 관측 끝({end}반수)은 각각 {delta_text(ex)}, {delta_text(ey)}이다. 이 차이는 관측된 변형에 한정되며 선호의 원인을 증명하지 않는다."
        # Use the existing P8 100cp large-gap triage as a presentation heuristic.
        # Small gaps still retain the factual late witness in the detail packet.
        late_highlight=type(deepest_gap_cp) is int and abs(deepest_gap_cp)>=100
        if late_highlight:
            comparison+=" "+late["text"]
    # A concrete material witness belongs to its own branch and horizon.
    # Mention the actual captures, including later recaptures, instead of
    # classifying the initial move as a blunder/sacrifice from material alone.
    for root in roots:
        sequence=root["pv"][:horizon]
        captures=[e for e in sequence if e["capture"] is not None]
        if captures:
            parts=[]
            for e in captures:
                subject="우리 쪽" if e["actor"]=="own" else "상대"
                parts.append(f"{e['san']}에서 {subject}이 {e['capture_square']}의 {e['capture']}을(를) 잡는다")
            root["pv_material_text"]="주 변형의 비교 구간: "+"; ".join(parts)+"."
        else:
            root["pv_material_text"]="주 변형의 비교 구간에서는 실제 포획이 없다."
        if sequence[-1]["mate"]:
            root["pv_material_text"]+=" 이 구간 마지막 수는 체크메이트다."
    if a["total"]!=b["total"]:
        comparison+=f" 직후 합법 응수는 각각 {a['total']}개와 {b['total']}개로 다르지만, 개수 자체가 우열의 근거는 아니다."
    return {"schema":SCHEMA,"roots":roots,"comparison":comparison,"equal_horizon_plies":horizon,
            "endpoint_material_cp":[ma,mb],"late_material":late,"late_material_highlighted":late_highlight,
            "late_material_display_gap_cp":deepest_gap_cp,"scope":"selected finite engine lines and exact rule facts",
            "not_forced_outcome":True,"not_engine_causality":True,"not_learner_validated":True}


def markdown(report):
    out=["## 전략 해설 — 수순으로 확인하는 차이","",report["comparison"],""]
    if report.get("late_material") and not report.get("late_material_highlighted"):
        out.extend(["세부 관측 (우열 설명으로 채택하지 않음)",report["late_material"]["text"],""])
    for root in report["roots"]:
        out.extend([f"### {root['san']}",root["immediate_text"],root["pv_material_text"],"",
                    f"전체 합법 응수 {root['total']}개 중 {root['sampled']}개 예시:"])
        for line in root["replies"]:
            out.append("- "+line["text"])
        out.append("")
    out.append("기물값은 P=100, N/B=300, R=500, Q=900의 단순 합이다. 중앙 제어는 기하학적 공격 그래프이며 합법 포획이나 안전을 보장하지 않는다. 제시한 수순은 유한 탐색의 예시다.")
    return "\n".join(out)
