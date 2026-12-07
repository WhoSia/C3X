"""Coupled comparison versus fixed-split adaptive acquisition, matched requested cost.
Last four historical policy roots; report actual node counts per policy too.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import chess
from c3x_analysis_application import NativeEngineSessions
from c3x_explain_two_moves import board_from_history,evaluation_profile
from c3x_assistant import search
from c3x_origin_recovery_audit import load,RECEIPT_SHA,COHORT_SHA
from native_c3x_joint_portfolio_experiment import masks,BUDGETS,SALT
from c3x_action_acquisition import acquire_actions,JOINT,width
from c3x_coupled_acquisition import acquire_comparison
from c3x_joint_portfolio import relation

CAP=90
CHECKPOINTS=(15,30,60,90)
ROOT_CHECKPOINTS=(30,60,120,180)

def evaluate(b,case,engine):
    counts=Counter();boards=[];masks_by_branch=[];policies=[];cache={}
    for z in case["branches"]:
        child=b.copy(stack=True);child.push_uci(z["uci"])
        bs={};ms={}
        for r in sorted(child.legal_moves,key=lambda m:m.uci()):
            after=child.copy(stack=True);after.push(r);u=r.uci()
            bs[u]=after;ms[u]=None if after.is_game_over(claim_draw=False) else masks(after)
        counts["legal_replies"]+=len(ms)
        counts["legal_actions"]+=sum(len(x) for x in ms.values() if x is not None)
        boards.append(bs);masks_by_branch.append(ms);policies.append(z["policies"]["maia_1800"])
    def query(i,r,u):
        key=(i,r,u)
        if key in cache:return cache[key]["reports"]
        reports=[];ns=[]
        for budget in BUDGETS:
            rows,n=search(engine,boards[i][r],budget,forced=chess.Move.from_uci(u))
            if len(rows)!=1 or rows[0]["uci"]!=u:raise ValueError("COUPLED_FORCED")
            reports.append(rows[0]);ns.append(n)
            counts["actual_searches"]+=1;counts["actual_nodes"]+=n
            counts["nonexact_reports"]+=rows[0]["cp"] is None or rows[0]["bound"]!="none"
        cache[key]={"reports":reports,"reported_nodes":sum(ns)}
        return reports
    fixed=[acquire_actions(p,m,"adaptive",CAP,lambda r,u,i=i:query(i,r,u),CHECKPOINTS) for i,(p,m) in enumerate(zip(policies,masks_by_branch))]
    total=sum(x["spent"] for x in fixed)
    coupled=acquire_comparison(policies,masks_by_branch,total,query,ROOT_CHECKPOINTS)
    if sum(coupled["spent"])!=total:raise ValueError("COUPLED_COST")
    def snap(a,b):
        return {"width":(width(a)+width(b))/2,"resolved":sum(relation(a[g],b[g])!="UNRESOLVED" for g in JOINT)}
    fixed_keys=[(i,t["reply"],t["action"]) for i,x in enumerate(fixed) for t in x["trace"]]
    coupled_keys=[(t["candidate_index"],t["reply"],t["action"]) for t in coupled["trace"]]
    result={"game_hash":case["game_hash"],"pair":[z["uci"] for z in case["branches"]],
        "fixed":{"branches":fixed,"spent":[x["spent"] for x in fixed],"final":snap(*(x["portfolio"] for x in fixed)),
                 "checkpoints":{str(k*2):snap(*(x["checkpoints"][str(k)]["portfolio"] for x in fixed)) for k in CHECKPOINTS if all(str(k) in x["checkpoints"] for x in fixed)},
                 "reported_nodes":sum(cache[k]["reported_nodes"] for k in fixed_keys)},
        "coupled":{**coupled,"reported_nodes":sum(cache[k]["reported_nodes"] for k in coupled_keys)},
        "policies":policies,"masks":masks_by_branch,
        "evaluated":[{"candidate_index":i,"reply":r,"action":u,**v} for (i,r,u),v in sorted(cache.items())]}
    return result,counts

def summarize(cases,counts):
    out={"roots":len(cases),**counts,"methods":{}}
    for m in ("fixed","coupled"):
        rows=[c[m] for c in cases]
        pairs=sum(sum(r["spent"]) for r in rows)
        out["methods"][m]={"action_pairs":pairs,"requested_nodes":pairs*sum(BUDGETS),
            "reported_nodes":sum(r["reported_nodes"] for r in rows),
            "final_width":sum(r["final"]["width"] for r in rows)/len(rows),
            "resolved_joint_comparisons":sum(r["final"]["resolved"] for r in rows),
            "checkpoint_mean_width":{str(k):sum(r["checkpoints"][str(k)]["width"] for r in rows)/len(rows) for k in ROOT_CHECKPOINTS if all(str(k) in r["checkpoints"] for r in rows)},
            "checkpoint_resolved":{str(k):sum(r["checkpoints"][str(k)]["resolved"] for r in rows) for k in ROOT_CHECKPOINTS if all(str(k) in r["checkpoints"] for r in rows)}}
    return out

def run(a):
    old=load(a.receipt,RECEIPT_SHA);cohort=load(a.cohort,COHORT_SHA)
    if old["cohort_sha256"]!=COHORT_SHA:raise ValueError("ACQUISITION_LINEAGE")
    records={r["game_hash"]:r for r in cohort["positions"]}
    selected=sorted([c for c in old["cases"] if len(c["branches"])==2],key=lambda c:hashlib.sha256((SALT+c["game_hash"]).encode()).hexdigest())[12:16]
    if len(selected)!=4:raise ValueError("ACQUISITION_COHORT")
    counts=Counter();cases=[]
    sessions=NativeEngineSessions(a.stockfish,evaluation_profile("nnue",a.nnue))
    with sessions.session() as (engine,provenance):
        for c in selected:
            r=records[c["game_hash"]];b=board_from_history(r["fen"],r["history"])
            x,n=evaluate(b,c,engine);counts.update(n);cases.append(x)
            print("ACQUISITION_CASE",c["game_hash"],json.dumps(n),flush=True)
    result={"summary":summarize(cases,counts),"cases":cases,"provenance":provenance,
            "budget_action_pairs_per_candidate":CAP,"budgets":BUDGETS,
            "scope":"last four exposed policy archive roots; equal action-pair count and requested nodes; actual per-policy reported nodes recorded; shared union cache; no true value claim"}
    Path(a.output).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print("COUPLED_ACQUISITION_SUMMARY",json.dumps(result["summary"]),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("stockfish","nnue","receipt","cohort","output"):p.add_argument("--"+k,required=True)
    run(p.parse_args())
