"""Separate scalar sensitivity from channel semantics.

S1: exact signed mediator matching against frozen 40k ac1 receipt, ALL
15 roots recovered from original legal history, including no-hit arms.
S2: preregistered exposed diagnostic on moderate non-tied roots, common
30/40/50k neighbourhood, fixed signed doses independent of channel choice.
No claim of channel identification or generalization.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import chess
from c3x_c40_native_reciprocal_patch import inputs,source_history,require,sha
from c3x_nnue_readout_sanity import load
from c3x_reciprocal_patch import design,dot
from c3x_c40_scoped_search_patch import search,signature,compare

OLD_ZIP="8c02c629fbf39202d8dd5785596f395dc9ab0ce839cadd6df7ed47df9dc743f6"
BUDGETS=(30000,40000,50000)
DOSES=(-4000,-2000,2000,4000)
MAX_ABS_CP=1000
MIN_GAP_CP=10

def exact_gap(report,pair):
    rows={r["pv"][0]:r for r in report["rows"]}
    if set(rows)!=set(pair) or not all(r["kind"]=="cp" and r["bound"]=="none" for r in rows.values()):return None
    return rows[pair[0]]["score"]-rows[pair[1]]["score"]

def consistent(report,pair):
    gap=exact_gap(report,pair)
    return gap is not None and gap!=0 and report["best"]==pair[int(gap<0)]

def stratum(report,pair):
    g=exact_gap(report,pair)
    if g is None:return "CENSORED"
    if any(abs(r["score"])>=MAX_ABS_CP for r in report["rows"]):return "DECIDED"
    if not g:return "TIE"
    if abs(g)<MIN_GAP_CP:return "SMALL_GAP"
    if not consistent(report,pair):return "INCONSISTENT"
    return "MODERATE"

def stable(bases,arms,pair):
    if len(bases)!=len(BUDGETS) or len(arms)!=len(BUDGETS):raise ValueError("NEIGHBOURHOOD_SIZE")
    if any(not a["hits"] for a in arms):return "NO_HIT"
    if any(not consistent(r,pair) for r in [*bases,*arms]):return "CENSORED_OR_TIED_OR_INCONSISTENT"
    if len({b["best"] for b in bases})!=1:return "BASELINE_UNSTABLE"
    if all(a["best"]!=b["best"] for a,b in zip(arms,bases)):return "STABLE_REVERSAL"
    if any(a["best"]!=b["best"] for a,b in zip(arms,bases)):return "UNSTABLE_REVERSAL"
    return "NO_REVERSAL"

def run(a):
    old=load(a.scoped_zip,OLD_ZIP,"scoped-search.json")
    n,r,src=inputs(a.native_zip,a.readout_zip)
    lookup={x["case"]:x for x in n["records"]}
    results=[];counts=Counter()
    for case in old["records"]:
        row=lookup[case["case"]];pair=row["pair"]
        history=source_history(row,src[row["case"]]);board=chess.Board()
        for u in history:board.push_uci(u)
        require(pair==case["pair"],"SCALAR_PAIR")
        x,y=[c["activation"] for c in row["children"]]
        g=r["groups"][str(x["meta"][0])]
        plan=design(x["ac1"],y["ac1"],g["weights"],row["case"])
        require(plan is not None,"SCALAR_PLAN")
        def call(binary,nodes,target=None,delta=None):
            v=search(binary,board,history,pair,target,nodes=nodes,scalar_delta=delta)
            counts["searches"]+=1;counts["reported_nodes"]+=v["reported_nodes"]
            if delta is not None:require(all(b-a==delta for a,b in v["hits"]),"SCALAR_DELTA")
            return v
        base=call(a.original,40000)
        disabled=call(a.scalar,40000)
        require(signature(base)==signature(case["original"])==signature(disabled),"SCALAR_ORIGINAL_PARITY")
        require(not disabled["hits"],"SCALAR_DISABLED")
        label=stratum(base,pair);counts["stratum_"+label]+=1
        record={"case":row["case"],"history":history,"pair":pair,"stratum":label,"base":base,"equivalence":[],"dose":[]}
        for i,d in enumerate(case["directions"]):
            child=board.copy(stack=True);child.push_uci(pair[i]);target=child.fen(en_passant="legal")
            require(target==d["target"] and d["candidate"]==pair[i],"SCALAR_TARGET")
            for name,prev in d["arms"].items():
                delta=dot(g["weights"],plan["deltas"][name])*(1 if i==0 else -1)
                arm=call(a.scalar,40000,target,delta)
                same=signature(arm)==signature(prev) and [b-a for a,b in arm["hits"]]==[b-a for a,b in prev["hits"]]
                counts["equivalence_arms"]+=1;counts["equivalent"]+=same
                counts["equivalence_hit"]+=bool(arm["hits"])
                record["equivalence"].append({"candidate":pair[i],"arm":name,"raw_delta":delta,"equal":same,"report":arm})
        if label=="MODERATE":
            bases=[call(a.original,30000),base,call(a.original,50000)]
            record["neighbour_baselines"]=bases
            # Entire neighbourhood must satisfy the predeclared baseline gate.
            if all(stratum(b,pair)=="MODERATE" for b in bases) and len({b["best"] for b in bases})==1:
                counts["stable_moderate_roots"]+=1
                for d in case["directions"]:
                    for delta in DOSES:
                        arms=[call(a.scalar,k,d["target"],delta) for k in BUDGETS]
                        status=stable(bases,arms,pair)
                        counts["dose_cells"]+=1;counts["dose_"+status]+=1
                        record["dose"].append({"candidate":d["candidate"],"raw_delta":delta,"status":status,"arms":arms})
            else:counts["neighbour_baseline_hold"]+=1
        results.append(record)
        print("SCALAR_CASE",row["case"][:12],label,len(record["dose"]),flush=True)
    result={"summary":{"roots":len(results),**counts},"records":results,"budgets":BUDGETS,"doses":DOSES,
            "max_abs_cp_exclusive":MAX_ABS_CP,"min_gap_cp":MIN_GAP_CP,
            "original_sha":sha(Path(a.original).read_bytes()),"scalar_sha":sha(Path(a.scalar).read_bytes()),
            "scope":"exposed historical, same signed positional delta at exact FEN, restricted search; no channel-level evidence"}
    Path(a.output).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print("SCALAR_CONTROL_SUMMARY",json.dumps(result["summary"]),flush=True)
    require(counts["equivalent"]==counts["equivalence_arms"],"SCALAR_EQUIVALENCE")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("native-zip","readout-zip","scoped-zip","original","scalar","output"):p.add_argument("--"+k,required=True)
    run(p.parse_args())
