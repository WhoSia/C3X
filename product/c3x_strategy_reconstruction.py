"""Cui et al. (2026) Sec.4.1/5 inspired partial strategy and rollout evaluator.

The root move is fixed in all conditions to isolate downstream decisions.
A solver callback receives a board and its path. It can read a partial
strategy or use a fallback; no text or human evaluation is implied.
Greedy sampled opponent selection is not an exhaustive worst-case proof.
"""
import math
import chess

def checked_move(board,u):
    m=chess.Move.from_uci(u)
    if board.is_game_over(claim_draw=False) or m not in board.legal_moves:
        raise ValueError("RECONSTRUCTION_ILLEGAL_MOVE")
    return m

def pushed(board,u):
    b=board.copy(stack=True);b.push(checked_move(b,u));return b

def menu(board,rank,k):
    moves=list(rank(board,k))
    if not 1<=len(moves)<=k or len(set(moves))!=len(moves):
        raise ValueError("RECONSTRUCTION_MENU")
    for u in moves:checked_move(board,u)
    return moves

def parameters(horizon,k):
    if type(horizon) is not int or horizon not in (3,5,7) or type(k) is not int or not 1<=k<=3:
        raise ValueError("RECONSTRUCTION_BUDGET")

def partial_strategy(board,candidate,rank,*,horizon=5,k=3):
    parameters(horizon,k)
    root=pushed(board,candidate)
    guide={}
    def expand(b,path):
        if len(path)>=horizon or b.is_game_over(claim_draw=False):return
        for reply in menu(b,rank,k):
            q=pushed(b,reply);p=path+(reply,)
            if q.is_game_over(claim_draw=False):continue
            u=menu(q,rank,1)[0];guide[p]=u
            expand(pushed(q,u),p+(u,))
    expand(root,(candidate,))
    return guide

def principal_subset(guide,board,candidate,rank,*,horizon=5):
    # Derive a one-opponent-branch guide using the same construction rank.
    # This method is useful with a cached deterministic rank oracle.
    parameters(horizon,1)
    b=pushed(board,candidate);p=(candidate,);result={}
    while len(p)<horizon and not b.is_game_over(claim_draw=False):
        r=menu(b,rank,1)[0];b=pushed(b,r);p+=(r,)
        if b.is_game_over(claim_draw=False):break
        if p not in guide:raise ValueError("RECONSTRUCTION_MAINLINE_MISSING")
        u=guide[p];result[p]=u;b=pushed(b,u);p+=(u,)
    return result

def play(board,candidate,rank,solve,evaluate,*,horizon=5,k=3):
    parameters(horizon,k)
    b=pushed(board,candidate);path=(candidate,);steps=[]
    while len(path)<horizon and not b.is_game_over(claim_draw=False):
        options=[]
        for r in menu(b,rank,k):
            q=pushed(b,r);p=path+(r,)
            if q.is_game_over(claim_draw=False):
                u=None;source="TERMINAL"
            else:
                u,source=solve(q,p)
                q=pushed(q,u);p+=(u,)
            score=evaluate(q)
            v=score["score"]
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not 0<=v<=1:
                raise ValueError("RECONSTRUCTION_SCORE")
            options.append((v,r,q,p,{"reply":r,"own":u,"source":source,"evaluation":score}))
        # Tie break by UCI; selected path is not an exhaustive best response.
        chosen=min(options,key=lambda x:(x[0],x[1]))
        b,path=chosen[2:4]
        steps.append({"selected_reply":chosen[1],"options":[x[4] for x in options]})
    final=evaluate(b)
    return {"line":list(path),"steps":steps,"final":final,
            "scope":"greedy sampled opponent rollouts; not full exploitability or human transfer"}
