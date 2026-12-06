"""Experimental post-pair unrestricted continuation acquisition.

A fixed candidate/reply pair defines a new search root. The returned score
and PV belong to that new root, never to the original forced-reply search.
Terminal branches remain terminal; no synthetic padding is used.
"""
import chess
from c3x_assistant import search,line

def post_reply_probe(board,child,candidate,reply,nodes,engine):
    if candidate not in board.legal_moves:
        raise ValueError("POST_PAIR_CANDIDATE")
    expected=board.copy(stack=True);expected.push(candidate)
    if expected.fen(en_passant="fen")!=child.fen(en_passant="fen") or expected.move_stack!=child.move_stack:
        raise ValueError("POST_PAIR_CHILD")
    if child.is_game_over(claim_draw=False) or reply not in child.legal_moves:
        raise ValueError("POST_PAIR_REPLY")
    after=child.copy(stack=True);after.push(reply)
    terminal=after.outcome(claim_draw=False)
    seq=[candidate.uci(),reply.uci()]
    if terminal is None:
        rows,reported=search(engine,after,nodes)
        r=rows[0]
        seq+=r["pv"]
        score={k:r[k] for k in ("cp","mate","bound","depth")}
        calls=1
    else:
        score=None;reported=0;calls=0
    evidence=line(board,seq,8)
    return {"schema":"c3x-post-pair-probe-v1","candidate":candidate.uci(),
            "reply":reply.uci(),"line":{k:v for k,v in evidence.items() if k!="frames"},
            "post_pair_score":score,"nodes_requested":nodes,
            "reported_nodes":reported,"engine_calls":calls,
            "terminal":None if terminal is None else {"result":terminal.result(),"termination":terminal.termination.name},
            "scope":{"score_pov":"root_side_to_move","search_position":"after_candidate_and_reply",
                     "score_comparable_to_forced_reply_only_as_finite_cp_diagnostic":True,
                     "mate_distance_origin":"after_pair","causal_explanation_validated":False}}
