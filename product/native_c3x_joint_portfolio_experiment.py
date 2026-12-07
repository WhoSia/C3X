"""Recover R65 on candidate-specific legal reply support.

Four hash-selected exposed policy roots; all legal own moves scored at
10k and 20k on pre-existing top engine/Maia reply union. Unsearched
reply upper mass comes from exact legal joint witness enumeration.
No model fitting, new independent sample or semantic preference claim.
"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
import chess
from c3x_explain_two_moves import board_from_history,evaluation_profile
from c3x_analysis_application import NativeEngineSessions
from c3x_assistant import search
from c3x_effect_trajectory import measure
from c3x_origin_recovery_audit import load,RECEIPT_SHA,COHORT_SHA
from c3x_joint_portfolio import GOALS,portfolios,aggregate,relation

BUDGETS=(10000,20000)
SALT="C40|portfolio|20261207|"

def masks(board):
    color=board.turn;before=measure(board,color);out={}
    for m in sorted(board.legal_moves,key=lambda x:x.uci()):
        b=board.copy(stack=True);b.push(m);after=measure(b,color)
        flags=(board.is_capture(m),board.gives_check(m),
               after["own.center_attacks"]>before["own.center_attacks"],
               after["own.nonpawn_destinations"]-before["own.nonpawn_destinations"]>=3)
        out[m.uci()]=sum(1<<i for i,v in enumerate(flags) if v)
    return out

def evaluate(b,case,engine):
    out={"game_hash":case["game_hash"],"branches":[]};counts=Counter()
    for z in case["branches"]:
        child=b.copy(stack=True);child.push_uci(z["uci"])
        selected=set(z["engine_order"][:1]+z["maia_1800_order"][:1])
        replies={};details={}
        for r in sorted(child.legal_moves,key=lambda m:m.uci()):
            after=child.copy(stack=True);after.push(r);u=r.uci()
            counts["legal_replies"]+=1
            if after.is_game_over(claim_draw=False):
                replies[u]=None;counts["terminal"]+=1;continue
            ms=masks(after);counts["legal_actions"]+=len(ms)
            tables=None
            if u in selected:
                tables=[]
                counts["evaluated_replies"]+=1
                for budget in BUDGETS:
                    table={}
                    for own in ms:
                        rr,n=search(engine,after,budget,forced=chess.Move.from_uci(own))
                        if len(rr)!=1 or rr[0]["uci"]!=own:raise ValueError("PORTFOLIO_FORCED")
                        table[own]=rr[0]
                        counts["searches"]+=1;counts["nodes"]+=n
                        counts["nonexact_reports"]+=rr[0]["cp"] is None or rr[0]["bound"]!="none"
                    tables.append(table)
                counts["evaluated_actions"]+=len(ms)
                details[u]={"masks":ms,"scores":tables}
            replies[u]=portfolios(ms,tables)
        policies={k:aggregate(z["policies"][k],replies) for k in ("uniform_full","maia_1800")}
        out["branches"].append({"candidate":z["uci"],"replies":replies,"evaluated":details,"policies":policies})
    a,c=out["branches"]
    for policy in a["policies"]:
        for g,x in a["policies"][policy].items():
            y=c["policies"][policy][g]
            key=policy+("_joint" if int(g).bit_count()>1 else "_single")
            counts[key+"_comparisons"]+=1
            counts[key+"_resolved"]+=relation(x,y)!="UNRESOLVED"
    return out,counts

def run(args):
    old=load(args.receipt,RECEIPT_SHA);cohort=load(args.cohort,COHORT_SHA)
    if old["cohort_sha256"]!=COHORT_SHA:raise ValueError("PORTFOLIO_LINEAGE")
    records={r["game_hash"]:r for r in cohort["positions"]}
    selected=sorted([c for c in old["cases"] if len(c["branches"])==2],key=lambda c:hashlib.sha256((SALT+c["game_hash"]).encode()).hexdigest())[:4]
    counts=Counter();cases=[]
    sessions=NativeEngineSessions(args.stockfish,evaluation_profile("nnue",args.nnue))
    with sessions.session() as (engine,provenance):
        for case in selected:
            r=records[case["game_hash"]];b=board_from_history(r["fen"],r["history"])
            x,n=evaluate(b,case,engine);counts.update(n);cases.append(x)
            print("PORTFOLIO_CASE",case["game_hash"],json.dumps(n),flush=True)
    result={"summary":{"roots":len(cases),**counts},"goals":GOALS,"budgets":BUDGETS,
            "margin_cp":20,"cases":cases,"provenance":provenance,
            "scope":"same-action finite reported score affordability; shallow geometric/tactical goals; full policy mass, partial value evidence; no causal or learner claim"}
    Path(args.output).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print("JOINT_PORTFOLIO_SUMMARY",json.dumps(result["summary"]),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("stockfish","nnue","receipt","cohort","output"):p.add_argument("--"+k,required=True)
    run(p.parse_args())
