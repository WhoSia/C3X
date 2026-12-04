"""P20: counterfactual *same capture* evidence graph, no new engine searches."""
from dataclasses import dataclass
import chess
from c3x_candidate_hypotheses import after,liability
from c3x_comparison_identity import ComparisonIdentity,EvidenceReceipt
from c3x_concept_contrast import material_balance_cp
SCHEMA="c3x-same-capture-graph-v1"

@dataclass(frozen=True,order=True)
class CaptureKey:
    uci:str
    attacker:str
    victim:str
    square:str

    @classmethod
    def read(cls,b,m):
        if m not in b.legal_moves or not b.is_capture(m):
            return None
        sq=m.to_square
        if b.is_en_passant(m):sq+=-8 if b.turn else 8
        a,v=b.piece_at(m.from_square),b.piece_at(sq)
        if a is None or v is None:raise ValueError("P20_CAPTURE_IDENTITY")
        return cls(m.uci(),a.symbol(),v.symbol(),chess.square_name(sq))

    def payload(self):
        return {"uci":self.uci,"attacker":self.attacker,"victim":self.victim,"square":self.square}

    def id(self):
        return ":".join((self.uci,self.attacker,self.victim,self.square))

def branch(board,root,key,probe=None):
    p=after(board,chess.Move.from_uci(root));m=chess.Move.from_uci(key.uci)
    base={"root":root,"trace_uci":[root],"loss_cp":None,"legal_own_count":0,
          "sample":{"status":"NOT_MEASURED","rank":None,"total":None}}
    if p.is_game_over(claim_draw=False):return {**base,"status":"TERMINAL"}
    if m not in p.legal_moves:return {**base,"status":"ILLEGAL"}
    if CaptureKey.read(p,m)!=key:return {**base,"status":"DIFFERENT_CAPTURE"}
    trace=[root,m.uci()];q=after(p,m)
    if probe is not None:
        rows=probe["reply_lines"]
        matches=[i+1 for i,r in enumerate(rows) if r["opponent_reply_uci"]==key.uci]
        if len(matches)>1:raise ValueError("P20_DUPLICATE_SAMPLE")
        base["sample"]={"status":"SAMPLED" if matches else "NOT_IN_SAMPLE",
                        "rank":matches[0] if matches else None,"total":probe["opponent_replies_total"]}
    if q.is_game_over(claim_draw=False):return {**base,"status":"UNDEFINED_TERMINAL","trace_uci":trace}
    own=sorted(q.legal_moves,key=lambda u:u.uci())
    best=None;best_uci=None;unknown=False
    for u in own:
        s=after(q,u)
        unknown|=s.is_game_over(claim_draw=False)
        value=material_balance_cp(s,board.turn)
        if best is None or value>best:best,best_uci=value,u.uci()
    if unknown or best is None:return {**base,"status":"UNDEFINED_TERMINAL","trace_uci":trace,"legal_own_count":len(own)}
    loss=max(0,material_balance_cp(board,board.turn)-best)
    return {**base,"status":"MATCHED_CAPTURE","trace_uci":trace+[best_uci],
            "loss_cp":loss,"legal_own_count":len(own)}

class CounterfactualGraph:
    """Each edge compares a single concrete capture, not a common policy."""
    def build(self,board,a,b,hypotheses=None,report=None):
        ident=ComparisonIdentity.from_board(board,a,b)
        if report is not None:ident.check_engine_report(report)
        if hypotheses is not None and hypotheses["receipt"]["identity"]!=ident.payload():
            raise ValueError("P20_HYPOTHESIS_SCOPE")
        # Reuse the trusted in-process P19 enumerations when available.
        if hypotheses is None:
            details=[liability(board,chess.Move.from_uci(u)) for u in ident.pair]
        else:
            details=next(r["details"] for r in hypotheses["observations"] if r["id"]=="capture_liability")
        keys=set()
        for i,detail in enumerate(details):
            if detail["loss_cp"] is None or detail["loss_cp"]<=0:continue
            p=after(board,chess.Move.from_uci(ident.pair[i]))
            for row in detail["rows"]:
                if row["residual_loss_cp"]==detail["loss_cp"]:
                    key=CaptureKey.read(p,chess.Move.from_uci(row["reply"]["uci"]))
                    if key is None:raise ValueError("P20_BAD_WITNESS")
                    keys.add(key)
        edges=[]
        for key in sorted(keys):
            roots=[branch(board,u,key,report["root_candidates"][i]["opponent_reply_probe"] if report is not None else None)
                   for i,u in enumerate(ident.pair)]
            losses=[r["loss_cp"] for r in roots]
            direction=None if None in losses else (losses[1]>losses[0])-(losses[1]<losses[0])
            edges.append({"id":key.id(),"capture":key.payload(),"branches":roots,"direction":direction})
        return {"schema":SCHEMA,"receipt":EvidenceReceipt(ident,"SAME_CAPTURE_CONTRAST","same legal capture and one own move").payload(),
                "edges":edges,"scope":"동일한 포획과 그 뒤 한 번의 우리 착수만 비교. 응수 확률·전체 전략·엔진 선호 원인 아님.",
                "causal_preference_proven":False}

    def verify(self,board,graph,report=None):
        i=graph["receipt"]["identity"]
        expected=self.build(board,*i["pair"],report=report)
        # UI replay frames are not included in core graph; verify before decoration.
        if graph!=expected:raise ValueError("P20_GRAPH_REPLAY_MISMATCH")
        return True

def edge_text(edge,names):
    c=edge["capture"]
    labels={"TERMINAL":"종료 국면","ILLEGAL":"해당 수가 합법 응수가 아님","DIFFERENT_CAPTURE":"같은 수이지만 동일 포획이 아님","UNDEFINED_TERMINAL":"종료 국면 포함으로 판정 보류"}
    parts=[]
    for n,r in zip(names,edge["branches"],strict=True):
        t=str(r["loss_cp"])+" cp 잔여 단순 기물값 손실" if r["status"]=="MATCHED_CAPTURE" else labels[r["status"]]
        s=r["sample"]
        if s["status"]=="SAMPLED":t+=f" · 기존 엔진 응수 표본 {s['rank']}번째"
        elif s["status"]=="NOT_IN_SAMPLE":t+=" · 기존 엔진 응수 표본에 없음 (순위 미확인)"
        parts.append(n+": "+t)
    return c["uci"]+" ("+c["square"]+"의 "+c["victim"]+" 포획) — "+" / ".join(parts)

def conflict_text(edge,names,report):
    """A descriptive conflict, never a claim about compensation or root cause."""
    status=report["depth_stability"]["status"]
    preferred=1 if status=="SAMPLED_A_PREFERENCE" else -1 if status=="SAMPLED_B_PREFERENCE" else None
    d=edge["direction"]
    if preferred is None or d is None or d==0:return None
    if d!=preferred:
        return "측정 깊이의 후보 우세와 이 포획 이후의 단순 기물값 비교가 반대다. 우세 원인은 아직 설명하지 못했다."
    return None

def markdown(graph,names,report=None):
    if not graph["edges"]:return ""
    lines=[]
    for e in graph["edges"]:
        lines.append(edge_text(e,names))
        if report is not None and (note:=conflict_text(e,names,report)):lines.append(note)
    return "## 같은 포획 응수의 대조\n\n"+"\n\n".join(lines)+"\n\n"+graph["scope"]
