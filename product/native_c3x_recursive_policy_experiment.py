"""Two-opponent-decision native diagnostic on exposed positions.

The root candidate is fixed, the first own continuation is the first move
returned by an unrestricted 40k search after the first reply. Two Maia
opponent decisions use conditional legal distributions. Remaining suffix
is one searched continuation, not a full stochastic model. Missing mass
and short paths stay unresolved. Compare against the one-reply PV model
as a sensitivity diagnostic, not an independent correctness benchmark.
"""
import argparse
import json
from pathlib import Path
from collections import Counter
import chess
from c3x_analysis_application import NativeEngineSessions
from c3x_explain_two_moves import evaluation_profile
from c3x_assistant import search,policy_check
from c3x_assistant_maia import MaiaPolicy,MODEL_SHA
from c3x_effect_trajectory import trajectory
from c3x_policy_effect_bounds import effect_bounds,event_set,difference,validate_policy
from c3x_recursive_policy_bounds import Branch,Leaf,tree_bounds
from native_c3x_mcp_diagnostic import B5,QC3

NODES=40000
ELO=1800
HORIZON=8
K=2

def event_leaf(t,event):
    if t is None or not t["complete"]:return Leaf(None)
    return Leaf(any(e["metric"]==event[0] and e["direction"]==event[1] and e["final_two_observed"] for e in t["effects"]))

def build_branch(board,candidate,engine,maia):
    child=board.copy(stack=True);child.push_uci(candidate)
    p=maia(child,ELO);order=policy_check(child,p);validate_policy(p)
    out={"candidate":candidate,"first_policy":p,"first_paths":{},"second":{},"calls":0,"nodes":0}
    for reply in order[:K]:
        after=child.copy(stack=True);after.push_uci(reply)
        prefix=[candidate,reply]
        if after.is_game_over(claim_draw=False):
            out["first_paths"][reply]=trajectory(board,prefix,HORIZON)
            continue
        rows,n=search(engine,after,NODES);out["calls"]+=1;out["nodes"]+=n
        pv=rows[0]["pv"]
        out["first_paths"][reply]=trajectory(board,prefix+pv,HORIZON)
        own=pv[0];after.push_uci(own)
        if after.is_game_over(claim_draw=False):continue
        q=maia(after,ELO);second_order=policy_check(after,q);validate_policy(q)
        menu=second_order[:K]
        # Retain baseline's second reply when present, separate from top two.
        if len(pv)>1 and pv[1] not in menu:menu.append(pv[1])
        paths={}
        for r2 in menu:
            last=after.copy(stack=True);last.push_uci(r2)
            seq=prefix+[own,r2]
            if not last.is_game_over(claim_draw=False):
                rows,n=search(engine,last,NODES);out["calls"]+=1;out["nodes"]+=n
                seq+=rows[0]["pv"]
            paths[r2]={"uci":seq[:HORIZON],"trajectory":trajectory(board,seq,HORIZON)}
        out["second"][reply]={"own_move":own,"policy":q,"paths":paths}
    return out

def recursive_event(b,event):
    kids={}
    for r,first in b["first_paths"].items():
        q=b["second"].get(r)
        if q is None:
            kids[r]=Leaf(None)
        else:
            kids[r]=Branch(q["policy"],{u:event_leaf(t["trajectory"],event) for u,t in q["paths"].items()})
    return tree_bounds(Branch(b["first_policy"],kids),max_depth=2)

def events(b):
    result=event_set(b["first_paths"])
    for q in b["second"].values():
        result|=event_set({r:p["trajectory"] for r,p in q["paths"].items()})
    return result

def evaluate(board,a,b,engine,maia):
    branches=[build_branch(board,u,engine,maia) for u in (a,b)]
    x,y=branches
    rows=[]
    for event in sorted(events(x)|events(y)):
        single=[effect_bounds(v["first_policy"],v["first_paths"],event) for v in branches]
        nested=[recursive_event(v,event) for v in branches]
        rows.append({"event":list(event),"single":single,"nested":nested,
                     "single_difference":difference(*single),"nested_difference":difference(*nested)})
    # Coverage is event-independent, including when no event is observed.
    nested_mass=[1-recursive_event(v,("__none__",1))["unresolved_mass"] for v in branches]
    return {"fen":board.fen(en_passant="fen"),"branches":branches,"events":rows,
            "nested_complete_mass":nested_mass,
            "engine_calls":sum(v["calls"] for v in branches),
            "reported_nodes":sum(v["nodes"] for v in branches)}

def run(args):
    maia=MaiaPolicy(args.maia_checkpoint)
    sessions=NativeEngineSessions(args.stockfish,evaluation_profile("nnue",args.nnue))
    cases=[]
    with sessions.session() as (engine,provenance):
        for fen,a,b in [(B5,"b7b5","b7b6"),(QC3,"a3c3","a3a7")]:
            cases.append(evaluate(chess.Board(fen),a,b,engine,maia))
    counts=Counter()
    for c in cases:
        counts["engine_calls"]+=c["engine_calls"];counts["reported_nodes"]+=c["reported_nodes"]
        for r in c["events"]:
            x,y=r["single_difference"]["direction"],r["nested_difference"]["direction"]
            counts["events"]+=1
            counts["single_resolved"]+=x!="UNRESOLVED"
            counts["nested_resolved"]+=y!="UNRESOLVED"
            counts["direction_changed"]+=x!=y
            counts["opposed"]+=x!="UNRESOLVED" and y!="UNRESOLVED" and x!=y
    result={"schema":"c3x-two-reply-policy-diagnostic-v1","summary":dict(counts),
            "cases":cases,"engine_provenance":provenance,"maia_checkpoint_sha256":MODEL_SHA,
            "scope":"two exposed positions; two opponent decision levels; deterministic own continuation and finite suffix; no causal or learner validation"}
    Path(args.output).write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("RECURSIVE_POLICY_SUMMARY",json.dumps({**counts,"nested_complete_mass":[c["nested_complete_mass"] for c in cases]}),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--stockfish",required=True);p.add_argument("--nnue",required=True)
    p.add_argument("--maia-checkpoint",required=True)
    p.add_argument("--output",default="recursive-policy-receipt.json")
    run(p.parse_args())
