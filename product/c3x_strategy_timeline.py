"""R87/P25: replay-grounded temporal consequences of one or more candidate moves."""
from __future__ import annotations
import chess
from c3x_strategy_narrative import balance,NAMES

SCHEMA="c3x-strategy-timeline-v1"
LABELS={"material":"기물값 변화","passed_pawns":"통과폰","pins":"절대 핀","open_rooks":"열린 파일의 룩"}
def require(ok,msg):
    if not ok:raise ValueError(msg)

def passed(board,color):
    enemies=board.pieces(chess.PAWN,not color)
    return sorted(chess.square_name(s) for s in board.pieces(chess.PAWN,color)
                  if not any(abs(chess.square_file(t)-chess.square_file(s))<=1
                             and (chess.square_rank(t)-chess.square_rank(s))*(1 if color else -1)>0 for t in enemies))

def snapshot(board,color):
    def pin(c):
        return sorted(chess.square_name(s)+":"+board.piece_at(s).symbol() for s in board.piece_map()
                      if board.color_at(s)==c and board.piece_type_at(s)!=chess.KING and board.is_pinned(c,s))
    def rooks(c):
        pawns=board.pieces(chess.PAWN,chess.WHITE)|board.pieces(chess.PAWN,chess.BLACK)
        return sorted(chess.square_name(s) for s in board.pieces(chess.ROOK,c)
                      if not any(chess.square_file(t)==chess.square_file(s) for t in pawns))
    return {"material":balance(board,color),"passed_pawns":[passed(board,color),passed(board,not color)],
            "pins":[pin(color),pin(not color)],"open_rooks":[rooks(color),rooks(not color)]}

def replay(board,frames):
    b=board.copy(stack=True);color=b.turn;before=snapshot(b,color);states=[]
    for i,f in enumerate(frames,1):
        m=chess.Move.from_uci(f["uci"])
        require(not b.is_game_over(claim_draw=False) and m in b.legal_moves and b.san(m)==f["san"],"TIMELINE_MOVE")
        victim=m.to_square+(-8 if b.turn else 8) if b.is_en_passant(m) else m.to_square
        cap=b.piece_at(victim) if b.is_capture(m) else None
        own=b.turn==color;b.push(m)
        require(b.fen(en_passant="fen")==f["fen"],"TIMELINE_FRAME")
        after=snapshot(b,color)
        changes=[{"concept":k,"before":before[k],"after":after[k]} for k in LABELS if before[k]!=after[k]]
        states.append({"ply":i,"uci":f["uci"],"san":f["san"],"actor":"own" if own else "opponent",
                       "fen":f["fen"],"fen4":b.fen().split()[:4],"state":after,"changes":changes,
                       "capture":None if cap is None else {"piece":NAMES[cap.piece_type],"square":chess.square_name(victim)},
                       "check":b.is_check(),"mate":b.is_checkmate()})
        before=after
    return states

def frames_from_uci(board,pv):
    b=board.copy(stack=True);out=[]
    for u in pv:
        m=chess.Move.from_uci(u);require(not b.is_game_over(claim_draw=False) and m in b.legal_moves,"TIMELINE_PV")
        san=b.san(m);b.push(m);out.append({"uci":u,"san":san,"fen":b.fen(en_passant="fen")})
    return out

def change_text(change):
    k,a,b=change["concept"],change["before"],change["after"]
    if k=="material":return f"착수자 기준 기물값 합 {a:+d} → {b:+d}"
    words=[]
    for j,side in enumerate(("우리 쪽","상대")):
        add=sorted(set(b[j])-set(a[j]));remove=sorted(set(a[j])-set(b[j]))
        def names(values):
            return ", ".join(v.split(":")[0]+"의 "+NAMES[chess.Piece.from_symbol(v.split(":")[1]).piece_type] if ":" in v else v for v in values)
        if add:words.append(f"{side} {names(add)}에 {LABELS[k]} 상태 추가")
        if remove:words.append(f"{side} {names(remove)}에서 {LABELS[k]} 상태 해소")
    return "; ".join(words)

def path_summary(states):
    # First observed event per concept, then latest differing state. No permanence claim.
    first={}
    for s in states:
        for c in s["changes"]:
            if c["concept"] not in first:first[c["concept"]]={"ply":s["ply"],"san":s["san"],"change":c,"text":change_text(c)}
    return {"plies":len(states),"first_changes":list(first.values()),"states":states}

def focus(board,branch):
    pv=replay(board,branch["pv"]);require(pv and pv[0]["san"]==branch["san"],"TIMELINE_ROOT")
    replies=[];seen=set()
    for frames in branch.get("replies",[]):
        r=replay(board,frames["frames"])
        require(len(r)>=2 and r[0]["uci"]==pv[0]["uci"] and r[1]["uci"] not in seen,"TIMELINE_REPLY")
        seen.add(r[1]["uci"]);replies.append({"reply":r[1]["san"],"continuation":[s["san"] for s in r[2:]],**path_summary(r)})
    total=branch.get("total")
    if total is not None:
        b=board.copy(stack=True);b.push_uci(pv[0]["uci"])
        require(total==(0 if b.is_game_over(claim_draw=False) else b.legal_moves.count()) and len(replies)<=total,"TIMELINE_COVERAGE")
    return {"uci":pv[0]["uci"],"san":pv[0]["san"],"main":path_summary(pv),"replies":replies,"total_replies":total}

def compare(a,b):
    x,y=a["main"]["states"],b["main"]["states"];n=min(len(x),len(y))
    require(n>0 and a["uci"]!=b["uci"],"TIMELINE_PAIR")
    differences=[]
    for k in LABELS:
        ix=[i for i in range(n) if x[i]["state"][k]!=y[i]["state"][k]]
        if not ix:continue
        last=ix[-1];suffix=None
        if last==n-1:
            j=last
            while j>0 and x[j-1]["state"][k]!=y[j-1]["state"][k]:j-=1
            suffix=j+1
        first=ix[0];late=next((i+1 for i in ix if i>=1),None)
        differences.append({"concept":k,"first_ply":first+1,"first_later_ply":late,"last_ply":last+1,
                            "unequal_suffix_from":suffix,"end_equal":last!=n-1,
                            "first_values":[x[first]["state"][k],y[first]["state"][k]],
                            "first_moves":[x[first]["san"],y[first]["san"]]})
    return {"common_plies":n,"differences":differences,
            "fen4_reconvergence_plies":[i+1 for i in range(1,n) if x[i]["fen4"]==y[i]["fen4"]],
            "full_fen_equal_plies":[i+1 for i in range(1,n) if x[i]["fen"]==y[i]["fen"]]}

def build(board,branches):
    require(1<=len(branches)<=2,"TIMELINE_BRANCH_COUNT")
    roots=[focus(board,b) for b in branches]
    return {"schema":SCHEMA,"fen":board.fen(en_passant="fen"),"origin_fen":board.root().fen(en_passant="fen"),"history_uci":[m.uci() for m in board.move_stack],
            "roots":roots,"comparison":compare(*roots) if len(roots)==2 else None,
            "scope":"관측된 수순의 규칙상 변화; 전략적 가치·선호 원인·강제 결과 미확정"}

def markdown(packet):
    out=["## 추천수의 의미와 시간적 변화",""]
    for r in packet["roots"]:
        out.extend(["### "+r["san"],""])
        if not r["main"]["first_changes"]:out.append("추적한 네 개 개념의 변화가 관측되지 않았다. 다른 전략적 이유는 미확정이다.")
        for c in r["main"]["first_changes"]:out.append(f"- {c['ply']}반수째 {c['san']}: {c['text']}")
        for x in r["replies"]:
            out.append(f"- 상대 {x['reply']}에 대한 관측 수순: "+(" ".join(x["continuation"]) or "후속 수 미관측"))
        out.append("")
    c=packet["comparison"]
    if c:
        out.append(f"공통 관측 범위 {c['common_plies']}반수.")
        for d in c["differences"]:
            end="끝에서 같아짐" if d["end_equal"] else f"{d['unequal_suffix_from']}반수째부터 관측 끝까지 다름"
            out.append(f"- {LABELS[d['concept']]}: 첫 차이 {d['first_ply']}반수째, {end}.")
        if c["fen4_reconvergence_plies"]:out.append("기물 배치와 FEN4 상태 수렴: "+", ".join(map(str,c["fen4_reconvergence_plies"]))+"반수째. 대국 이력이 동일하다는 뜻은 아니다.")
    out.extend(["",packet["scope"]+". 기물값은 단순 합이며 엔진 평가점수가 아니다."])
    return "\n".join(out)
