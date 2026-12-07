"""Outcome-blind natural contrast for a concrete chess mechanism.

A quiet same-origin slider alternative newly absolutely pins an enemy
knight, while another quiet alternative leaves that knight unpinned
with at least one legal move. This is a natural matched comparison, not
a board-level surgical intervention. No engine score enters selection.
"""
import chess

def pinned(b,color):
    return frozenset(s for s,p in b.piece_map().items() if p.color==color and p.piece_type!=chess.KING and b.is_pinned(color,s))

def center(b,color):
    return sum(any(b.attackers(color,s)) for s in (chess.D4,chess.E4,chess.D5,chess.E5))

def child_record(board,m):
    p=board.copy(stack=True);p.push(m)
    if p.is_game_over(claim_draw=False):return None
    enemy=p.turn;own=not enemy
    legal=list(p.legal_moves)
    return {"uci":m.uci(),"fen":p.fen(en_passant="fen"),
            "enemy_pins":pinned(p,enemy),"own_pins":pinned(p,own),
            "center":(center(p,own),center(p,enemy)),
            "rights":p.castling_rights,
            "legal_counts":{s:sum(x.from_square==s for x in legal) for s in p.pieces(chess.KNIGHT,enemy)},
            "total_legal":len(legal)}

def contrasts(board):
    if not board.is_valid() or board.is_check() or board.is_game_over(claim_draw=False):return []
    enemy=not board.turn;old=pinned(board,enemy)
    by_origin={}
    for m in sorted(board.legal_moves,key=lambda x:x.uci()):
        if board.piece_type_at(m.from_square) not in (chess.BISHOP,chess.ROOK,chess.QUEEN) or board.is_capture(m) or board.gives_check(m) or board.is_castling(m) or m.promotion:continue
        row=child_record(board,m)
        if row is not None:by_origin.setdefault(m.from_square,[]).append(row)
    out=[]
    for rows in by_origin.values():
        for a in rows:
            for target in sorted(a["enemy_pins"]-old):
                if board.piece_type_at(target)!=chess.KNIGHT or a["legal_counts"].get(target)!=0:continue
                for b in rows:
                    if target in b["enemy_pins"] or b["legal_counts"].get(target,0)==0:continue
                    if a["enemy_pins"]-{target}!=b["enemy_pins"] or a["own_pins"]!=b["own_pins"] or a["rights"]!=b["rights"]:continue
                    # Other opponent actions exclude the target whose lost
                    # opportunities are the mechanism of interest.
                    other_delta=abs(a["total_legal"]-(b["total_legal"]-b["legal_counts"][target]))
                    center_delta=sum(abs(x-y) for x,y in zip(a["center"],b["center"]))
                    if other_delta>3 or center_delta>1:continue
                    out.append({"pin":a["uci"],"control":b["uci"],"target":chess.square_name(target),
                                "pin_fen":a["fen"],"control_fen":b["fen"],
                                "target_legal_loss":b["legal_counts"][target],
                                "other_legal_delta":other_delta,"center_delta":center_delta,
                                "stratum":"exact_counts" if other_delta==center_delta==0 else "relaxed_counts"})
    return out
