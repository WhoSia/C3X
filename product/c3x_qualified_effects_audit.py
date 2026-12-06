"""Offline post-hoc audit of matched effects using two hash-pinned receipts."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from c3x_matched_effects import paired_effects
from c3x_qualified_effects import qualified_effects

SPECIFICITY_SHA="c87dd63a4f150472f884ded95ceacc0dc5794b6d1e40f422e72e171103cea7ec"
ANCHOR_SHA="36a63181eb035f0c0732def7be58ed207fb9babb146c0acf983adb94a7c8a8d3"

def load(path,digest):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("QUALIFIED_INPUT_HASH")
    return json.loads(raw)

def audit(spec,anchor):
    if anchor["source_receipt_sha256"]!=SPECIFICITY_SHA or spec["source_cohort_sha256"]!=anchor["source_cohort_sha256"]:
        raise ValueError("QUALIFIED_PROVENANCE")
    old={c["game_hash"]:c for c in spec["cases"]}
    new={c["game_hash"]:c for c in anchor["cases"]}
    if len(old)!=len(spec["cases"]) or len(new)!=len(anchor["cases"]) or set(old)!=set(new):
        raise ValueError("QUALIFIED_CASES")
    results=[];totals={k:Counter() for k in ("top_second","top_random")}
    for key,c in old.items():
        a=new[key]
        if not c.get("branches"):
            if a.get("branches"):raise ValueError("QUALIFIED_BRANCHES")
            continue
        if [b["uci"] for b in c["branches"]]!=[b["uci"] for b in a["branches"]]:
            raise ValueError("QUALIFIED_BRANCHES")
        record={"game_hash":key,"comparisons":{}}
        for label,i,j in [("top_second",0,1),("top_random",0,2)]:
            x,y=[{p["reply"]:p["trajectory"] for p in c["branches"][k]["probes"]} for k in (i,j)]
            if set(x)!=set(y) or set(x)!=set(c["menu"]):raise ValueError("QUALIFIED_MENU")
            pairs=[{"reply":r,"contrast":paired_effects(x[r],y[r])} for r in c["menu"]]
            q=qualified_effects(pairs,a[label])
            record["comparisons"][label]=q
            count=totals[label]
            count["roots"]+=1
            count["roots_with_relevant_complete"]+=q["relevant_complete_pairs"]>0
            count["roots_with_two_relevant_complete"]+=q["relevant_complete_pairs"]>=2
            count["roots_with_repeated_relevant_effect"]+=bool(q["repeated_relevant_effects"])
            for s,r in q["strata"].items():
                count[s+"_sampled"]+=r["sampled"]
                count[s+"_complete"]+=r["complete"]
                count[s+"_profiles"]+=len(r["profiles"])
        results.append(record)
    return {"summary":{k:dict(v) for k,v in totals.items()},"cases":results,
            "scope":"post-hoc finite sampled comparisons; no new searches, no causal validation"}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--specificity",required=True);p.add_argument("--anchor",required=True)
    p.add_argument("--output",default="qualified-effects-receipt.json")
    a=p.parse_args()
    result=audit(load(a.specificity,SPECIFICITY_SHA),load(a.anchor,ANCHOR_SHA))
    Path(a.output).write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("QUALIFIED_SUMMARY",json.dumps(result["summary"]))
