"""Contextual ray fibers and human projection, not NNUE concept labels.

Reuse the exact existing shield relation census. Every witness retains its
position-local geometry and legal reply partition. No fictitious turn flip.
Structural signatures are deliberately lossy; equal signatures do not prove
computational equivalence. Human labels are a many-to-many projection.
"""
import hashlib,json
from collections import Counter
import chess
from c3x_relational_contrast import relations

VALUE={chess.PAWN:1,chess.KNIGHT:3,chess.BISHOP:3,chess.ROOK:5,chess.QUEEN:9,chess.KING:100}
def stable_id(payload):
    return hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def geometry(b,a,f,r):
    p,q,z=(b.piece_at(s) for s in (a,f,r))
    labels=["xray"]
    if z.piece_type==chess.KING:labels.append("absolute_pin")
    elif q.piece_type==chess.KING:labels.append("royal_skewer_geometry")
    elif VALUE[z.piece_type]>VALUE[q.piece_type]:labels.append("relative_pin_geometry")
    elif VALUE[q.piece_type]>VALUE[z.piece_type]:labels.append("relative_skewer_geometry")
    else:labels.append("equal_value_ray")
    dx=chess.square_file(a)-chess.square_file(f);dy=chess.square_rank(a)-chess.square_rank(f)
    return {"labels":labels,"types":[p.piece_type,q.piece_type,z.piece_type],
            "axis":"diagonal" if dx and dy else "file" if not dx else "rank",
            "distances":[chess.square_distance(a,f),chess.square_distance(f,r)],
            "victim_to_move":b.turn==q.color,"check":b.is_check(),
            "pinner_pinned":b.is_pinned(p.color,a),
            "front_pinned":b.is_pinned(q.color,f),
            "rear_pinned":b.is_pinned(z.color,r),
            "attack_defense":[[len(b.attackers(not piece.color,s)),len(b.attackers(piece.color,s))]
                              for s,piece in zip((a,f,r),(p,q,z))]}

def reply_partition(b,a,f,r,moves):
    p,q,z=(b.piece_at(s) for s in (a,f,r))
    if b.turn!=q.color or b.is_game_over(claim_draw=False):return None
    rows=[]
    pseudo=sorted(m.uci() for m in b.generate_pseudo_legal_moves(from_mask=chess.BB_SQUARES[f]))
    front=sorted(m.uci() for m in moves if m.from_square==f)
    for m in moves:
        c=b.copy(stack=True);c.push(m)
        if c.piece_at(a)!=p:status="ATTACKER_REMOVED"
        elif m.from_square==r or c.piece_at(r)!=z:status="REAR_MOVED_OR_REMOVED"
        elif z.piece_type==chess.KING:
            # A legal defender reply cannot leave its own king exposed.
            # Retention is a geometric relation of the original three squares.
            status="ROYAL_PIN_RETAINED" if c.piece_at(f)==q and c.is_pinned(q.color,f) and chess.between(a,r)&c.occupied==chess.BB_SQUARES[f] else "ROYAL_PIN_CHANGED"
        elif c.is_game_over(claim_draw=False):status="TERMINAL"
        elif r not in c.attacks(a):status="REAR_NOT_ATTACKED"
        elif any(x.from_square==a and x.to_square==r and c.is_capture(x) for x in c.legal_moves):status="REAR_CAPTURE_LEGAL"
        else:status="REAR_ATTACK_NOT_LEGAL_CAPTURE"
        rows.append({"reply":m.uci(),"front_move":m.from_square==f,"status":status})
    return {"front_pseudo":pseudo,"front_legal":front,"legal_replies":len(moves),"rows":rows,
            "counts":dict(sorted(Counter(x["status"] for x in rows).items())),
            "front_counts":dict(sorted(Counter(x["status"] for x in rows if x["front_move"]).items()))}

def ray_fibers(b,*,legal=True):
    if not b.is_valid():raise ValueError("FIBER_INVALID_BOARD")
    moves=list(b.legal_moves) if legal and not b.is_game_over(claim_draw=False) else []
    out=[]
    for rel in sorted(relations(b)):
        if rel.kind!="shield":continue
        a,f,r=map(chess.parse_square,rel.squares)
        g=geometry(b,a,f,r)
        partition=reply_partition(b,a,f,r,moves) if legal else None
        # Coarse shape and more detailed context are different quotients.
        shape={k:g[k] for k in ("labels","types","axis","distances")}
        context={**g,"legal_partition":None if partition is None else {
            "front_pseudo":len(partition["front_pseudo"]),"front_legal":len(partition["front_legal"]),
            "legal_replies":partition["legal_replies"],"counts":partition["counts"],"front_counts":partition["front_counts"]}}
        out.append({"squares":list(rel.squares),"pieces":list(rel.pieces),"shape_id":stable_id(shape),
                    "context_id":stable_id(context),"geometry":g,"legal":partition,
                    "scope":"geometric and actual-turn legal evidence; no exchange value or neural attribution"})
    return out

def candidate_delta(board,u):
    m=chess.Move.from_uci(u)
    if m not in board.legal_moves:raise ValueError("FIBER_CANDIDATE")
    c=board.copy(stack=True);c.push(m)
    old={tuple(x["squares"]):x for x in ray_fibers(board,legal=False)}
    new={tuple(x["squares"]):x for x in ray_fibers(c)}
    # Occupant type/color changes at the same coordinates are distinct.
    key=lambda x:(tuple(x["squares"]),tuple(x["pieces"]))
    a={key(x):x for x in old.values()};b={key(x):x for x in new.values()}
    return {"created":[b[k] for k in sorted(b.keys()-a.keys())],
            "removed":[a[k] for k in sorted(a.keys()-b.keys())],
            "persistent_context":[b[k] for k in sorted(a.keys()&b.keys()) if {v:w for v,w in a[k]["geometry"].items() if v not in ("victim_to_move","check")}!={v:w for v,w in b[k]["geometry"].items() if v not in ("victim_to_move","check")}],
            "scope":"candidate-local ray changes; persistent_context excludes turn/check-only changes; not a causal score decomposition"}

def project_created(delta):
    """Explicit fibers of each coarse label, with separate attacker roles."""
    out={}
    for x in delta["created"]:
        role="mover_attacks" if x["geometry"]["victim_to_move"] else "opponent_attacks"
        for label in x["geometry"]["labels"]:
            out.setdefault((role,label),[]).append({
                "squares":x["squares"],"shape_id":x["shape_id"],"context_id":x["context_id"],
                "types":x["geometry"]["types"],"distances":x["geometry"]["distances"],
                "axis":x["geometry"]["axis"]})
    return out

def contrast_projection(a,b):
    """Multisets preserve multiple witnesses. No arbitrary same-label pairing."""
    x,y=project_created(a),project_created(b);rows=[]
    for key in sorted(x.keys()|y.keys()):
        p,q=x.get(key,[]),y.get(key,[])
        shape=lambda xs:Counter(v["shape_id"] for v in xs)
        ctx=lambda xs:Counter(v["context_id"] for v in xs)
        status=("A_ONLY" if not q else "B_ONLY" if not p else
                "DIFFERENT_SHAPE_MULTISET" if shape(p)!=shape(q) else
                "SAME_SHAPES_DIFFERENT_CONTEXT" if ctx(p)!=ctx(q) else
                "SAME_DESCRIPTOR_MULTISET")
        rows.append({"role":key[0],"label":key[1],"status":status,"a":p,"b":q})
    return {"rows":rows,"scope":"new ray witnesses grouped by human labels; descriptors lossy; not a matching of identical objects or native mechanisms"}
