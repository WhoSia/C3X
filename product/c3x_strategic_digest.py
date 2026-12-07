"""Replay-derived strategic digest for the default assistant and MCP.
No extra engine work. Four-ply comparisons use equal parity and horizons.
A repeated observed effect is not a plan, value, or universal guarantee.
"""
import chess
from c3x_effect_trajectory import measure,trajectory,recurring_effects
from c3x_strategy_narrative import NAMES,center
from c3x_strategy_timeline import snapshot
from c3x_ray_fibers import candidate_delta,contrast_projection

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
                     "endpoint_material_delta":r["line"]["material_delta"][HORIZON-1] if t["complete"] else None,
                     "endpoint":t["checkpoints"][-1]["values"] if t["complete"] else None})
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
            "ray_fibers":candidate_delta(board,u),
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
    def pin_names(rows):
        return ", ".join(sq+"의 "+NAMES[chess.Piece.from_symbol(piece).piece_type] for sq,piece in (v.split(":") for v in rows))
    if x["new_opponent_pins"]:parts.append("상대 "+pin_names(x["new_opponent_pins"])+"에 절대 핀 발생")
    if x["released_own_pins"]:parts.append("우리 "+pin_names(x["released_own_pins"])+"의 절대 핀 해소")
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

def observed_comparison(a,b):
    """Prefer comparable main PVs; otherwise select one observed complete
    reply line per candidate, without mixing scores or claiming a common reply.
    Selection by UCI is outcome-independent among the complete lines.
    """
    original=compare_digest(a,b)
    if original["status"]=="OBSERVED":
        return {**original,"source":"main_pv","witnesses":[a["main"]["san"][:HORIZON],b["main"]["san"][:HORIZON]]}
    selected=[]
    for c in (a,b):
        rows=sorted((r for r in c["strategic_digest"]["reply_plans"] if r["complete"]),key=lambda r:r["reply_uci"])
        if not rows:return {**original,"source":"unavailable","witnesses":[]}
        r=rows[0];selected.append((r["endpoint"],[c["san"],r["reply"],*r["continuation"]]))
    x,y=selected[0][0],selected[1][0]
    return {"status":"OBSERVED","horizon":HORIZON,"source":"distinct_sampled_reply_lines",
            "witnesses":[selected[0][1],selected[1][1]],
            "differences":[{"metric":m,"a":v,"b":y[m]} for m,v in x.items() if v!=y[m]]}

def comparison_text(d,limit=5):
    if d["status"]!="OBSERVED":return "같은 4반수 비교 자료가 부족합니다."
    label="같은 4반수 주 변형" if d["source"]=="main_pv" else "각 후보에서 따로 조사한 4반수 응수 변형 (상대 응수가 다를 수 있음)"
    lines=" / ".join(" ".join(s) for s in d["witnesses"])
    changes=", ".join(f"{metric_text(x['metric'])} {x['a']}/{x['b']}" for x in d["differences"][:limit]) or "측정한 지표의 끝값이 같음"
    return f"{label}: {lines}. 관측 차이: {changes}."

def concrete_plan_text(c):
    if c.get("shared_plans"):
        p=c["shared_plans"][0]
        return f"조사한 응수 모두에서 {p['san']}로 {p['square']}의 상대 {p['piece']}에 새 공격선이 생기는 수순이 관측됩니다. ("+", ".join(f"{r['reply']} 뒤 {r['ply']}반수째" for r in p["observed"])+")."
    if c.get("recurring_targets"):
        p=c["recurring_targets"][0]
        return f"여러 조사 변형에서 {p['square']}의 상대 {p['piece']}에 새 공격선이 관측됩니다. ("+", ".join(f"{r['reply']} 뒤 {r['san']}" for r in p["observed"])+")."
    return None

def microstructure_text(d,limit=2):
    labels={"absolute_pin":"절대 핀","relative_pin_geometry":"상대적 핀 형태",
            "royal_skewer_geometry":"킹을 앞에 둔 스큐어 형태",
            "relative_skewer_geometry":"상대적 스큐어 형태","equal_value_ray":"동일 기물값의 X-ray 관계"}
    out=[]
    for x in d.get("ray_fibers",{}).get("created",[])[:limit]:
        g=x["geometry"];p=x["legal"];label=labels[g["labels"][-1]]
        text=" → ".join(x["squares"])+"에 "+label+"가 새로 생깁니다."
        if p is not None:
            text+=f" 앞 기물의 의사합법 이동 {len(p['front_pseudo'])}개, 합법 이동 {len(p['front_legal'])}개."
            n=p["counts"].get("REAR_CAPTURE_LEGAL",0)
            if n:text+=f" 상대 합법 응수 {p['legal_replies']}개 중 {n}개 뒤에는 원래 뒤 기물을 합법적으로 포획할 수 있습니다."
        out.append(text+" 실제 이득이나 엔진 선택의 원인은 별도 검증이 필요합니다.")
    return out

def concept_comparison(a,b):
    x=a.get("strategic_digest",{}).get("ray_fibers")
    y=b.get("strategic_digest",{}).get("ray_fibers")
    if x is None or y is None:return {"rows":[],"scope":"unavailable"}
    return contrast_projection(x,y)

def concept_comparison_text(a,b,limit=2):
    labels={"absolute_pin":"절대 핀","relative_pin_geometry":"상대적 핀 형태",
            "royal_skewer_geometry":"킹을 앞에 둔 스큐어 형태",
            "relative_skewer_geometry":"상대적 스큐어 형태","equal_value_ray":"동일 기물값의 X-ray 관계"}
    out=[]
    for r in concept_comparison(a,b)["rows"]:
        if r["status"] not in ("DIFFERENT_SHAPE_MULTISET","SAME_SHAPES_DIFFERENT_CONTEXT") or r["label"] not in labels:continue
        sides=" / ".join(", ".join("→".join(x["squares"]) for x in r[k]) for k in ("a","b"))
        out.append(f"두 수 모두 {labels[r['label']]}를 만들지만 "+("세부 기하학적 구조" if r["status"]=="DIFFERENT_SHAPE_MULTISET" else "주변 관계와 합법 응수의 서명")+"가 다릅니다. "+sides+".")
    return out[:limit]
