"""Practical plan witnesses from a standalone recommendation.
Only replay-observed continuations; repeated moves are not guaranteed plans.
"""
import chess
from c3x_strategy_narrative import NAMES

def need(ok,msg):
    if not ok:raise ValueError(msg)

def trace(board,uci):
    b=board.copy(stack=True);rows=[]
    for i,u in enumerate(uci,1):
        m=chess.Move.from_uci(u)
        need(not b.is_game_over(claim_draw=False) and m in b.legal_moves,"R88B_REPLAY")
        actor=b.turn;san=b.san(m);piece=b.piece_at(m.from_square)
        prior=set(b.attacks(m.from_square));castle=b.is_castling(m)
        b.push(m)
        # New geometric attacks by the moved piece on occupied enemy squares.
        targets=[]
        if not castle and b.piece_at(m.to_square):
            for s in sorted(set(b.attacks(m.to_square))-prior):
                p=b.piece_at(s)
                if p and p.color!=actor and p.piece_type!=chess.KING:
                    targets.append({"square":chess.square_name(s),"piece":NAMES[p.piece_type],
                                    "next_reply_moves_target":False})
        rows.append({"ply":i,"uci":u,"san":san,"actor":"own" if actor==board.turn else "opponent",
                     "mover":NAMES[piece.piece_type],"targets":targets})
        if i>1:
            for t in rows[-2]["targets"]:
                t["next_reply_moves_target"]=chess.square_name(m.from_square)==t["square"]
    return rows

def compile_plan(board,packet):
    rec=packet["recommendation"];root=rec["uci"]
    main=trace(board,rec["pv"]);need(main[0]["uci"]==root,"R88B_ROOT")
    paths=[trace(board,p["trace"]) for p in packet["paths"]]
    need(paths and all(p and p[0]["uci"]==root for p in paths),"R88B_PATH_ROOT")
    by_reply={}
    for p in paths:
        if len(p)>=2:by_reply.setdefault(p[1]["uci"],[]).append(p)
    root_coverage=next((x for x in packet["coverage"] if x["trace"]==[root]),None)
    if root_coverage is not None:
        need(set(by_reply)==set(root_coverage["replies"]),"R88B_REPLY_SCOPE")
    if len(main)>=2:
        pv_first_reply=main[1]["uci"];included=pv_first_reply in by_reply
    else:pv_first_reply=None;included=None
    repeated=None
    own_steps=[p[2] for p in paths if len(p)>=3]
    if len(by_reply)>=2 and len(own_steps)==len(paths) and len({x["uci"] for x in own_steps})==1:
        move=own_steps[0]
        keys=lambda x:{(t["square"],t["piece"]) for t in x["targets"]}
        shared=sorted(set.intersection(*(keys(x) for x in own_steps)))
        target_witness=[]
        for square,piece in shared:
            occurrences=[next(t for t in s["targets"] if t["square"]==square and t["piece"]==piece) for s in own_steps]
            target_witness.append({"square":square,"piece":piece,
                                   "next_reply_moves_target_count":sum(t["next_reply_moves_target"] for t in occurrences)})
        later=[x["ply"] for x in main[2:] if x["actor"]=="own" and x["uci"]==move["uci"]]
        repeated={"uci":move["uci"],"san":move["san"],"ply":3,"sampled_first_replies":len(by_reply),"paths":len(paths),
                  "main_pv_occurrences":later,"new_attacks_in_all_paths":target_witness,
                  "first_reply_san":[p[0][1]["san"] for p in by_reply.values()]}
    return {"root":rec["san"],"root_uci":root,"main":main,"paths":paths,"repeated_own_action":repeated,
            "pv_first_reply":pv_first_reply,"pv_first_reply_in_sample":included,
            "legal_first_replies":root_coverage["legal"] if root_coverage else 0,
            "sampled_first_replies":len(by_reply),
            "scope":"관측한 응수와 수순에서 확인한 계획 후보. 전체 응수에 대한 강제성이나 추천의 유일한 원인은 아니다."}

def render_ko(p):
    out=[f"{p['root']} 이후 엔진이 살핀 응수별 전개를 확인한다."]
    r=p["repeated_own_action"]
    if r:
        out.append(f"상대가 {' 또는 '.join(r['first_reply_san'])}로 대응한 관측 분기에서 모두 {r['san']}가 후속 수로 등장한다.")
        for t in r["new_attacks_in_all_paths"]:
            out.append(f"{r['san']} 직후 이동 기물이 {t['square']}에 있는 상대 {t['piece']}에 새로운 공격선을 만든다. 관측 경로 {r['paths']}개 중 {t['next_reply_moves_target_count']}개에서 상대는 바로 그 기물을 움직였다.")
        if r["main_pv_occurrences"]:
            out.append("별도의 주 변형에서도 같은 착수가 "+", ".join(map(str,r["main_pv_occurrences"]))+"반수째 등장한다.")
    else:out.append("조사한 응수에 공통인 바로 다음 우리 수는 확인되지 않았다. 분기별 계획을 따로 본다.")
    out.append(f"직후 합법 응수 {p['legal_first_replies']}개 중 {p['sampled_first_replies']}개를 별도로 확장했다.")
    if p["pv_first_reply_in_sample"] is False:out.append("주 변형의 첫 상대 응수는 이 별도 표본에 포함되지 않았다.")
    out.append(p["scope"])
    return "\n".join(out)
