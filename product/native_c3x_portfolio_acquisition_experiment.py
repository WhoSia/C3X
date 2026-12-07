"""Matched-ceiling reply acquisition diagnostic on four other exposed roots.

Policies share cached deterministic forced-score receipts; selection only sees
legal masks and frozen Maia1800 probability. Distinct policies' nominal costs
are reported separately from actual union calls. Not independent executions.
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
from c3x_portfolio_acquisition import acquire,METHODS,JOINT
from c3x_joint_portfolio import relation

CAP=120

def evaluate(b,case,engine):
    result={"game_hash":case["game_hash"],"branches":[]};counts=Counter()
    for z in case["branches"]:
        child=b.copy(stack=True);child.push_uci(z["uci"])
        boards={};ms={}
        for r in sorted(child.legal_moves,key=lambda m:m.uci()):
            after=child.copy(stack=True);after.push(r);u=r.uci()
            boards[u]=after
            ms[u]=None if after.is_game_over(claim_draw=False) else masks(after)
        counts["legal_replies"]+=len(ms)
        counts["legal_actions"]+=sum(len(x) for x in ms.values() if x is not None)
        cache={}
        def query(r):
            if r in cache:return cache[r]
            tables=[]
            for budget in BUDGETS:
                table={}
                for u in ms[r]:
                    rows,n=search(engine,boards[r],budget,forced=chess.Move.from_uci(u))
                    if len(rows)!=1 or rows[0]["uci"]!=u:raise ValueError("ACQUISITION_FORCED")
                    table[u]=rows[0]
                    counts["actual_searches"]+=1;counts["actual_nodes"]+=n
                    counts["nonexact_reports"]+=rows[0]["cp"] is None or rows[0]["bound"]!="none"
                tables.append(table)
            cache[r]=tables
            return tables
        p=z["policies"]["maia_1800"]
        methods={m:acquire(p,ms,m,CAP,query) for m in METHODS}
        result["branches"].append({"candidate":z["uci"],"methods":methods,"policy":p,"masks":ms,"evaluated":cache})
    return result,counts

def summarize(cases,counts):
    out={"roots":len(cases),**counts,"methods":{}}
    for m in METHODS:
        rows=[b["methods"][m] for c in cases for b in c["branches"]]
        resolved=sum(relation(c["branches"][0]["methods"][m]["portfolio"][g],
                              c["branches"][1]["methods"][m]["portfolio"][g])!="UNRESOLVED" for c in cases for g in JOINT)
        out["methods"][m]={"action_pairs":sum(r["spent_action_pairs"] for r in rows),
            "requested_nodes":sum(r["spent_action_pairs"] for r in rows)*sum(BUDGETS),
            "blocks":sum(len(r["trace"]) for r in rows),
            "initial_width":sum(r["initial_joint_width"] for r in rows)/len(rows),
            "final_width":sum(r["final_joint_width"] for r in rows)/len(rows),
            "resolved_joint_comparisons":resolved}
    return out

def run(a):
    old=load(a.receipt,RECEIPT_SHA);cohort=load(a.cohort,COHORT_SHA)
    if old["cohort_sha256"]!=COHORT_SHA:raise ValueError("ACQUISITION_LINEAGE")
    records={r["game_hash"]:r for r in cohort["positions"]}
    selected=sorted([c for c in old["cases"] if len(c["branches"])==2],key=lambda c:hashlib.sha256((SALT+c["game_hash"]).encode()).hexdigest())[4:8]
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
            "scope":"exposed policy archive, different four roots from previous portfolio diagnostic; shared union cache, same requested ceiling not equal actual cost; no true-value or semantic claim"}
    Path(a.output).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print("PORTFOLIO_ACQUISITION_SUMMARY",json.dumps(result["summary"]),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("stockfish","nnue","receipt","cohort","output"):p.add_argument("--"+k,required=True)
    run(p.parse_args())
