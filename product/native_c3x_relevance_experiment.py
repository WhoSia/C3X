"""Follow-up diagnostic frozen after the concrete-action experiment failed.

Same three completed historical games; more plies and both colors. These are
correlated and not independently held out. Target means square + piece type,
not persistent piece identity or strategic intent. One shared engine screen
and equal requested deep-probe budgets for the engine and hybrid policies.
"""
import argparse
import collections
import json
from pathlib import Path
import chess
import chess.engine
from c3x_analysis_application import NativeEngineSessions
from c3x_explain_two_moves import evaluation_profile
from c3x_assistant import search, line
from c3x_focused_probe import execute_probe
from c3x_reply_selection import rank_target_replies, relevance_gated_selection
from c3x_plan_audit import audit, uniform_detection_probability
from native_c3x_reply_selection_experiment import GAMES, PIECES

PLIES = (11,12,15,16,19,20,23,24)
ROOT_NODES = 40000
INITIAL_NODES = 20000
SCREEN_NODES = 40000
PROBE_NODES = 40000
HORIZON = 8
MARGIN = 30
K = 3
SHORTLIST = 6

def cohort():
    for name, game in GAMES.items():
        board = chess.Board()
        saved = {}
        for ply,san in enumerate(game.split(),1):
            board.push_san(san)
            if ply in PLIES:
                saved[ply] = board.copy(stack=True)
        if not board.is_game_over(claim_draw=False):
            raise ValueError("RELEVANCE_COHORT_NOT_COMPLETED")
        for ply in PLIES:
            yield name,ply,saved[ply]

def target_support(lines):
    counts=collections.Counter()
    for l in lines:
        keys={(t["square"],t["piece"]) for x in l["targets"]
              if x["actor"]=="own" and x["ply"]>=3
              for t in x["targets"] if t["piece"] in PIECES}
        counts.update(keys)
    return sorted(counts.items(),key=lambda x:(-x[1],x[0]))

def evaluate(board, engine):
    roots,n=search(engine,board,ROOT_NODES)
    u=roots[0]["uci"]
    move=chess.Move.from_uci(u)
    child=board.copy(stack=True)
    child.push(move)
    record={"fen":board.fen(en_passant="fen"),"candidate":u,
            "history":[m.uci() for m in board.move_stack],
            "root_calls":1,"root_reported_nodes":n}
    if child.is_game_over(claim_draw=False):
        return {**record,"eligible":False,"reason":"terminal"}
    initial,n=search(engine,child,INITIAL_NODES,3)
    record["root_calls"]+=1
    record["root_reported_nodes"]+=n
    initial_lines=[line(board,[u]+r["pv"],HORIZON) for r in initial]
    support=target_support(initial_lines)
    record["initial_replies"]=[r["uci"] for r in initial]
    if len(initial_lines)<2 or not support or support[0][1]<2:
        return {**record,"eligible":False,"reason":"no_recurrent_target"}
    (square,piece),count=support[0]
    legal=sorted(m.uci() for m in child.legal_moves)
    pool=[v for v in legal if v not in record["initial_replies"]]
    if not pool:
        return {**record,"eligible":False,"reason":"no_unseen_replies"}
    k=min(K,len(pool))
    infos=engine.analyse(child,chess.engine.Limit(nodes=SCREEN_NODES),
                         multipv=min(SHORTLIST,len(pool)),
                         root_moves=[chess.Move.from_uci(v) for v in pool],
                         game=object(),info=chess.engine.INFO_ALL)
    if isinstance(infos,dict): infos=[infos]
    shortlist=[r["pv"][0].uci() for r in infos]
    if len(shortlist)!=min(SHORTLIST,len(pool)) or len(set(shortlist))!=len(shortlist) or not set(shortlist)<=set(pool):
        raise ValueError("RELEVANCE_BAD_SHORTLIST")
    screen_reported=max(r.get("nodes",0) for r in infos)
    ranked=rank_target_replies(board,u,square,PIECES[piece],record["initial_replies"])
    features={r["reply"]:tuple(-v for v in r["features"]) for r in ranked}
    indices={v:i for i,v in enumerate(shortlist)}
    structural_order=sorted(shortlist,key=lambda v:(features[v],indices[v]))
    engine_selected=shortlist[:k]
    hybrid_selected=relevance_gated_selection(shortlist,structural_order,k)
    # Both decisions above precede acquisition of the full reference set.
    probes=[execute_probe(board,child,move,chess.Move.from_uci(v),PROBE_NODES,engine)
            for v in legal]
    truth=audit(probes,legal,action=None,square=square,piece=piece,horizon=HORIZON,margin_cp=MARGIN)
    marked={r["reply"] for r in truth["competitive_full_nonwitness"]}&set(pool)
    nonwitness={r["reply"] for r in truth["rows"] if r["state"]=="NOT_OBSERVED_FULL"}&set(pool)
    return {**record,"eligible":True,"target":[square,piece],"support":count,
            "initial_count":len(initial_lines),"unanimous":count==len(initial_lines),
            "pool_size":len(pool),"shortlist":shortlist,"k":k,
            "engine_selected":engine_selected,"hybrid_selected":hybrid_selected,
            "engine_hits":len(set(engine_selected)&marked),
            "hybrid_hits":len(set(hybrid_selected)&marked),
            "engine_nonwitness":len(set(engine_selected)&nonwitness),
            "hybrid_nonwitness":len(set(hybrid_selected)&nonwitness),
            "marked_pool":len(marked),"marked_shortlist":len(marked&set(shortlist)),
            "uniform_pool_probability":uniform_detection_probability(len(pool),len(marked),k),
            "uniform_shortlist_probability":uniform_detection_probability(len(shortlist),len(marked&set(shortlist)),k),
            "requested_nodes_per_policy":SCREEN_NODES+k*PROBE_NODES,
            "screen_reported_nodes":screen_reported,"reference_calls":len(probes),
            "reference_reported_nodes":sum(p["reported_nodes"] for p in probes),
            "audit":truth,"probes":probes,"rank_features":ranked}

def run(args):
    sessions=NativeEngineSessions(args.stockfish,evaluation_profile("nnue",args.nnue))
    cases=[]
    with sessions.session() as (engine,provenance):
        for game,ply,board in cohort():
            r=evaluate(board,engine)
            r.update(game=game,ply=ply)
            cases.append(r)
            print("RELEVANCE_CASE",json.dumps({k:v for k,v in r.items() if k not in ("audit","probes","history","rank_features")},ensure_ascii=False),flush=True)
    eligible=[r for r in cases if r["eligible"]]
    summary={"roots":len(cases),"eligible":len(eligible),
             "unanimous":sum(r["unanimous"] for r in eligible),
             "detectable_pool":sum(r["marked_pool"]>0 for r in eligible),
             "detectable_shortlist":sum(r["marked_shortlist"]>0 for r in eligible),
             "different_selections":sum(set(r["engine_selected"])!=set(r["hybrid_selected"]) for r in eligible),
             "engine_detected":sum(r["engine_hits"]>0 for r in eligible),
             "hybrid_detected":sum(r["hybrid_hits"]>0 for r in eligible),
             "engine_total_hits":sum(r["engine_hits"] for r in eligible),
             "hybrid_total_hits":sum(r["hybrid_hits"] for r in eligible),
             "engine_nonwitness":sum(r["engine_nonwitness"] for r in eligible),
             "hybrid_nonwitness":sum(r["hybrid_nonwitness"] for r in eligible),
             "random_pool_expected_detected":sum(r["uniform_pool_probability"] for r in eligible),
             "random_shortlist_expected_detected":sum(r["uniform_shortlist_probability"] for r in eligible),
             "actual_engine_calls":sum(r["root_calls"] for r in cases)+len(eligible)+sum(r["reference_calls"] for r in eligible),
             "actual_reported_nodes":sum(r["root_reported_nodes"] for r in cases)+sum(r["screen_reported_nodes"]+r["reference_reported_nodes"] for r in eligible)}
    Path(args.output).write_text(json.dumps({"summary":summary,"provenance":provenance,"cases":cases},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("RELEVANCE_SUMMARY",json.dumps(summary),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--stockfish",required=True)
    p.add_argument("--nnue",required=True)
    p.add_argument("--output",default="relevance-receipt.json")
    run(p.parse_args())
