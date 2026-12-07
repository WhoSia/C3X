"""Outcome-blind pin/mobility cell definitions.

Relative pin means a slider-knight-queen ray with at least one legal knight
move exposing a geometric attack on the queen. It does NOT guarantee capture
or material loss. A blocked knight has no pseudo-legal destination, not just
zero legal moves while in check. Mixed absolute/relative rays are excluded.
"""
import chess

CELLS=("absolute_immobile","relative_mobile","unpinned_blocked","unpinned_mobile")
EDGES=(("absolute_immobile","unpinned_blocked"),
       ("relative_mobile","unpinned_mobile"),
       ("absolute_immobile","relative_mobile"),
       ("unpinned_blocked","unpinned_mobile"))
SLIDERS=(chess.BISHOP,chess.ROOK,chess.QUEEN)

def relative_rays(b,t,color):
    out=[]
    for q in sorted(b.pieces(chess.QUEEN,color)):
        for a in sorted(b.attackers(not color,t)):
            if b.piece_type_at(a) not in SLIDERS:continue
            ray=chess.between(a,q)
            if not ray or not ray & chess.BB_SQUARES[t]:continue
            if ray & b.occupied != chess.BB_SQUARES[t]:continue
            diag=abs(chess.square_file(a)-chess.square_file(q))==abs(chess.square_rank(a)-chess.square_rank(q))
            if b.piece_type_at(a)==chess.BISHOP and not diag:continue
            if b.piece_type_at(a)==chess.ROOK and diag:continue
            out.append((a,q))
    return out

def classify(b,t):
    color=b.turn
    if not b.is_valid() or b.is_check() or b.piece_at(t)!=chess.Piece(chess.KNIGHT,color):return None
    legal=[m for m in b.legal_moves if m.from_square==t]
    pseudo=[m for m in b.generate_pseudo_legal_moves(from_mask=chess.BB_SQUARES[t])]
    absolute=b.is_pinned(color,t);rays=relative_rays(b,t,color)
    if absolute and rays:return None
    exposed=[]
    for m in legal:
        child=b.copy(stack=False);child.push(m)
        if any(child.piece_at(q)==chess.Piece(chess.QUEEN,color) and
               child.piece_at(a)==b.piece_at(a) and
               a in child.attackers(not color,q) for a,q in rays):
            exposed.append(m.uci())
    if absolute and not legal:cell=CELLS[0]
    elif rays and legal and exposed:cell=CELLS[1]
    elif not absolute and not rays and not pseudo:cell=CELLS[2]
    elif not absolute and not rays and legal:cell=CELLS[3]
    else:return None
    return {"cell":cell,"legal":sorted(m.uci() for m in legal),
            "pseudo":sorted(m.uci() for m in pseudo),
            "queen_rays":[[chess.square_name(a),chess.square_name(q)] for a,q in rays],
            "exposes_queen":sorted(exposed),
            "attackers":len(b.attackers(not color,t)),
            "defenders":len(b.attackers(color,t))}

def candidate_pairs(root):
    from c3x_pin_contrast import pinned,center
    if not root.is_valid() or root.is_check() or root.is_game_over(claim_draw=False):return []
    color=not root.turn;groups={}
    for m in sorted(root.legal_moves,key=lambda m:m.uci()):
        if root.piece_type_at(m.from_square) not in SLIDERS or root.is_capture(m) or root.gives_check(m) or root.is_castling(m) or m.promotion:continue
        b=root.copy(stack=True);b.push(m)
        if b.is_game_over(claim_draw=False):continue
        for t in sorted(b.pieces(chess.KNIGHT,color)):
            c=classify(b,t)
            if c is None:continue
            others=frozenset(x.uci() for x in b.legal_moves if x.from_square!=t)
            nuisance=(pinned(b,color)-{t},pinned(b,not color),b.castling_rights)
            groups.setdefault((m.from_square,t),[]).append((m.uci(),c,others,nuisance,(center(b,color),center(b,not color))))
    out=[]
    for (_,t),rows in groups.items():
        for a,x,ox,nx,cx in rows:
            for b,y,oy,ny,cy in rows:
                edge=(x["cell"],y["cell"])
                if edge not in EDGES or nx!=ny:continue
                cd=sum(abs(p-q) for p,q in zip(cx,cy))
                if abs(len(ox)-len(oy))>3 or cd>1:continue
                out.append({"edge":"/".join(edge),"a":a,"b":b,"target":chess.square_name(t),
                    "a_state":x,"b_state":y,"other_set_diff":len(ox^oy),"center_delta":cd,
                    "stratum":"exact_sets" if ox==oy and cd==0 else "relaxed_counts"})
    return out
