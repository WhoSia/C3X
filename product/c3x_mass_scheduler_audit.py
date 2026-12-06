"""Post-hoc policy mass scheduling and structured claim audit.

The acquired pool is restricted to recorded top-three union; do not claim
full-legal scheduling performance. All selections use policy and menu only,
never trajectory outcomes. The random baseline is exact inclusion expectation.
"""
import argparse
import hashlib
import json
from pathlib import Path
from collections import Counter
from c3x_mass_scheduler import mass_schedule
from c3x_policy_effect_bounds import coverage
from c3x_policy_claims import verify_claim

WEIGHTS={"maia_1200":1/3,"maia_1800":1/3,"maia_2400":1/3}
BUDGET=4

def audit_case(case):
    a,b=case["branches"]
    branches={"A":a,"B":b}
    pool={k:{"available":[p["reply"] for p in v["paths"]],"policies":v["policies"]}
          for k,v in branches.items()}
    available=[(k,r) for k,v in pool.items() for r in v["available"]]
    if any(len(v["available"])<2 for v in pool.values()):return None
    selections={}
    for name,balanced in (("global_mass",False),("balanced_mass",True)):
        selections[name]=[(x["branch"],x["reply"]) for x in mass_schedule(pool,WEIGHTS,BUDGET,balanced=balanced)]
    selections["engine_top2"]=[(k,r) for k,v in branches.items() for r in v["engine_order"][:2]]
    selections["maia1800_top2"]=[(k,r) for k,v in branches.items() for r in v["maia_1800_order"][:2]]
    if any(len(s)!=BUDGET or not set(s)<=set(available) for s in selections.values()):
        raise ValueError("MASS_AUDIT_SCOPE")
    def value(k,r,complete):
        v=branches[k]
        if complete and not v["observations"][r]["complete"]:return 0.0
        return sum(w*v["policies"][p][r] for p,w in WEIGHTS.items())/2
    def score(selection):
        return {"sampled_mass":sum(value(k,r,False) for k,r in selection),
                "complete_mass":sum(value(k,r,True) for k,r in selection)}
    result={name:{**score(s),"selected":s} for name,s in selections.items()}
    # Marginal inclusion probability under uniform k-of-N sampling.
    result["uniform_expected"]={key:v*BUDGET/len(available) for key,v in score(available).items()}
    statuses=Counter()
    for name,report in case["comparisons"].items():
        for e in report["events"]:
            for relation in ("A_HIGHER","B_HIGHER"):
                c={"policy":name,"metric":e["metric"],"effect_direction":e["direction"],
                   "relation":relation,"min_gap":0.0}
                r=verify_claim(a,b,c)
                statuses[r["status"]]+=1
                if (r["status"]=="SUPPORTED")!=(e["difference"]["direction"]==relation):
                    raise ValueError("MASS_AUDIT_CLAIM_MISMATCH")
    return {"scheduling":result,"claim_statuses":dict(statuses)}

def audit(data):
    results=[];totals={};counts=Counter()
    for case in data["cases"]:
        if len(case["branches"])!=2:continue
        r=audit_case(case)
        if r is None:continue
        r["game_hash"]=case["game_hash"];results.append(r)
        counts.update(r["claim_statuses"])
        for name,s in r["scheduling"].items():
            q=totals.setdefault(name,Counter())
            q["sampled_mass"]+=s["sampled_mass"];q["complete_mass"]+=s["complete_mass"]
    n=len(results)
    return {"summary":{"roots":n,"budget_per_root":BUDGET,
                "mean_mass":{k:{m:v/n for m,v in q.items()} for k,q in totals.items()},
                "claim_statuses":dict(counts)},
            "cases":results,
            "scope":"offline restricted-pool replay at equal query count; no new searches or full-legal optimality claim"}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("receipt");p.add_argument("--sha256",required=True)
    p.add_argument("--output",default="mass-scheduler-audit.json")
    a=p.parse_args();raw=Path(a.receipt).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=a.sha256:raise ValueError("MASS_AUDIT_HASH")
    out=audit(json.loads(raw))
    Path(a.output).write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("MASS_SCHEDULER_SUMMARY",json.dumps(out["summary"]),flush=True)
