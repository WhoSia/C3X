"""Standalone recommendation evidence using the existing bounded strategy tree.
No foil, no claim of exhaustive policy or causal engine explanation.
"""
import chess
import chess.engine
from c3x_recursive_strategy import tree_for_root
from c3x_strategy_timeline import build,frames_from_uci,replay,snapshot

def need(ok,msg):
    if not ok:raise ValueError(msg)

def recommendation(board,engine,nodes=40000):
    need(board.is_valid() and not board.is_game_over(claim_draw=False),"R88_INVALID_ROOT")
    need(type(nodes) is int and 1000<=nodes<=1000000,"R88_NODE_BUDGET")
    last=None
    with engine.analysis(board,chess.engine.Limit(nodes=nodes),game=object(),info=chess.engine.INFO_ALL) as stream:
        for info in stream:
            if "score" in info:last=dict(info)
        best=stream.wait();total=stream.info.get("nodes",0)
    need(last is not None and best.move in board.legal_moves and last.get("pv") and last["pv"][0]==best.move and total>0,"R88_RECOMMENDATION_RECEIPT")
    score=last["score"].pov(board.turn)
    lo,hi=bool(last.get("lowerbound")),bool(last.get("upperbound"))
    if last["score"].turn!=board.turn:lo,hi=hi,lo
    return {"uci":best.move.uci(),"san":board.san(best.move),"pv":[m.uci() for m in last["pv"]],
            "cp":score.score(),"mate":score.mate(),"bound":"both" if lo and hi else "lower" if lo else "upper" if hi else "none",
            "nodes":total,"depth":last["depth"],"requested_nodes":nodes}

def signatures(state):
    return {"material":state["material"],**{k:[len(v) for v in state[k]] for k in ("passed_pawns","pins","open_rooks")}}

def plan_scope(board,tree):
    """Derive legal universe at each visited opponent node from complete history."""
    root=tree["root_uci"];leaves=[];coverage=[]
    def board_at(trace):
        b=board.copy(stack=True)
        for u in trace:
            need(not b.is_game_over(claim_draw=False),"R88_TERMINAL_TRACE")
            b.push_uci(u)
        return b
    def walk(trace,children):
        b=board_at(trace)
        if b.is_game_over(claim_draw=False):
            need(len(children)==1 and children[0]["terminal"] and children[0]["trace_uci"]==trace,"R88_TERMINAL_TREE")
            leaves.append(trace);return
        replies=[]
        for row in children:
            need(not row["terminal"],"R88_BAD_BRANCH")
            r=row["opponent_move"]["action_uci"];replies.append(r)
            t=trace+[r];q=board_at(t);own=row["own_best_move_or_null"]
            if own is not None:t.append(own["action_uci"])
            else:need(q.is_game_over(claim_draw=False),"R88_MISSING_OWN")
            need(row["trace_uci"]==t,"R88_TRACE_SCOPE")
            if row["next_opponent_replies"]:walk(t,row["next_opponent_replies"])
            else:leaves.append(t)
        need(len(replies)==len(set(replies)) and set(replies)<={m.uci() for m in b.legal_moves},"R88_REPLY_SCOPE")
        coverage.append({"trace":trace,"legal":b.legal_moves.count(),"sampled":len(replies),"replies":replies})
    walk([root],tree["tree"])
    need(sorted(leaves)==sorted(v["trace_uci"] for v in tree["leaf_paths"]),"R88_LEAF_SCOPE")
    paths=[]
    for t in leaves:
        frames=frames_from_uci(board,t);end=board_at(t)
        paths.append({"trace":t,"terminal":end.is_game_over(claim_draw=False),"result":end.result(claim_draw=False),"states":replay(board,frames)})
    return paths,coverage

def common_consequences(board,paths):
    """Finite equal-horizon comparisons; no success predicate inferred from count."""
    need(bool(paths),"R88_EMPTY_PATHS")
    n=min(len(p["states"]) for p in paths)
    initial=signatures(snapshot(board,board.turn))
    immediate=signatures(paths[0]["states"][0]["state"])
    ends=[signatures(p["states"][n-1]["state"]) for p in paths]
    out={}
    for k in initial:
        same=all(e[k]==ends[0][k] for e in ends)
        out[k]={"root_before":initial[k],"after_move":immediate[k],"common_horizon_values":[e[k] for e in ends],
                "all_sampled_equal":same,"changed_vs_root_in_all":all(e[k]!=initial[k] for e in ends),
                "counterexample_indices":[i for i,e in enumerate(ends) if e[k]!=ends[0][k]],
                "transient_paths":[i for i,p in enumerate(paths) if ends[i][k]==initial[k] and any(signatures(s["state"])[k]!=initial[k] for s in p["states"][:n])]}
    return {"common_plies":n,"concepts":out,"scope":"sampled state consequences, not plan success or exhaustive coverage"}

def explain(board,engine,nodes=40000,k=2,depth=8):
    rec=recommendation(board,engine,nodes)
    tree=tree_for_root(board,chess.Move.from_uci(rec["uci"]),engine,k,depth)
    paths,coverage=plan_scope(board,tree)
    main=build(board,[{"san":rec["san"],"pv":frames_from_uci(board,rec["pv"]),"replies":[]}])
    result=common_consequences(board,paths)
    ledger=tree["source_work_estimate"]
    packet = {"schema":"c3x-r88-standalone-recommendation-v1","recommendation":rec,"timeline":main,"tree":tree,
            "paths":paths,"coverage":coverage,"consequences":result,
            "engine_queries":1+ledger["opponent_queries"]+ledger["player_queries"],
            "reported_nodes":rec["nodes"]+ledger["opponent_multipv_nodes_estimate"]+ledger["player_nodes"],
            "scope":"observed engine recommendation and partial contingent continuations; not an optimality, causal, or learner certificate"}

    from c3x_conditional_plan_witness import compile_plan,render_ko
    packet["plan_witness"]=compile_plan(board,packet)
    packet["ko"]=render_ko(packet["plan_witness"])
    return packet
