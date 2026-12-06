"""Exposed readout reconstruction oracle versus simple channel rankings."""
import argparse
import collections
import json
from pathlib import Path
import statistics
from c3x_nnue_readout_sanity import load,NATIVE_ZIP,READOUT_ZIP,contribution
from c3x_signed_subset import optimal_subset,ranking_error

KS=(1,2,4,8,16)

def run(native,readout):
    n=load(native,NATIVE_ZIP,"R82B_ACTIVATIONS.json")
    r=load(readout,READOUT_ZIP,"R83B_READOUT.json")
    if n["candidate_sha"]!=r["candidate_sha"]:raise ValueError("SUBSET_JOIN")
    rows=[];counts=collections.Counter()
    for row in n["records"]:
        for c in row["children"]:
            a=c.get("activation")
            if not a:continue
            g=r["groups"][str(a["meta"][0])]
            if sum(contribution(g["weights"],a["ac1"]))+g["bias"]!=a["scalar"][0]:
                raise ValueError("SUBSET_AFFINE_PARITY")
            counts["verified_children"]+=1
        if row["split"]!="test":continue
        counts["test_roots"]+=1
        a,b=[c.get("activation") for c in row["children"]]
        if not a or not b:
            counts["missing"]+=1;continue
        if a["meta"][0]!=b["meta"][0]:
            counts["different_bucket"]+=1;continue
        w=r["groups"][str(a["meta"][0])]["weights"]
        delta=[x-y for x,y in zip(a["ac1"],b["ac1"])]
        c=contribution(w,delta)
        if sum(c)!=a["scalar"][0]-b["scalar"][0]:raise ValueError("SUBSET_GAP_PARITY")
        krows=[]
        for k in KS:
            x=optimal_subset(c,k)
            ranks={"contribution":ranking_error(c,c,k),"activation":ranking_error(c,delta,k),"weight":ranking_error(c,w,k)}
            if any(e<x["error"] for e in ranks.values()):raise ValueError("SUBSET_NOT_OPTIMAL")
            krows.append({"oracle":x,"rank_errors":ranks})
        rows.append({"case":row["case"],"bucket":a["meta"][0],"pair":row["pair"],"contributions":c,"budgets":krows})
    if counts["verified_children"]!=706:raise ValueError("SUBSET_CHILD_COUNT")
    summaries={}
    for i,k in enumerate(KS):
        rs=[row["budgets"][i] for row in rows]
        compressed=[x for x in rs if x["oracle"]["effective_k"]<x["oracle"]["active"]]
        summaries[str(k)]={"roots":len(rs),"oracle_mae":statistics.mean(x["oracle"]["error"] for x in rs),
             "rank_mae":{key:statistics.mean(x["rank_errors"][key] for x in rs) for key in ("contribution","activation","weight")},
             "strictly_better_than_magnitude":sum(x["oracle"]["error"]<x["rank_errors"]["contribution"] for x in rs),
             "exact":sum(x["oracle"]["error"]==0 for x in rs),
             "strictly_compressed":len(compressed),
             "exact_strictly_compressed":sum(x["oracle"]["error"]==0 for x in compressed),
             "ambiguous":sum(x["oracle"]["cooptimal_count"]>1 for x in rs),
             "exact_ambiguous":sum(x["oracle"]["error"]==0 and x["oracle"]["cooptimal_count"]>1 for x in rs),
             "max_cooptimal":max(x["oracle"]["cooptimal_count"] for x in rs)}
    return {"schema":"c3x-signed-subset-oracle-v1","counts":dict(counts),"summary":summaries,"records":rows,
            "scope":"exposed retrospective raw fc2 gap; oracle sees target and all contributions; not independent prediction or semantic explanation"}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("native");p.add_argument("readout");p.add_argument("--output",required=True);a=p.parse_args()
    r=run(a.native,a.readout)
    Path(a.output).write_text(json.dumps(r,indent=2,allow_nan=False)+"\n")
    print("SIGNED_SUBSET_SUMMARY",json.dumps({k:v for k,v in r.items() if k!="records"}),flush=True)
