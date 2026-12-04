"""P23: exact legal responses to stationary relation contrasts.

Geometry, rule legality, and sampled engine evidence have different authority.
No extra engine searches; no opponent probability or causal preference.
"""
import chess
from c3x_candidate_hypotheses import after
from c3x_comparison_identity import ComparisonIdentity, EvidenceReceipt
from c3x_relational_contrast import RelationalContrast

SCHEMA = "c3x-legal-relation-responses-v1"

def branch_response(child, edge, present, probe=None):
    origin, target = map(chess.parse_square, edge["squares"])
    base = {"status":"GEOMETRY_ABSENT", "legal_captures":[],
            "geometric":bool(present), "sample_size":None, "total_legal_replies":None}
    if child.is_game_over(claim_draw=False):
        return {**base,"status":"TERMINAL"}
    moves = list(child.legal_moves)
    base["total_legal_replies"]=len(moves)
    samples = None
    if probe is not None:
        rows=probe["reply_lines"]
        tokens=[r["opponent_reply_uci"] for r in rows]
        if len(tokens)!=len(set(tokens)) or any(chess.Move.from_uci(u) not in moves for u in tokens):
            raise ValueError("P23_INVALID_SAMPLE")
        if probe["opponent_replies_total"]!=len(moves):
            raise ValueError("P23_SAMPLE_SCOPE")
        samples=set(tokens)
        base["sample_size"]=len(samples)
    if not present:
        return base
    attacker,victim=child.piece_at(origin),child.piece_at(target)
    if (attacker is None or victim is None or attacker.color!=child.turn or victim.color==child.turn
        or victim.piece_type==chess.KING or target not in child.attacks(origin)):
        raise ValueError("P23_GEOMETRY_MISMATCH")
    captures=sorted((m for m in moves if m.from_square==origin and m.to_square==target and child.is_capture(m)),
                    key=lambda m:m.uci())
    return {**base,"status":"LEGAL_CAPTURE" if captures else "GEOMETRIC_NOT_LEGAL",
            "in_check":child.is_check(),"attacker_pinned":child.is_pinned(child.turn,origin),
            "legal_captures":[{"uci":m.uci(),"san":child.san(m),
                               "sample_status":"NOT_MEASURED" if samples is None else
                               "SAMPLED" if m.uci() in samples else "NOT_IN_SAMPLE"}
                              for m in captures]}

class LegalRelationResponses:
    def build(self, board, a, b, *, relation_graph=None, report=None):
        identity=ComparisonIdentity.from_board(board,a,b)
        if report is not None:identity.check_engine_report(report)
        graph=RelationalContrast().build(board,*identity.pair)
        if relation_graph is not None and graph!=relation_graph:
            raise ValueError("P23_RELATION_SCOPE")
        children=[after(board,chess.Move.from_uci(u)) for u in identity.pair]
        victims=set("PNBRQ" if board.turn else "pnbrq")
        edges=[]
        for e in graph["edges"]:
            if not e["stationary"] or e["kind"]!="attack" or e["pieces"][1] not in victims:
                continue
            branches=[branch_response(child,e,e["present"][i],
                         report["root_candidates"][i]["opponent_reply_probe"] if report is not None else None)
                      for i,child in enumerate(children)]
            edges.append({"id":e["id"],"squares":e["squares"],"pieces":e["pieces"],"branches":branches})
        return {"schema":SCHEMA,"receipt":EvidenceReceipt(identity,"LEGAL_RELATION_RESPONSES",
                    "stationary geometry and exact legal captures; existing sample membership only").payload(),
                "edges":edges,"scope":"기하학적 공격과 합법 포획을 구분한다. 기존 응수 표본에 없다는 사실은 낮은 순위나 낮은 확률을 뜻하지 않는다."}
    def verify(self, board, packet, *, relation_graph=None, report=None):
        if packet!=self.build(board,*packet["receipt"]["identity"]["pair"],relation_graph=relation_graph,report=report):
            raise ValueError("P23_REPLAY_MISMATCH")
        return True

def markdown(packet, names):
    if not packet["edges"]:return ""
    labels={"TERMINAL":"종료 국면","GEOMETRY_ABSENT":"해당 공격선 없음",
            "GEOMETRIC_NOT_LEGAL":"공격선은 있으나 합법 포획 없음","LEGAL_CAPTURE":"합법 포획"}
    sample_labels={"SAMPLED":"기존 응수 표본에 포함","NOT_IN_SAMPLE":"기존 표본에 없음·순위 미확인",
                   "NOT_MEASURED":"응수 표본 미측정"}
    lines=[]
    for e in packet["edges"]:
        descriptions=[]
        for name, branch in zip(names,e["branches"],strict=True):
            moves=", ".join(c["san"]+" ("+sample_labels[c["sample_status"]]+")" for c in branch["legal_captures"])
            descriptions.append(name+": "+labels[branch["status"]]+(" — "+moves if moves else ""))
        lines.append("- "+" → ".join(e["squares"])+" | "+" / ".join(descriptions))
    return "## 간접 공격선과 합법 응수\n\n"+packet["scope"]+"\n\n"+"\n".join(lines)
