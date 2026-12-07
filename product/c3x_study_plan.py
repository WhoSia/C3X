"""Single-candidate contingent plan using existing native two-layer tree.

Uses fixed depth, not a hard node or time cap. Root player and opponent
branches use the same configured engine. No universal plan guarantee.
"""
import json
import chess
from c3x_request_contracts import assistant_request
from c3x_recursive_strategy import tree_for_root
from c3x_single_recommendation import plan_scope,common_consequences
from c3x_assistant import line

def plan_request(raw):
    if not isinstance(raw,bytes) or len(raw)>4096:raise ValueError("STUDY_PLAN_SIZE")
    d=json.loads(raw.decode("utf-8"))
    if not isinstance(d,dict) or not {"fen","candidate"}<=set(d) or set(d)-{"fen","history","candidate"}:
        raise ValueError("STUDY_PLAN_FIELDS")
    req,b=assistant_request(json.dumps({**{k:v for k,v in d.items() if k!="candidate"},"manual":d["candidate"]}).encode())
    if not isinstance(d["candidate"],str):raise ValueError("STUDY_PLAN_MOVE")
    return req,b,chess.Move.from_uci(d["candidate"])

def study_plan(board,move,engine):
    tree=tree_for_root(board,move,engine,k=2,depth=8)
    paths,coverage=plan_scope(board,tree)
    result=common_consequences(board,paths)
    compact=[]
    for p in paths:
        l=line(board,p["trace"],5);l.pop("frames",None)
        compact.append({"line":l,"terminal":p["terminal"],"result":p["result"] if p["terminal"] else None})
    ledger=tree["source_work_estimate"]
    return {"schema":"c3x-study-plan-v1","fen":board.fen(en_passant="fen"),"candidate":move.uci(),"san":board.san(move),
            "coverage":coverage,"paths":compact,"consequences":result,
            "engine_calls":ledger["opponent_queries"]+ledger["player_queries"],
            "reported_nodes":ledger["opponent_multipv_nodes_estimate"]+ledger["player_nodes"],
            "scope":{"opponent_layers":2,"opponent_top_k":2,"depth":8,"max_search_calls":9,
                     "node_cap":False,"all_replies_covered":all(x["legal"]==x["sampled"] for x in coverage),
                     "same_engine_selects_both_sides":True,"causal_explanation_validated":False,
                     "learner_transfer_validated":False}}
