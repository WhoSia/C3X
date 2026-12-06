"""Native same-ceiling acquisition comparison on the exact archived 207 pairs.

Actual calls for each policy; no oracle choosing best of unseen paths.
The 80k baseline spends its budget in one forced search. Adaptive spends
40k then, only for a short PV, 40k from the post-pair root. Regret diagnostics
use forced-search scores only (never mix search-root conventions).
"""
import argparse
import json
from collections import Counter
from pathlib import Path
import chess
from c3x_analysis_application import NativeEngineSessions
from c3x_explain_two_moves import board_from_history,evaluation_profile
from c3x_focused_probe import execute_probe
from c3x_post_reply_probe import post_reply_probe
from c3x_adaptive_acquisition import AcquisitionPolicy,acquire
from c3x_reply_regret import regret_profile
from native_c3x_post_pair_experiment import load,COHORT_SHA,RECEIPT_SHA

POLICY=AcquisitionPolicy()
MARGIN=30

def paired_status(profile):
    return {r["reply"]:r["status"] for r in profile["rows"]}

def analyze_case(board,oldcase,engine):
    if not oldcase.get("branches"):
        return {"reason":oldcase.get("reason","no_branches"),"branches":[]}
    out={"menu":oldcase["menu"],"branches":[]}
    for branch in oldcase["branches"]:
        u=branch["uci"];a=chess.Move.from_uci(u)
        child=board.copy(stack=True);child.push(a)
        b={"uci":u,"pairs":[]}
        if [p["reply"] for p in branch["probes"]]!=out["menu"]:
            raise ValueError("ADAPTIVE_MENU")
        for op in branch["probes"]:
            r=op["reply"];reply=chess.Move.from_uci(r)
            def forced(n):
                return execute_probe(board,child,a,reply,n,engine)
            def suffix(n):
                return post_reply_probe(board,child,a,reply,n,engine)
            baseline=forced(POLICY.ceiling)
            adaptive=acquire(POLICY,forced,suffix)
            b["pairs"].append({"reply":r,"baseline":baseline,"adaptive":adaptive,
                               "baseline_complete":len(baseline["line"]["uci"])>=POLICY.horizon})
        b["regret_80k"]=regret_profile({p["reply"]:p["baseline"]["forced_reply_score"] for p in b["pairs"]},MARGIN)
        b["regret_40k"]=regret_profile({p["reply"]:p["adaptive"]["attempts"][0]["receipt"]["forced_reply_score"] for p in b["pairs"]},MARGIN)
        out["branches"].append(b)
    return out

def summarize(cases):
    counts=Counter()
    for c in cases:
        bs=c["branches"]
        if not bs:continue
        counts["roots_with_branches"]+=1
        base_full=adapt_full=0
        for i in range(len(c["menu"])):
            base_full+=all(b["pairs"][i]["baseline_complete"] for b in bs)
            adapt_full+=all(b["pairs"][i]["adaptive"]["complete"] for b in bs)
        counts["baseline_complete_triples"]+=base_full
        counts["adaptive_complete_triples"]+=adapt_full
        counts["baseline_eligible_roots"]+=base_full>=2
        counts["adaptive_eligible_roots"]+=adapt_full>=2
        for b in bs:
            for p in b["pairs"]:
                a,z=p["adaptive"],p["baseline"]
                x,y=p["baseline_complete"],a["complete"]
                counts["paths"]+=1;counts["baseline_full"]+=x;counts["adaptive_full"]+=y
                counts["adaptive_only_full"]+=y and not x
                counts["baseline_only_full"]+=x and not y
                counts["baseline_calls"]+=z["engine_calls"];counts["adaptive_calls"]+=a["engine_calls"]
                counts["baseline_requested"]+=z["nodes_requested"];counts["adaptive_requested"]+=a["requested_nodes"]
                counts["baseline_reported"]+=z["reported_nodes"];counts["adaptive_reported"]+=a["reported_nodes"]
                counts["retry_paths"]+=len(a["attempts"])>1
            r40,r80=paired_status(b["regret_40k"]),paired_status(b["regret_80k"])
            if not r40 or not r80:
                counts["regret_non_cp_branches"]+=1
                continue
            counts["regret_comparable_branches"]+=1
            for r in r40:
                counts["regret_status_pairs"]+=1
                counts["regret_status_agreement"]+=r40[r]==r80[r]
                counts["regret_40k_"+r40[r]]+=1
                counts["regret_80k_"+r80[r]]+=1
        if len(bs)>=2:
            a,b=map(lambda x:paired_status(x["regret_80k"]),bs[:2])
            for r in set(a)&set(b):
                counts["top_second_numeric_shared_replies"]+=1
                counts["top_second_both_within_margin"]+=a[r]==b[r]=="WITHIN_MARGIN"
                counts["top_second_either_outside_margin"]+="OUTSIDE_MARGIN" in (a[r],b[r])
    return dict(counts)

def run(args):
    cohort=load(args.cohort,COHORT_SHA);old=load(args.receipt,RECEIPT_SHA)
    if old["source_cohort_sha256"]!=COHORT_SHA:raise ValueError("ADAPTIVE_COHORT")
    rows={r["game_hash"]:r for r in cohort["positions"]}
    if set(rows)!={r["game_hash"] for r in old["cases"]}:raise ValueError("ADAPTIVE_CASES")
    sessions=NativeEngineSessions(args.stockfish,evaluation_profile("nnue",args.nnue))
    cases=[]
    with sessions.session() as (engine,provenance):
        for case in old["cases"]:
            row=rows[case["game_hash"]]
            b=board_from_history(row["fen"],row["history"])
            r=analyze_case(b,case,engine)
            r["game_hash"]=row["game_hash"];r["ply"]=row["ply"];cases.append(r)
    result={"summary":summarize(cases),"provenance":provenance,"cases":cases,
            "source_cohort_sha256":COHORT_SHA,"source_receipt_sha256":RECEIPT_SHA,
            "scope":"same requested ceiling, not equal consumed work; archived diagnostic cohort; regret relative to sampled forced reports"}
    Path(args.output).write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("ADAPTIVE_SUMMARY",json.dumps(result["summary"]),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--stockfish",required=True);p.add_argument("--nnue",required=True)
    p.add_argument("--cohort",required=True);p.add_argument("--receipt",required=True)
    p.add_argument("--output",default="adaptive-acquisition-receipt.json")
    run(p.parse_args())
