"""P22: concrete stationary-piece relations, not legal threats or causal explanations."""
from dataclasses import dataclass
import chess
from c3x_comparison_identity import ComparisonIdentity,EvidenceReceipt
from c3x_candidate_hypotheses import after
SCHEMA="c3x-relational-contrast-v1"
KINDS=("attack","defense","shield")
@dataclass(frozen=True,order=True)
class Relation:
    kind:str
    squares:tuple[str,...]
    pieces:tuple[str,...]
    def payload(self):
        return {"id":self.kind+":"+":".join(self.squares)+":"+":".join(self.pieces),
                "kind":self.kind,"squares":list(self.squares),"pieces":list(self.pieces)}

def relations(b):
    """Geometric attacks include pinned pieces. Shield = two successive enemy pieces on a slider ray."""
    out=set()
    def record(kind,seq):
        out.add(Relation(kind,tuple(chess.square_name(s) for s in seq),tuple(b.piece_at(s).symbol() for s in seq)))
    for s,p in b.piece_map().items():
        for t in b.attacks(s):
            q=b.piece_at(t)
            if q:record("defense" if p.color==q.color else "attack",(s,t))
        if p.piece_type not in (chess.BISHOP,chess.ROOK,chess.QUEEN):continue
        dirs=[]
        if p.piece_type in (chess.BISHOP,chess.QUEEN):dirs.extend((x,y) for x in (-1,1) for y in (-1,1))
        if p.piece_type in (chess.ROOK,chess.QUEEN):dirs.extend(((0,1),(0,-1),(1,0),(-1,0)))
        for dx,dy in dirs:
            x,y=chess.square_file(s)+dx,chess.square_rank(s)+dy
            hit=[]
            while 0<=x<8 and 0<=y<8:
                t=chess.square(x,y)
                if b.piece_at(t):
                    hit.append(t)
                    if len(hit)==2:break
                x+=dx;y+=dy
            if len(hit)==2 and all(b.piece_at(t).color!=p.color for t in hit):record("shield",(s,*hit))
    return out

def stationary(root,children,r):
    # All involved occupants must be unchanged in both candidates. Thus this
    # specifically captures indirect changes, not merely relocation of a piece.
    return all(root.piece_at(chess.parse_square(s)) is not None and
               all(b.piece_at(chess.parse_square(s))==root.piece_at(chess.parse_square(s)) for b in children)
               for s in r.squares)

class RelationalContrast:
    def build(self,board,a,b):
        i=ComparisonIdentity.from_board(board,a,b)
        children=[after(board,chess.Move.from_uci(u)) for u in i.pair]
        r0=relations(board);rs=[relations(p) for p in children]
        edges=[]
        for r in sorted(rs[0]^rs[1]):
            # Retain the full contrast census, prioritize indirect relations in the UI.
            present=[r in x for x in rs]
            edges.append({**r.payload(),"before":r in r0,"present":present,
                          "stationary":stationary(board,children,r)})
        return {"schema":SCHEMA,"receipt":EvidenceReceipt(i,"RELATIONAL_CONTRAST","geometric relations on root and two legal children").payload(),
                "children":[{"uci":u,"fen":p.fen(en_passant="fen"),"terminal":p.is_game_over(claim_draw=False)} for u,p in zip(i.pair,children)],
                "edges":edges,"scope":"기하학적 공격·방어·차폐 관계. 핀에 걸린 기물의 공격도 포함하며 합법 포획, 실제 위협, 엔진 우열을 보증하지 않는다."}
    def verify(self,board,packet):
        i=packet["receipt"]["identity"]
        if packet!=self.build(board,*i["pair"]):raise ValueError("P22_RELATION_REPLAY")
        return True

def edge_text(e,names):
    label={"attack":"공격선","defense":"같은 편 기물에 대한 방어선","shield":"차폐 관계"}[e["kind"]]
    path=" → ".join(e["squares"])
    return path+" "+label+" · "+" / ".join(n+(": 있음" if p else ": 없음") for n,p in zip(names,e["present"]))+(" · 관련 기물 위치 유지" if e["stationary"] else "")
def markdown(packet,names):
    rows=[e for e in packet["edges"] if e["stationary"]]
    # UI and export display the same bounded subset, with full census retained.
    return "## 기물 관계 대조\n\n"+packet["scope"]+"\n\n간접 관계 차이 "+str(len(rows))+"개 / 전체 관계 차이 "+str(len(packet["edges"]))+"개.\n\n"+"\n".join("- "+edge_text(e,names) for e in rows[:12])
