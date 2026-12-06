"""Finite search value of a legal plan opportunity, independently of existence.

Reuses the exact prior 16-root receipt/cohort. Preselected candidate-specific
reply union of engine first and Maia1800 first; events fixed in advance.
Compare one unrestricted own search with a restricted search over all
legal actions satisfying the event. Same root and requested budget.
"""
import argparse
import json
from pathlib import Path
from collections import Counter
import chess
import chess.engine
from c3x_explain_two_moves import board_from_history,evaluation_profile
from c3x_analysis_application import NativeEngineSessions
from c3x_assistant import search
from c3x_legal_affordances import reply_affordances
from c3x_value_backup import score_interval,preference,reply_tree,Value
from c3x_origin_recovery_audit import load,RECEIPT_SHA,COHORT_SHA

NODES=40000
EVENTS=("strict_recapture","check")
MARGIN=.10

def restricted(engine,board,legal,nodes):
    moves=[chess.Move.from_uci(u) for u in legal]
    if not moves or len(set(moves))!=len(moves) or any(m not in board.legal_moves for m in moves):
        raise ValueError("PLAN_VALUE_LEGAL_SET")
    rows=engine.analyse(board,chess.engine.Limit(nodes=nodes),multipv=1,root_moves=moves,
                        game=object(),info=chess.engine.INFO_ALL)
    if isinstance(rows,dict):rows=[rows]
    if len(rows)!=1:raise ValueError("PLAN_VALUE_MULTIPV")
    i=rows[0];pv=i.get("pv",[])
    if not pv or pv[0] not in moves or "score" not in i:raise ValueError("PLAN_VALUE_PV")
    # Verify entire returned sequence, not just first move.
    child=board.copy(stack=True)
    for m in pv:
        if child.is_game_over(claim_draw=False) or m not in child.legal_moves:
            raise ValueError("PLAN_VALUE_ILLEGAL_PV")
        child.push(m)
    sc=i["score"].pov(board.turn)
    lo,hi=bool(i.get("lowerbound")),bool(i.get("upperbound"))
    if i["score"].turn!=board.turn:lo,hi=hi,lo
    return {"uci":pv[0].uci(),"pv":[m.uci() for m in pv],
            "cp":sc.score(),"mate":sc.mate(),
            "bound":"both" if lo and hi else "lower" if lo else "upper" if hi else "none",
            "depth":i.get("depth")},i.get("nodes",0)

def evaluate(board,case,engine):
    counts=Counter();out={"branches":[]}
    for z in case["branches"]:
        a=chess.Move.from_uci(z["uci"]);child=board.copy(stack=True);child.push(a)
        exact=reply_affordances(board,a)
        selected=list(dict.fromkeys(z["engine_order"][:1]+z["maia_1800_order"][:1]))
        # Same forced-reply convention for the finite tree backup:
        # use only the original first-stage 40k receipts, not suffix scores.
        scores={p["reply"]:p["adaptive"]["attempts"][0]["receipt"]["forced_reply_score"] for p in z["paths"]}
        backup=reply_tree(scores,exact["replies"],board.ply()+1,MARGIN)
        branch={"candidate":a.uci(),"backup":backup,"probes":[]}
        for r in selected:
            after=child.copy(stack=True);after.push_uci(r)
            row=exact["replies"][r]
            if row["terminal"] is not None:
                counts["terminal_pairs"]+=1
                continue
            rows,n=search(engine,after,NODES);base=rows[0]
            counts["calls"]+=1;counts["reported_nodes"]+=n;counts["pairs"]+=1
            p={"reply":r,"unrestricted":base,"events":{}}
            for event in EVENTS:
                witnesses=row["witnesses"][event]
                counts[event+"_eligible_pairs"]+=1
                if not witnesses:
                    counts[event+"_unavailable"]+=1
                    p["events"][event]={"status":"NO_LEGAL_WITNESS"}
                    continue
                if base["uci"] in witnesses:
                    # Same search already selected a satisfying action.
                    result=base;source="UNRESTRICTED_WITNESS"
                else:
                    result,n=restricted(engine,after,witnesses,NODES)
                    counts["calls"]+=1;counts["reported_nodes"]+=n
                    source="RESTRICTED_SEARCH"
                delta=preference(score_interval(base,after.ply()),score_interval(result,after.ply()),MARGIN)
                counts[event+"_"+source]+=1
                counts[event+"_"+delta["status"]]+=1
                p["events"][event]={"status":"OBSERVED_LEGAL_OPPORTUNITY","witness_count":len(witnesses),
                    "source":source,"restricted":result,"value_comparison":delta}
            branch["probes"].append(p)
        out["branches"].append(branch)
    if len(out["branches"])==2:
        a,b=[z["backup"] for z in out["branches"]]
        out["retained_preference"]=preference(Value(**a["sampled"]),Value(**b["sampled"]),MARGIN)
        out["unsearched_preference"]=preference(Value(**a["with_unsearched"]),Value(**b["with_unsearched"]),MARGIN)
        counts["retained_"+out["retained_preference"]["status"]]+=1
        counts["unsearched_"+out["unsearched_preference"]["status"]]+=1
    return out,counts

def run(args):
    old=load(args.receipt,RECEIPT_SHA);cohort=load(args.cohort,COHORT_SHA)
    if old["cohort_sha256"]!=COHORT_SHA:raise ValueError("PLAN_VALUE_COHORT")
    positions={r["game_hash"]:r for r in cohort["positions"]}
    if set(positions)!={r["game_hash"] for r in old["cases"]}:raise ValueError("PLAN_VALUE_CASES")
    sessions=NativeEngineSessions(args.stockfish,evaluation_profile("nnue",args.nnue))
    cases=[];counts=Counter()
    with sessions.session() as (engine,provenance):
        for c in old["cases"]:
            if len(c["branches"])!=2:continue
            r=positions[c["game_hash"]]
            b=board_from_history(r["fen"],r["history"])
            x,n=evaluate(b,c,engine);counts.update(n)
            x["game_hash"]=r["game_hash"];cases.append(x)
    result={"summary":{"roots":len(cases),**counts},"cases":cases,
            "engine_provenance":provenance,"source_receipt_sha256":RECEIPT_SHA,
            "scope":"exposed diagnostic; best observed restricted versus unrestricted finite search; 10pp expected-score margin, no true value/causal claim"}
    Path(args.output).write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("PLAN_VALUE_SUMMARY",json.dumps(result["summary"]),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--stockfish",required=True);p.add_argument("--nnue",required=True)
    p.add_argument("--receipt",required=True);p.add_argument("--cohort",required=True)
    p.add_argument("--output",default="plan-value-receipt.json")
    run(p.parse_args())
