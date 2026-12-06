"""R86B practical conditional response witnesses, no NNUE instrumentation."""
import argparse,hashlib,json,collections
from pathlib import Path
import chess,chess.engine
from c3x_038_r86a_human_contrast import ENGINE,MODEL,SOURCES,sha,observe
from c3x_human_contrast import need,facts,preference,exact_cp
PIECE_NAMES={chess.PAWN:"폰",chess.KNIGHT:"나이트",chess.BISHOP:"비숍",chess.ROOK:"룩",chess.QUEEN:"퀸",chess.KING:"킹"}
VALUES={chess.PAWN:1,chess.KNIGHT:3,chess.BISHOP:3,chess.ROOK:5,chess.QUEEN:9,chess.KING:0}
def material(b,color):
    return sum(VALUES[p.piece_type]*(1 if p.color==color else -1) for p in b.piece_map().values())
def replay(row):
    b=chess.Board()
    for u in row["history"]:
        m=chess.Move.from_uci(u);need(m in b.legal_moves,"history");b.push(m)
    need(b.fen()==row["fen"],"history FEN")
    return b
def illegal_reason(b,m):
    p=b.piece_at(m.from_square)
    if p is None or p.color!=b.turn:return "출발 칸에 상대의 이동 가능한 기물이 없다."
    q=b.piece_at(m.to_square)
    if q is not None and q.color==b.turn:return "도착 칸에 상대 자신의 기물이 있다."
    if b.is_pseudo_legal(m):
        color=b.turn;after=b.copy(stack=True);after.push(m);king=after.king(color)
        attackers=sorted(after.attackers(not color,king)) if king is not None else []
        if attackers:
            labels=", ".join(chess.square_name(s)+"의 "+PIECE_NAMES[after.piece_at(s).piece_type] for s in attackers)
            return f"{chess.square_name(m.from_square)}의 {PIECE_NAMES[p.piece_type]}을 {chess.square_name(m.to_square)}로 옮기면 {labels}이(가) {chess.square_name(king)}의 킹을 공격하므로 불가능하다."
        return "이 수를 두면 이동하는 쪽의 킹이 공격받는다."
    return "이 기물의 현재 이동 규칙과 경로에서 합법적이지 않다."
def score_at(e,b,color,n):
    if b.is_game_over(claim_draw=False):return {"kind":"TERMINAL","cp":None,"bound":"none","pv_uci":[],"actual_nodes":0,"result":b.result(claim_draw=False)}
    need(b.turn==color,"root mover perspective")
    return observe(e,b,n)
def continuation(b,pv,horizon,color):
    p=b.copy(stack=True);events=[]
    for u in pv[:horizon]:
        need(not p.is_game_over(claim_draw=False),"terminal PV")
        f=facts(p,u);m=chess.Move.from_uci(u)
        if f["capture"] or f["check"]:
            cap=PIECE_NAMES[chess.Piece.from_symbol(f["capture"]).piece_type] if f["capture"] else None
            events.append({"san":f["san"],"side":"mover" if p.turn==color else "opponent","captured":cap,"check":f["check"]})
        p.push(m)
    return {"events":events,"material_balance":material(p,color),"horizon":horizon}
def witness(e,b,pair,reply,root_status):
    m=chess.Move.from_uci(reply);branches=[]
    for u in pair:
        child=b.copy(stack=True);child.push_uci(u)
        if child.is_game_over(claim_draw=False):
            branches.append({"candidate":u,"legal":False,"reason":"후보수 직후 이미 대국이 종료된다."});continue
        if m not in child.legal_moves:
            branches.append({"candidate":u,"legal":False,"reason":illegal_reason(child,m)});continue
        san=child.san(m);child.push(m)
        scores={str(n):score_at(e,child,b.turn,n) for n in (10000,40000)}
        branches.append({"candidate":u,"legal":True,"reply_san":san,"fen":child.fen(),"scores":scores})
    status="LEGAL_ASYMMETRY" if sum(x["legal"] for x in branches)==1 else "UNRESOLVED"
    gap=None;comparison=None
    if all(x["legal"] for x in branches):
        gap=preference(branches[0]["scores"],branches[1]["scores"])
        if root_status=="ENGINE_CANDIDATE_AHEAD" and gap["status"]=="ENGINE_CANDIDATE_AHEAD":status="SUPPORTS_CONTRAST_UNDER_THIS_REPLY"
        elif root_status=="ENGINE_CANDIDATE_AHEAD" and gap["status"]=="HUMAN_CANDIDATE_AHEAD":status="COUNTEREXAMPLE_UNDER_THIS_REPLY"
        else:status=gap["status"]
        pv=[x["scores"]["40000"]["pv_uci"] for x in branches];h=min(6,*map(len,pv))
        lines=[]
        for u,v in zip(pair,pv,strict=True):
            p=b.copy(stack=True);p.push_uci(u);p.push(m);lines.append(continuation(p,v,h,b.turn))
        comparison={"horizon":h,"lines":lines,"material_difference":lines[0]["material_balance"]-lines[1]["material_balance"]}
    return {"reply_uci":reply,"branches":branches,"status":status,"gap":gap,"comparison":comparison}
def render(w,names):
    a,b=w["branches"];r=next((x["reply_san"] for x in (a,b) if x["legal"]),w["reply_uci"])
    if w["status"]=="LEGAL_ASYMMETRY":
        i=0 if a["legal"] else 1
        return f"{names[i]} 뒤의 {r} 응수는 {names[1-i]} 뒤에는 불가능하다. {w['branches'][1-i]['reason']} 응수의 중요도 자체는 아직 확인하지 않았다."
    if w["gap"] is None:return "같은 응수를 비교할 수 없다."
    g=w["gap"]["gaps_cp"];t=", ".join(f"{k}노드에서 {v:+d}cp" if v is not None else f"{k}노드 미확정" for k,v in g.items())
    s=f"같은 상대 응수 {r} 이후 두 후보를 비교하면 {t} ({names[0]}−{names[1]})이다."
    if w["status"]=="SUPPORTS_CONTRAST_UNDER_THIS_REPLY":s+=" 이 응수에서도 엔진 후보의 평가 우위가 재현되었다."
    elif w["status"]=="COUNTEREXAMPLE_UNDER_THIS_REPLY":s+=" 이 응수에서는 오히려 인간 후보가 앞서므로 단일 이유로 일반화할 수 없다."
    c=w["comparison"]
    if c and c["horizon"] and c["material_difference"]:
        s+=f" 같은 {c['horizon']}플라이까지 관측된 수순의 기물가치 합 차이는 {c['material_difference']:+d}폰 단위다. 이는 조건부 수순 결과이지 점수 차이의 유일한 이유는 아니다."
    return s
def run(source,expected,engine,out):
    need(sha(source)==expected and sha(engine)==ENGINE,"hash")
    d=json.loads(Path(source).read_text());need(d["schema"]=="c3x-r86a-human-contrast-v1" and d["model_sha"]==MODEL and tuple(d["sources"])==SOURCES and len(d["records"])==24,"scope")
    records=[]
    with chess.engine.SimpleEngine.popen_uci(str(Path(engine).resolve()),timeout=120) as e:
        e.configure({"Threads":1,"Hash":16,"Use NNUE":True})
        for row in d["records"]:
            b=replay(row);p=row["packet"];pair=[p["engine"]["uci"],p["human"]["uci"]];names=[p["engine"]["san"],p["human"]["san"]]
            replies=sorted({v[1] for u in pair if len(v:=row["measurements"][u]["40000"]["pv_uci"])>=2})
            ws=[witness(e,b,pair,r,p["preference"]["status"]) for r in replies]
            records.append({"case":row["case"],"pair":pair,"names":names,"root_status":p["preference"]["status"],"witnesses":ws,"ko":[render(w,names) for w in ws]})
            print("R86B_CASE",row["case"][:12],names,[w["status"] for w in ws],flush=True)
    allw=[w for r in records for w in r["witnesses"]];scores=[s for w in allw for b in w["branches"] if b["legal"] for s in b["scores"].values()]
    result={"schema":"c3x-r86b-response-witness-v1","r86a_sha":expected,"engine_sha":ENGINE,"pairs":24,"witnesses":len(allw),
            "queries":sum(s["kind"]!="TERMINAL" for s in scores),"nodes":sum(s["actual_nodes"] for s in scores),
            "statuses":dict(collections.Counter(w["status"] for w in allw)),"records":records}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n")
    print("R86B_RESULT",sha(p),json.dumps({k:v for k,v in result.items() if k!="records"}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("source","expected","engine","out"):p.add_argument(k)
    a=p.parse_args();run(a.source,a.expected,a.engine,a.out)
