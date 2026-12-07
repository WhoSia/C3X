"""Read-only, hash-pinned Claude Q1/Q3 re-score of sealed records."""
import argparse,collections,json
from pathlib import Path
from c3x_nnue_readout_sanity import load
from c3x_multipv_comparability import gap
from c3x_portfolio_acquisition import acquire,FAIR_METHODS,JOINT
from c3x_joint_portfolio import relation
from c3x_c40_scalar_control import stratum,stable

SCOPE="8c02c629fbf39202d8dd5785596f395dc9ab0ce839cadd6df7ed47df9dc743f6"
BUDGET="0d85c3dd3140eff561db0a5d17810523e869248872af223a3a32106e0e82c48b"
SCALAR="01ab0645b72545e7a42d4d7429ceb2a8dc68cb7a8652f565f1d3f42c3339337c"
BLOCK="aa3efbde7ea7fa44b7bb5fee32d0234b2b6203fabe76895e4ec3e99bede722ec"

def legacy_gap(r,pair):
    rows={x["pv"][0]:x for x in r["rows"]}
    if set(rows)!=set(pair) or any(x["kind"]!="cp" or x["bound"]!="none" for x in rows.values()):return None
    return rows[pair[0]]["score"]-rows[pair[1]]["score"]

def rescore(scoped):
    common=collections.defaultdict(list);out={}
    for k,data in scoped.items():
        counts=collections.Counter();arms=collections.defaultdict(collections.Counter)
        for r in data["records"]:
            p=r["pair"];base=r["original"]
            for v in [base]+[v for d in r["directions"] for v in d["arms"].values()]:
                counts["reports"]+=1
                g=legacy_gap(v,p);h=gap(v,p)
                if g is None:continue
                counts["legacy_exact"]+=1
                counts["mixed_depth"]+=h is None
                counts["mixed_disagree"]+=h is None and g!=0 and v["best"]!=p[int(g<0)]
                counts["same_disagree"]+=h is not None and h!=0 and v["best"]!=p[int(h<0)]
            for d in r["directions"]:
                for name,v in d["arms"].items():
                    x,y=gap(base,p),gap(v,p)
                    valid=x is not None and y is not None and bool(v["hits"])
                    rev=valid and x*y<0
                    arms[name]["reached_comparable"]+=valid;arms[name]["strict_reversal"]+=rev
                    common[r["case"],d["candidate"],name].append((valid,rev))
        out[str(k)]={"reports":dict(counts),"arms":dict(arms)}
    for key,v in common.items():
        if len(v)!=3:raise ValueError("RESCORE_SUPPORT")
    out["all_three"]={m:{"common":sum(all(x[0] for x in v) for key,v in common.items() if key[2]==m),
                        "strict":sum(all(x[1] for x in v) for key,v in common.items() if key[2]==m)}
                      for m in ("sham","joint","full","matched")}
    return out

def scalar_rescore(data):
    root=collections.Counter();dose=collections.Counter();retained=0
    for r in data["records"]:
        p=r["pair"];label=stratum(r["base"],p);root[label]+=1
        if label!="MODERATE":continue
        bs=r.get("neighbour_baselines")
        if not bs:raise ValueError("SCALAR_MISSING_BASE")
        if not all(stratum(b,p)=="MODERATE" for b in bs) or len({b["best"] for b in bs})!=1:continue
        retained+=1
        if len(r["dose"])!=8:raise ValueError("SCALAR_MISSING_DOSE")
        for c in r["dose"]:dose[stable(bs,c["arms"],p)]+=1
    return {"root_strata":dict(root),"stable_moderate":retained,"dose":dict(dose)}

def fair(data):
    cases=[]
    for r in data["cases"]:
        bs=[]
        for b in r["branches"]:
            rs={m:acquire(b["policy"],b["masks"],m,120,lambda u:b["evaluated"][u]) for m in FAIR_METHODS}
            bs.append(rs)
        cases.append(bs)
    out={}
    for m in FAIR_METHODS:
        rows=[b[m] for c in cases for b in c]
        out[m]={"action_pairs":sum(r["spent_action_pairs"] for r in rows),
                "width":sum(r["final_joint_width"] for r in rows)/len(rows),
                "resolved":sum(relation(a[m]["portfolio"][g],b[m]["portfolio"][g])!="UNRESOLVED" for a,b in cases for g in JOINT)}
    return {"summary":out,"cases":cases}

def main():
    p=argparse.ArgumentParser()
    for k in ("scope","budget","scalar","block","output"):p.add_argument("--"+k,required=True)
    a=p.parse_args()
    r={"depth":rescore({20:load(a.budget,BUDGET,"scoped-search-20000.json"),40:load(a.scope,SCOPE,"scoped-search.json"),80:load(a.budget,BUDGET,"scoped-search-80000.json")}),
       "scalar":scalar_rescore(load(a.scalar,SCALAR,"scalar-control.json")),
       "fair":fair(load(a.block,BLOCK,"portfolio-acquisition.json")),
       "scope":"retrospective corrected report gate and common-filter replay; no new searches, independent referee, or generalization"}
    Path(a.output).write_text(json.dumps(r,indent=2,allow_nan=False)+"\n")
    print("CLAUDE_Q1_Q3_RESCORE",json.dumps({**r,"fair":r["fair"]["summary"]}),flush=True)
if __name__=="__main__":main()
