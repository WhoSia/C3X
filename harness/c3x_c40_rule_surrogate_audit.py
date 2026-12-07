"""Test whether high-level rule surrogates predict natural raw NNUE contrasts.

No held-out refitting or activation intervention. External archive is a
previously exposed black-mover cohort, confounded with source/event mix.
"""
import argparse,collections,json,statistics
from pathlib import Path
import numpy as np
from c3x_nnue_readout_sanity import load,NATIVE_ZIP,READOUT_ZIP
from c3x_rule_surrogate import fit_level,fit_pair,predict,NUISANCE

EXTERNAL_ZIP="bdeaa14c37b9a1ea5f825843c2f1f18890ceebe4d8b26c22d1cd24005bd024a8"

def extract(n,r):
    children=collections.defaultdict(list);pairs=collections.defaultdict(list);counts=collections.Counter()
    for case in n["records"]:
        if [c["uci"] for c in case["children"]]!=case["pair"]:raise ValueError("SURROGATE_PAIR_ID")
        cs=[]
        for c in case["children"]:
            a=c.get("activation")
            if a is None:continue
            bucket=a["meta"][0];g=r["groups"][str(bucket)]
            raw=a["scalar"][0]
            if sum(w*v for w,v in zip(g["weights"],a["ac1"],strict=True))+g["bias"]!=raw:raise ValueError("SURROGATE_RAW")
            row={"bucket":bucket,"x":c["rule_features"],"y":raw}
            children[case["split"],bucket].append(row);cs.append(row);counts["children"]+=1
        if len(cs)!=2:counts["missing"]+=1;continue
        a,b=cs
        if a["bucket"]!=b["bucket"]:counts["cross_bucket"]+=1;continue
        pairs[case["split"],a["bucket"]].append({"case":case["case"],"family":case["family"],"delta":[x-y for x,y in zip(a["x"],b["x"],strict=True)],"gap":a["y"]-b["y"]})
        counts["pairs"]+=1
    return children,pairs,dict(counts)

def summarize(rows):
    if not rows:return None
    out={}
    for m in rows[0]["pred"]:
        err=collections.defaultdict(list)
        for r in rows:err[r["family"]].append(abs(r["pred"][m]-r["gap"]))
        out[m]={"mae":statistics.mean(e for es in err.values() for e in es),
                "family_equal_mae":statistics.mean(statistics.mean(es) for es in err.values()),
                "sign_agreement":sum(int(np.sign(r["pred"][m])==np.sign(r["gap"])) for r in rows)}
    return {"pairs":len(rows),"families":len({r["family"] for r in rows}),"metrics":out}

def audit(n,r,e):
    if n["candidate_sha"]!=r["candidate_sha"]:raise ValueError("SURROGATE_LINEAGE")
    if {x["case"] for x in n["records"]}&{x["case"] for x in e["records"]}:raise ValueError("SURROGATE_CASE_OVERLAP")
    if {x["family"] for x in n["records"]}&{x["family"] for x in e["records"]}:raise ValueError("SURROGATE_FAMILY_OVERLAP")
    trainfamilies={x["family"] for x in n["records"] if x["split"]=="train"}
    if trainfamilies&{x["family"] for x in n["records"] if x["split"]=="test"}:raise ValueError("SURROGATE_SPLIT")
    if any(x["split"]!="external_test" for x in e["records"]):raise ValueError("SURROGATE_EXTERNAL")
    ch,pa,nc=extract(n,r);_,ext,ec=extract(e,r)
    if nc["children"]!=706 or ec["children"]!=355:raise ValueError("SURROGATE_COUNT")
    fits={};rows=[];holds=[]
    for b in range(8):
        a=ch["train",b];p=pa["train",b]
        if len(a)<32 or len(p)<16:
            holds.append({"bucket":b,"train_children":len(a),"train_pairs":len(p),"test_pairs":len(pa["test",b]),"external_pairs":len(ext["external_test",b])});continue
        models={"level_all":fit_level([v["x"] for v in a],[v["y"] for v in a]),
                "pair_all":fit_pair([v["delta"] for v in p],[v["gap"] for v in p]),
                "pair_nuisance":fit_pair([v["delta"] for v in p],[v["gap"] for v in p],NUISANCE)}
        fits[str(b)]={"train_children":len(a),"train_pairs":len(p),"models":models}
        for split,records in (("test",pa["test",b]),("external_test",ext["external_test",b])):
            for v in records:
                pred={"zero":0.,**{m:predict(c,v["delta"]) for m,c in models.items()}}
                rows.append({**v,"bucket":b,"split":split,"pred":pred})
    summary={s:summarize([r for r in rows if r["split"]==s]) for s in ("test","external_test")}
    return {"summary":summary,"counts":{"internal":nc,"external":ec},"fits":fits,"holds":holds,"records":rows,
            "scope":"natural raw fc2 contrast prediction; exposed family-disjoint archives; external color/source confounded; no intervention or causal concept claim"}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("native","readout","external","output"):p.add_argument("--"+k,required=True)
    a=p.parse_args();r=audit(load(a.native,NATIVE_ZIP,"R82B_ACTIVATIONS.json"),load(a.readout,READOUT_ZIP,"R83B_READOUT.json"),load(a.external,EXTERNAL_ZIP,"R82C_ACTIVATIONS.json"))
    Path(a.output).write_text(json.dumps(r,indent=2,allow_nan=False)+"\n")
    print("RULE_SURROGATE_SUMMARY",json.dumps({k:v for k,v in r.items() if k not in ("records","fits")}),flush=True)
