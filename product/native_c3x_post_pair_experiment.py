"""Paired acquisition-method diagnostic on the exact frozen specificity receipt.

No new candidate/reply selection. Recreate the archived cohort, validate the
original receipt and compare the old forced search with a fresh post-pair
unrestricted search at the same requested nodes. Neither is a gold standard.
"""
import argparse
import hashlib
import json
from pathlib import Path
from collections import Counter
import chess
from c3x_analysis_application import NativeEngineSessions
from c3x_explain_two_moves import board_from_history,evaluation_profile
from c3x_post_reply_probe import post_reply_probe
from c3x_effect_trajectory import trajectory,recurring_effects
from c3x_matched_effects import paired_effects,score_gap
from c3x_contrast_profiles import contrast_profiles

COHORT_SHA="6179b6003a58132a092a5a4e8d4682cc1660d16f4d6e188496827eb967d090a4"
RECEIPT_SHA="c87dd63a4f150472f884ded95ceacc0dc5794b6d1e40f422e72e171103cea7ec"
NODES=40000
HORIZON=8

def load(path,expected):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError("POST_PAIR_INPUT_HASH")
    return json.loads(raw)

def compare_score(old,new):
    if new is None:return None
    return score_gap(new,old)

def run(args):
    cohort=load(args.cohort,COHORT_SHA)
    archived=load(args.receipt,RECEIPT_SHA)
    if archived["source_cohort_sha256"]!=COHORT_SHA:
        raise ValueError("POST_PAIR_WRONG_COHORT")
    positions={r["game_hash"]:r for r in cohort["positions"]}
    if len(positions)!=len(cohort["positions"]) or set(positions)!={r["game_hash"] for r in archived["cases"]}:
        raise ValueError("POST_PAIR_CASE_IDENTITY")
    sessions=NativeEngineSessions(args.stockfish,evaluation_profile("nnue",args.nnue))
    cases=[];counts=Counter();gaps=[];profiles=Counter()
    with sessions.session() as (engine,provenance):
        for oldcase in archived["cases"]:
            key=oldcase["game_hash"]
            row=positions[key]
            board=board_from_history(row["fen"],row["history"])
            record={"game_hash":key,"ply":row["ply"],"event":row["event"],"branches":[]}
            if not oldcase.get("branches"):
                record["reason"]=oldcase.get("reason","no_archived_branches")
                cases.append(record);continue
            menu=oldcase["menu"]
            for branch in oldcase["branches"]:
                u=branch["uci"];a=chess.Move.from_uci(u)
                child=board.copy(stack=True);child.push(a)
                if [p["reply"] for p in branch["probes"]]!=menu:
                    raise ValueError("POST_PAIR_MENU")
                b={"uci":u,"probes":[]}
                for op in branch["probes"]:
                    r=op["reply"];old=op["probe"]
                    if old["line"]["uci"][:2]!=[u,r] or old["nodes_requested"]!=NODES:
                        raise ValueError("POST_PAIR_OLD_PROBE")
                    # Recompute the old path rather than trusting its complete flag.
                    ot=trajectory(board,old["line"]["uci"],HORIZON)
                    if ot!=op["trajectory"]:raise ValueError("POST_PAIR_OLD_TRAJECTORY")
                    new=post_reply_probe(board,child,a,chess.Move.from_uci(r),NODES,engine)
                    nt=trajectory(board,new["line"]["uci"],HORIZON)
                    counts["paths"]+=1;counts["old_full"]+=ot["complete"];counts["new_full"]+=nt["complete"]
                    counts["both_full"]+=ot["complete"] and nt["complete"]
                    counts["rescued"]+=not ot["complete"] and nt["complete"]
                    counts["lost"]+=ot["complete"] and not nt["complete"]
                    counts["new_terminal"]+=new["terminal"] is not None
                    counts["new_calls"]+=new["engine_calls"];counts["new_reported_nodes"]+=new["reported_nodes"]
                    counts["old_bound"]+=old["forced_reply_score"]["bound"]!="none"
                    counts["new_bound"]+=new["post_pair_score"] is not None and new["post_pair_score"]["bound"]!="none"
                    gap=compare_score(old["forced_reply_score"],new["post_pair_score"])
                    if gap is not None:gaps.append(abs(gap))
                    b["probes"].append({"reply":r,"old_complete":ot["complete"],
                                        "old_bound":old["forced_reply_score"]["bound"],
                                        "new":new,"trajectory":nt,"cp_gap_new_minus_old":gap})
                record["branches"].append(b)
            bs=record["branches"]
            if len(bs)!=3:raise ValueError("POST_PAIR_BRANCH_COUNT")
            old_full=[i for i in range(len(menu)) if all(b["probes"][i]["old_complete"] for b in bs)]
            new_full=[i for i in range(len(menu)) if all(b["probes"][i]["trajectory"]["complete"] for b in bs)]
            counts["old_eligible"]+=len(old_full)>=2
            counts["new_eligible"]+=len(new_full)>=2
            record["old_full_replies"]=[menu[i] for i in old_full]
            record["new_full_replies"]=[menu[i] for i in new_full]
            record["profiles"]={}
            for label,i,j in [("top_vs_second",0,1),("top_vs_random",0,2),("random_vs_second",2,1)]:
                pairs=[{"reply":r,"contrast":paired_effects(bs[i]["probes"][k]["trajectory"],
                                                           bs[j]["probes"][k]["trajectory"])}
                       for k,r in enumerate(menu)]
                prof=contrast_profiles(pairs)
                record["profiles"][label]=prof
                for p in prof["profiles"]:profiles[label+":"+p["status"]]+=1
            if len(new_full)>=2:
                for i,b in enumerate(bs):
                    recurring=recurring_effects([b["probes"][k] for k in new_full])
                    b["recurring"]=recurring["recurring"]
                    counts["new_recurring_"+("top","second","random")[i]]+=bool(b["recurring"])
            cases.append(record)
    counts["cp_comparable"]=len(gaps)
    counts["cp_abs_gap_ge_30"]=sum(g>=30 for g in gaps)
    counts["cp_abs_gap_ge_100"]=sum(g>=100 for g in gaps)
    counts["cp_abs_gap_median"]=sorted(gaps)[len(gaps)//2] if gaps else None
    result={"summary":dict(counts),"profiles":dict(profiles),"provenance":provenance,
            "source_cohort_sha256":COHORT_SHA,"source_receipt_sha256":RECEIPT_SHA,"cases":cases}
    Path(args.output).write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("POST_PAIR_SUMMARY",json.dumps(result["summary"]),flush=True)
    print("POST_PAIR_PROFILES",json.dumps(result["profiles"]),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--stockfish",required=True);p.add_argument("--nnue",required=True)
    p.add_argument("--cohort",required=True);p.add_argument("--receipt",required=True)
    p.add_argument("--output",default="post-pair-receipt.json")
    run(p.parse_args())
