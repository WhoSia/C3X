"""Offline human-candidate contrast: evidence for chess consequences, not neural attribution."""
from __future__ import annotations
import math
import chess
from c3x_strategy_narrative import NAMES

def need(ok,msg):
    if not ok:raise ValueError(msg)

def full_policy(board,items):
    """Do not normalize away missing mass or treat omitted legal moves as zero."""
    legal={m.uci() for m in board.legal_moves}
    pairs=[(x["move"].uci(),float(x["policy"])) for x in items]
    p=dict(pairs)
    need(len(p)==len(pairs) and set(p)==legal,"FULL_LEGAL_POLICY_REQUIRED")
    need(all(math.isfinite(x) and 0<=x<=1 for x in p.values()) and abs(sum(p.values())-1)<=1e-5,"POLICY_MASS")
    return dict(sorted(p.items(),key=lambda x:(-x[1],x[0])))

def select_alternative(policy,engine_move):
    need(engine_move in policy and len(policy)>=2,"candidate scope")
    return next(u for u in policy if u!=engine_move)

def facts(board,uci):
    b=board.copy(stack=True);m=chess.Move.from_uci(uci)
    need(m in b.legal_moves,"illegal conditional move")
    piece=b.piece_at(m.from_square);san=b.san(m)
    captured=b.piece_at(m.to_square)
    if b.is_en_passant(m):captured=chess.Piece(chess.PAWN,not b.turn)
    b.push(m)
    attacked=sorted(chess.square_name(s) for s in b.attacks(m.to_square))
    return {"uci":uci,"san":san,"piece":piece.symbol(),"capture":captured.symbol() if captured else None,
            "check":b.is_check(),"attacks":attacked,"after_fen":b.fen()}

def line_facts(board,pv):
    b=board.copy(stack=True);out=[]
    for u in pv[:6]:
        need(not b.is_game_over(claim_draw=False),"PV beyond terminal")
        f=facts(b,u);out.append(f);b.push_uci(u)
    return out

def exact_cp(score):
    return score["cp"] if score["kind"]=="CP" and score["bound"]=="none" and type(score["cp"]) is int else None

def preference(a,b):
    need(set(a)==set(b) and bool(a),"budget mismatch")
    gaps={}
    for k in a:
        x,y=exact_cp(a[k]),exact_cp(b[k]);gaps[k]=None if x is None or y is None else x-y
    g=list(gaps.values())
    status="UNRESOLVED"
    if all(x is not None for x in g):
        status="ENGINE_CANDIDATE_AHEAD" if all(x>0 for x in g) else "HUMAN_CANDIDATE_AHEAD" if all(x<0 for x in g) else "TIED" if all(x==0 for x in g) else "MIXED_OR_TIED"
    return {"status":status,"gaps_cp":gaps}

def contrast(board,engine,human,policies,measurements):
    need(engine!=human and set(measurements)=={engine,human},"pair scope")
    a,b=facts(board,engine),facts(board,human)
    shared=set(a["attacks"])&set(b["attacks"])
    relation={"engine_only_attacked_squares":sorted(set(a["attacks"])-shared),
              "human_only_attacked_squares":sorted(set(b["attacks"])-shared),
              "shared_attacked_squares":sorted(shared)}
    p=preference(measurements[engine],measurements[human])
    bands={}
    for band,dist in policies.items():
        need(set(dist)=={m.uci() for m in board.legal_moves},"policy legal coverage")
        bands[band]={"top1":next(iter(dist)),"engine_probability":dist[engine],
                     "human_probability":dist[human],"pair_mass":dist[engine]+dist[human],
                     "engine_rank":list(dist).index(engine)+1,"human_rank":list(dist).index(human)+1}
    lines={}
    for u in (engine,human):
        lines[u]={}
        for budget,score in measurements[u].items():
            pv=score["pv_uci"];need(pv and pv[0]==u,"PV candidate binding")
            lines[u][budget]=line_facts(board,pv)
    return {"engine":a,"human":b,"policy":bands,"preference":p,"conditional_lines":lines,
            "geometric_difference":relation,"reason_status":"HOLD_DISCRIMINATING_CONSEQUENCE_NOT_ESTABLISHED"}

def render_ko(packet):
    a,b=packet["engine"],packet["human"];h=packet["policy"]["1800"];p=packet["preference"]
    parts=[f"Maia 1800 조건에서 {b['san']}의 예측 선택 확률은 {100*h['human_probability']:.1f}%, {a['san']}는 {100*h['engine_probability']:.1f}%이다. 실제 사람의 사고 이유를 관측한 것은 아니다."]
    gaps=", ".join(f"{k}노드: {v:+d}cp" if v is not None else f"{k}노드: 미확정" for k,v in p["gaps_cp"].items())
    parts.append(f"두 후보의 강제 탐색 점수 차이({a['san']}−{b['san']}): {gaps}.")
    if p["status"]=="ENGINE_CANDIDATE_AHEAD":parts.append("두 측정 예산에서 엔진 후보가 앞섰다. 유일한 최선수라는 뜻은 아니다.")
    elif p["status"]=="HUMAN_CANDIDATE_AHEAD":parts.append("두 강제 탐색에서는 오히려 인간 후보가 앞섰다.")
    else:parts.append("이 측정으로 일관된 선호를 확정하지 않는다.")
    g=packet["geometric_difference"]
    for f,key in ((a,"engine_only_attacked_squares"),(b,"human_only_attacked_squares")):
        if g[key]:parts.append(f"{f['san']} 직후 이동 기물만 비교하면 "+", ".join(g[key])+" 칸에만 추가 기하학적 공격선이 생긴다(안전한 포획이나 가치 입증은 아님).")
        lines=packet["conditional_lines"][f["uci"]]
        seq=lines[max(lines,key=int)]
        parts.append(f"{f['san']}의 관측된 조건부 수순: "+" ".join(x["san"] for x in seq)+".")
    parts.append("이 차이가 점수 우위의 결정적 이유인지는 아직 입증하지 못했다.")
    return "\n".join(parts)

def illegal_reason(b,m):
    p=b.piece_at(m.from_square)
    if p is None or p.color!=b.turn:return "출발 칸에 상대의 이동 가능한 기물이 없다."
    q=b.piece_at(m.to_square)
    if q is not None and q.color==b.turn:return "도착 칸에 상대 자신의 기물이 있다."
    if b.is_pseudo_legal(m):
        color=b.turn;after=b.copy(stack=True);after.push(m);king=after.king(color)
        attackers=sorted(after.attackers(not color,king)) if king is not None else []
        if attackers:
            labels=", ".join(chess.square_name(s)+"의 "+NAMES[after.piece_at(s).piece_type] for s in attackers)
            return f"{chess.square_name(m.from_square)}의 {NAMES[p.piece_type]}을 {chess.square_name(m.to_square)}로 옮기면 {labels}이(가) {chess.square_name(king)}의 킹을 공격하므로 불가능하다."
        return "이 수를 두면 이동하는 쪽의 킹이 공격받는다."
    return "이 기물의 현재 이동 규칙과 경로에서 합법적이지 않다."
