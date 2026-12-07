"""Exact legal-reply identity audit for natural pin contrasts.
Counts alone cannot establish nuisance equality. No engine outcome is
used when constructing the sets; no retrospective exclusion of cases.
"""
import chess

def reply_identity(root,pin,control,target):
    t=chess.parse_square(target)
    children=[]
    for u in (pin,control):
        b=root.copy(stack=True);m=chess.Move.from_uci(u)
        if m not in b.legal_moves:raise ValueError("PIN_REPLY_ROOT")
        b.push(m);children.append(b)
    a,b=children
    if not (a.is_pinned(a.turn,t) and not b.is_pinned(b.turn,t)):
        raise ValueError("PIN_REPLY_TARGET")
    def split(p):
        target={m.uci() for m in p.legal_moves if m.from_square==t}
        other={m.uci() for m in p.legal_moves if m.from_square!=t}
        return target,other
    x,y=split(a);v,w=split(b)
    if x or not v:raise ValueError("PIN_REPLY_WITNESS")
    lost=w-y;gained=y-w
    releases=[];retains=[]
    for u in sorted(y):
        c=a.copy(stack=True);c.push_uci(u)
        piece=c.piece_at(t)
        # The target has not moved in this opponent reply; still require
        # piece identity by type/color. A geometric pin is not a value claim.
        if piece!=a.piece_at(t):raise ValueError("PIN_REPLY_IDENTITY")
        (retains if c.is_pinned(a.turn,t) else releases).append(u)
    return {"target_moves_lost":sorted(v),"other_moves_lost":sorted(lost),
            "other_moves_gained":sorted(gained),"other_common":sorted(y&w),
            "other_count_delta":len(y)-len(w),"other_symmetric_difference":len(lost)+len(gained),
            "other_jaccard":len(y&w)/len(y|w) if y|w else 1.,
            "pin_retained_after_reply":retains,"pin_released_after_reply":releases,
            "scope":"exact legal UCI sets; pin status after one opponent reply, not eventual plan or value"}
