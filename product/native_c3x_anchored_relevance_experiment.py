"""Native relevance diagnostic on archived shared menus with per-candidate anchors.

Choose each new anchor by an unrestricted 40k child search, then evaluate it
using the same 40k forced-reply convention as the archived shared menu.
No menu is selected from the resulting regret labels.
"""
import argparse
import json
from collections import Counter
from pathlib import Path
import chess
from c3x_analysis_application import NativeEngineSessions
from c3x_explain_two_moves import board_from_history,evaluation_profile
from c3x_assistant import search
from c3x_focused_probe import execute_probe
from c3x_anchored_relevance import anchored_relevance,joint_relevance
from native_c3x_post_pair_experiment import load,COHORT_SHA,RECEIPT_SHA

NODES=40000
MARGIN=30

def run(args):
    cohort=load(args.cohort,COHORT_SHA)
    archived=load(args.receipt,RECEIPT_SHA)
    if archived["source_cohort_sha256"]!=COHORT_SHA:raise ValueError("ANCHOR_COHORT")
    positions={r["game_hash"]:r for r in cohort["positions"]}
    if set(positions)!={r["game_hash"] for r in archived["cases"]}:raise ValueError("ANCHOR_CASES")
    sessions=NativeEngineSessions(args.stockfish,evaluation_profile("nnue",args.nnue))
    cases=[];counts=Counter()
    with sessions.session() as (engine,provenance):
        for old in archived["cases"]:
            row=positions[old["game_hash"]]
            board=board_from_history(row["fen"],row["history"])
            case={"game_hash":row["game_hash"],"ply":row["ply"],"branches":[]}
            if not old.get("branches"):
                cases.append(case);continue
            for branch in old["branches"]:
                a=chess.Move.from_uci(branch["uci"])
                child=board.copy(stack=True);child.push(a)
                rows,n=search(engine,child,NODES)
                counts["screen_calls"]+=1;counts["reported_nodes"]+=n
                anchor=rows[0]["uci"]
                shared={p["reply"]:p["probe"]["forced_reply_score"] for p in branch["probes"]}
                if set(shared)!=set(old["menu"]) or any(p["probe"]["nodes_requested"]!=NODES for p in branch["probes"]):
                    raise ValueError("ANCHOR_MENU")
                extra={};probe=None
                counts["branches"]+=1
                if anchor in shared:
                    counts["anchor_in_menu"]+=1
                else:
                    counts["anchor_outside_menu"]+=1
                    probe=execute_probe(board,child,a,chess.Move.from_uci(anchor),NODES,engine)
                    extra[anchor]=probe["forced_reply_score"]
                    counts["anchor_calls"]+=probe["engine_calls"];counts["reported_nodes"]+=probe["reported_nodes"]
                result=anchored_relevance(shared,extra,MARGIN)
                for t in result["transitions"]:
                    counts["comparable_shared_replies"]+=1
                    counts["before_"+t["before"]["status"]]+=1
                    counts["after_"+t["after"]["status"]]+=1
                    counts["changed"]+=t["before"]["status"]!=t["after"]["status"]
                    counts["within_to_outside"]+=t["before"]["status"]=="WITHIN_MARGIN" and t["after"]["status"]=="OUTSIDE_MARGIN"
                case["branches"].append({"uci":a.uci(),"anchor":anchor,"screen":rows[0],
                                         "anchor_probe":probe,"relevance":result})
            for name,i,j in [("top_second",0,1),("top_random",0,2)]:
                joint=joint_relevance(case["branches"][i]["relevance"],case["branches"][j]["relevance"])
                case[name]=joint
                for r in joint:counts[name+"_"+r["joint_status"]]+=1
                counts[name+"_roots_with_both_within"]+=any(r["joint_status"]=="BOTH_WITHIN" for r in joint)
            cases.append(case)
    result={"summary":dict(counts),"cases":cases,"provenance":provenance,
            "source_cohort_sha256":COHORT_SHA,"source_receipt_sha256":RECEIPT_SHA,
            "scope":"archived menu plus one finite candidate-specific reply; not exhaustive minimax"}
    Path(args.output).write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("ANCHOR_SUMMARY",json.dumps(result["summary"]),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--stockfish",required=True);p.add_argument("--nnue",required=True)
    p.add_argument("--cohort",required=True);p.add_argument("--receipt",required=True)
    p.add_argument("--output",default="anchored-relevance-receipt.json")
    run(p.parse_args())
