"""Exact shallow plan-affordance witnesses (C3X P0-F/P2-A/P26 lineage).

Enumerate legal opponent replies then legal own continuations. Existence
is not value, intention, or a guarantee beyond this horizon. Terminal
positions are reported separately, never padded with fictitious actions.
"""
import chess

EVENTS=("capture","strict_recapture","check","promotion","check_not_immediately_capturable")

def victim_square(board,move):
    if not board.is_capture(move):return None
    return move.to_square+(-8 if board.turn else 8) if board.is_en_passant(move) else move.to_square

def move_events(board,move,previous_destination):
    if board.is_game_over(claim_draw=False) or move not in board.legal_moves:
        raise ValueError("AFFORDANCE_ILLEGAL_MOVE")
    cap=victim_square(board,move)
    events=[]
    if cap is not None:
        events.append("capture")
        if cap==previous_destination:events.append("strict_recapture")
    if move.promotion:events.append("promotion")
    if board.gives_check(move):
        events.append("check")
        after=board.copy(stack=True);after.push(move)
        # Only the moved piece at its destination, not all checking pieces
        # (a discovered check can satisfy this narrow observable).
        if not any(victim_square(after,r)==move.to_square for r in after.legal_moves):
            events.append("check_not_immediately_capturable")
    return events

def reply_affordances(board,candidate):
    if not board.is_valid() or board.is_game_over(claim_draw=False) or candidate not in board.legal_moves:
        raise ValueError("AFFORDANCE_ROOT")
    child=board.copy(stack=True);child.push(candidate)
    rows={}
    if child.is_game_over(claim_draw=False):
        return {"candidate":candidate.uci(),"terminal_candidate":True,"replies":rows}
    for r in sorted(child.legal_moves,key=lambda m:m.uci()):
        after=child.copy(stack=True);after.push(r)
        outcome=after.outcome(claim_draw=False)
        groups={e:[] for e in EVENTS}
        legal=[] if outcome is not None else sorted(after.legal_moves,key=lambda m:m.uci())
        for t in legal:
            for e in move_events(after,t,r.to_square):groups[e].append(t.uci())
        rows[r.uci()]={"legal_own":len(legal),"witnesses":groups,
                       "terminal":None if outcome is None else outcome.result()}
    return {"candidate":candidate.uci(),"terminal_candidate":False,"replies":rows}

def event_profile(report,event,probabilities=None):
    from c3x_policy_effect_bounds import validate_policy
    if event not in EVENTS:raise ValueError("AFFORDANCE_EVENT")
    rows=report["replies"]
    if not rows:return {"status":"TERMINAL_CANDIDATE","replies":0}
    yes=[r for r,x in rows.items() if x["witnesses"][event]]
    no=[r for r,x in rows.items() if not x["witnesses"][event] and x["terminal"] is None]
    terminal=[r for r,x in rows.items() if x["terminal"] is not None]
    out={"status":"EXACT_LEGAL_ENUMERATION","replies":len(rows),"witness_replies":yes,
         "nonwitness_replies":no,"terminal_replies":terminal,
         "universal_nonterminal":bool(yes) and not no and not terminal,
         "scope":"existence of one legal own action after each reply; not value or strategy"}
    if probabilities is not None:
        if set(probabilities)!=set(rows):raise ValueError("AFFORDANCE_POLICY_SUPPORT")
        validate_policy(probabilities)
        out["mass"]={"witness":sum(probabilities[r] for r in yes),
                     "nonwitness":sum(probabilities[r] for r in no),
                     "terminal":sum(probabilities[r] for r in terminal)}
    return out
