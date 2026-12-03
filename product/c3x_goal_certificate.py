"""P15: local goal impossibility after a fixed four-ply prefix.

A constructive certificate is NOT a predicted policy outcome or a global
strategy claim. Both producer and verifier use python-chess legality, with
separate traversal; neither requires an engine.
"""
import chess
from c3x_strategy_narrative import balance, center
GOALS=("central","material","mobility")
SCHEMA="c3x-local-goal-certificate-v1"

def measures(b,color):
    own=chess.SquareSet(b.occupied_co[color])
    return {"central":len(center(b,color)),"material":balance(b,color),
            "mobility":sum(len(b.attacks(s)-own) for kind in (chess.KNIGHT,chess.BISHOP) for s in b.pieces(kind,color))}

def observed_goals(before,after):
    return [g for g in GOALS if (after[g]>=before[g] if g=="material" else after[g]>before[g])]

def prefix(board,trace):
    if not isinstance(board,chess.Board) or not board.is_valid() or len(trace)!=4:
        raise ValueError("P15_PREFIX_IDENTITY")
    b=board.copy(stack=True);baseline=None
    for i,u in enumerate(trace):
        m=chess.Move.from_uci(u)
        if b.is_game_over(claim_draw=False) or m not in b.legal_moves:
            raise ValueError("P15_ILLEGAL_PREFIX")
        b.push(m)
        if i==1:baseline=measures(b,board.turn)
    return b,baseline

def construct(board,trace):
    b,base=prefix(board,trace)
    legal=sorted(m.uci() for m in b.legal_moves) if not b.is_game_over(claim_draw=False) else []
    possible=set(GOALS);rows=[]
    for u in legal:
        b.push_uci(u)
        try:
            if b.is_game_over(claim_draw=False):
                return {"status":"UNDEFINED_TERMINAL","examined":len(rows)+1,"legal_count":len(legal),"certificate":None}
            values=measures(b,board.turn);achieved=observed_goals(base,values)
            rows.append({"uci":u,"measures":values})
            possible.difference_update(achieved)
        finally:b.pop()
        if not possible:
            return {"status":"NO_CERTIFICATE","examined":len(rows),"legal_count":len(legal),"certificate":None}
    if not legal:
        return {"status":"UNDEFINED_TERMINAL","examined":0,"legal_count":0,"certificate":None}
    c={"schema":SCHEMA,"root_fen":board.fen(en_passant="fen"),
       "history_uci":[m.uci() for m in board.move_stack],
       "history_origin_fen":board.root().fen(en_passant="fen"),
       "trace_uci":list(trace),"prefix_fen":b.fen(en_passant="fen"),
       "baseline":base,"goals":[g for g in GOALS if g in possible],
       "rows":rows,"legal_count":len(legal)}
    return {"status":"CERTIFICATE","examined":len(rows),"legal_count":len(legal),"certificate":c}

def verify(board,cert):
    if cert.get("schema")!=SCHEMA or cert.get("root_fen")!=board.fen(en_passant="fen") or cert.get("history_uci")!=[m.uci() for m in board.move_stack] or cert.get("history_origin_fen")!=board.root().fen(en_passant="fen"):
        raise ValueError("P15_ROOT_IDENTITY")
    b,base=prefix(board,cert["trace_uci"])
    if b.is_game_over(claim_draw=False) or cert["prefix_fen"]!=b.fen(en_passant="fen") or cert["baseline"]!=base:
        raise ValueError("P15_STATE_IDENTITY")
    legal={m.uci():m for m in b.legal_moves}
    rows=cert["rows"];by={r["uci"]:r["measures"] for r in rows}
    if not legal or len(rows)!=len(by) or set(by)!=set(legal) or cert["legal_count"]!=len(legal):
        raise ValueError("P15_INCOMPLETE_SUPPORT")
    possible=set(GOALS)
    for u,m in legal.items():
        q=b.copy(stack=True);q.push(m)
        if q.is_game_over(claim_draw=False):
            raise ValueError("P15_TERMINAL_ENDPOINT")
        actual=measures(q,board.turn)
        if actual!=by[u]:raise ValueError("P15_MEASURE_MISMATCH")
        possible.difference_update(observed_goals(base,actual))
    if not possible or cert["goals"]!=[g for g in GOALS if g in possible]:
        raise ValueError("P15_GOAL_MISMATCH")
    return True

def sampled_certificates(board,root):
    out=[];seen=set()
    for path in root["paths"]:
        trace=path["trace_uci"]
        if len(trace)<4:continue
        key=tuple(trace[:4])
        if key in seen:continue
        seen.add(key)
        receipt=construct(board,key)
        cert=receipt["certificate"]
        if cert is not None:
            verify(board,cert)
            if path["goals"] is None or set(path["goals"])&set(cert["goals"]):
                raise ValueError("P15_OBSERVED_CONTRADICTION")
        out.append({"trace_uci":list(key),**receipt})
    return out
