"""0.35 candidate-specific observations with explicit finite falsifiers.
No score attribution; no engine dependency. Standard legal chess only.
"""
from dataclasses import dataclass
from typing import Protocol
import chess
from c3x_comparison_identity import ComparisonIdentity,EvidenceReceipt
from c3x_concept_contrast import material_balance_cp,own_passed_pawns
SCHEMA="c3x-candidate-hypotheses-v1"

def move_fact(b,m):
    return {"uci":m.uci(),"san":b.san(m)}

def after(b,m):
    if b.is_game_over(claim_draw=False) or m not in b.legal_moves:
        raise ValueError("P19_ILLEGAL_TRACE")
    q=b.copy(stack=True);q.push(m);return q

def liability(board,move):
    color=board.turn;base=material_balance_cp(board,color)
    p=after(board,move);rows=[]
    if p.is_game_over(claim_draw=False):
        return {"status":"UNDEFINED_TERMINAL","loss_cp":None,"capture_replies":0,"rows":[]}
    captures=sorted((m for m in p.legal_moves if p.is_capture(m)),key=lambda m:m.uci())
    for v in captures:
        q=after(p,v);values=[]
        terminal=q.is_game_over(claim_draw=False)
        for u in sorted(q.legal_moves,key=lambda m:m.uci()) if not terminal else ():
            s=after(q,u)
            if s.is_game_over(claim_draw=False):terminal=True
            values.append({**move_fact(q,u),"balance_cp":material_balance_cp(s,color),
                           "terminal":s.result(claim_draw=False) if s.is_game_over(claim_draw=False) else None})
        best=max((x["balance_cp"] for x in values),default=None)
        rows.append({"reply":move_fact(p,v),"own_moves":values,"terminal_undefined":terminal,
                     "best_balance_cp":None if terminal else best,
                     "residual_loss_cp":None if terminal or best is None else max(0,base-best)})
    unknown=any(r["residual_loss_cp"] is None for r in rows)
    loss=None if unknown else max((r["residual_loss_cp"] for r in rows),default=0)
    return {"status":"UNDEFINED_TERMINAL" if unknown else "FINITE",
            "loss_cp":loss,"capture_replies":len(captures),"rows":rows,"baseline_cp":base}

def pawn_facts(b,color):
    pawns=b.pieces(chess.PAWN,color)
    files={chess.square_file(s) for s in pawns}
    return {"isolated":sorted(chess.square_name(s) for s in pawns if not ({chess.square_file(s)-1,chess.square_file(s)+1}&files)),
            "passed":own_passed_pawns(b,color)}

def rook_files(b,color):
    own={chess.square_file(s) for s in b.pieces(chess.PAWN,color)}
    enemy={chess.square_file(s) for s in b.pieces(chess.PAWN,not color)}
    return sorted(chess.square_name(s)+":"+("semi-open" if chess.square_file(s) in enemy else "open")
                  for s in b.pieces(chess.ROOK,color) if chess.square_file(s) not in own)

@dataclass(frozen=True)
class CandidateContext:
    board: chess.Board
    identity: ComparisonIdentity

    @classmethod
    def create(cls,board,a,b):
        return cls(board.copy(stack=True),ComparisonIdentity.from_board(board,a,b))

    def positions(self):
        return [after(self.board,chess.Move.from_uci(u)) for u in self.identity.pair]

class Probe(Protocol):
    def observe(self,ctx:CandidateContext)->list[dict]: ...

class CaptureLiabilityProbe:
    def observe(self,ctx):
        values=[liability(ctx.board,chess.Move.from_uci(u)) for u in ctx.identity.pair]
        a,b=(r["loss_cp"] for r in values)
        direction=None if a is None or b is None else (b>a)-(b<a)
        witnesses=[]
        for i,r in enumerate(values):
            if r["loss_cp"] is None or r["loss_cp"]==0:continue
            row=next(x for x in r["rows"] if x["residual_loss_cp"]==r["loss_cp"])
            best=next(x for x in row["own_moves"] if x["balance_cp"]==row["best_balance_cp"])
            witnesses.append({"candidate":i,"trace_uci":[ctx.identity.pair[i],row["reply"]["uci"],best["uci"]],
                              "reply_san":row["reply"]["san"],"best_own_san":best["san"],
                              "legal_own_count":len(row["own_moves"]),"loss_cp":r["loss_cp"]})
        return [{"id":"capture_liability","kind":"BOUNDED_LEGAL_FACT","values":[a,b],"direction":direction,
                 "status":"UNDEFINED" if direction is None else "SHARED" if not direction else "DIFFERENT",
                 "label":"즉시 포획 응수 후 한 수로 회복하지 못하는 최대 단순 기물값",
                 "scope":"상대의 즉시 합법 포획과 그 뒤 우리의 합법 수 전체에 한정. 장기 손실, 최선 전략, 엔진 선호 원인이 아님.",
                 "witnesses":witnesses,"details":values}]

class PositionProbe:
    def observe(self,ctx):
        boards=ctx.positions();color=ctx.board.turn
        values=[pawn_facts(b,color) for b in boards]
        rows=[]
        for name,label in (("isolated","고립폰 위치"),("passed","패스폰 위치")):
            a,b=[x[name] for x in values]
            rows.append({"id":name,"kind":"RULE_FACT","values":[a,b],"status":"SHARED" if a==b else "DIFFERENT",
                         "direction":None,"label":label,"scope":"후보 착수 직후의 폰 배치 정의. 실제 약점·장기 가치 판정 아님.","witnesses":[]})
        a,b=[rook_files(p,color) for p in boards]
        rows.append({"id":"rook_file","kind":"RULE_FACT","values":[a,b],"status":"SHARED" if a==b else "DIFFERENT",
                     "direction":None,"label":"열린/반열린 파일 위 우리 룩 위치",
                     "scope":"우리 폰이 없는 파일 위 룩의 위치. 실제 침투 가능성·공격권·엔진 우열 아님.","witnesses":[]})
        return rows

class HypothesisComposer:
    """Compose replaceable probes; select only differential factual observations."""
    def __init__(self,probes=None):
        self._probes=tuple(probes) if probes is not None else (CaptureLiabilityProbe(),PositionProbe())

    def compose(self,board,a,b):
        ctx=CandidateContext.create(board,a,b)
        rows=[r for p in self._probes for r in p.observe(ctx)]
        if len({r["id"] for r in rows})!=len(rows):raise ValueError("P19_DUPLICATE_PROBE")
        return {"schema":SCHEMA,"receipt":EvidenceReceipt(ctx.identity,"CANDIDATE_HYPOTHESES","candidate-specific bounded facts").payload(),
                "observations":rows,"selected":[r["id"] for r in rows if r["status"]=="DIFFERENT"],
                "preference_explained":False,"learner_utility_validated":False}

def summarize_text(r,names):
    def fmt(v):
        if v is None:return "판정 보류"
        if isinstance(v,list):return ", ".join(v) if v else "없음"
        return str(v)+" cp (단순 기물값)"
    return r["label"]+": "+" / ".join(n+": "+fmt(v) for n,v in zip(names,r["values"],strict=True))+". "+r["scope"]

def markdown(packet,names):
    selected=set(packet["selected"])
    rows=[summarize_text(r,names) for r in packet["observations"] if r["id"] in selected]
    return "## 국면별 대조 관측\n\n"+("\n\n".join(rows) if rows else "정의된 관측에서 차이를 확인하지 못했다. 우열 이유를 만들지 않는다.")
