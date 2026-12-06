"""Audit policy-dependent directions on the pinned native policy receipt."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from c3x_policy_sensitivity import compare_family

RECEIPT_SHA="8b50f0f252c20d083f6acce1fba9dee2ff2f8e085c1f72e82b8878b781086ea6"
FAMILIES={"maia_elo":["maia_1200","maia_1800","maia_2400"],
          "engine":["engine_rank_conditional","engine_first_only"],
          "engine_and_maia":["engine_rank_conditional","engine_first_only","maia_1200","maia_1800","maia_2400"],
          "all_declared":["uniform_full","engine_rank_conditional","engine_first_only","maia_1200","maia_1800","maia_2400"]}

def audit(data):
    totals={k:Counter() for k in FAMILIES}
    cases=[]
    for c in data["cases"]:
        if len(c["branches"])!=2:continue
        families={}
        for name,policies in FAMILIES.items():
            rows=compare_family(c["comparisons"],policies)
            families[name]=rows
            totals[name]["roots"]+=1
            totals[name]["events"]+=len(rows)
            totals[name].update(r["status"] for r in rows)
            totals[name]["roots_with_conflict"]+=any(r["status"]=="POLICY_CONFLICT" for r in rows)
            totals[name]["roots_with_robust"]+=any(r["status"] in ("ROBUST_A","ROBUST_B") for r in rows)
        cases.append({"game_hash":c["game_hash"],"families":families})
    return {"summary":{k:dict(v) for k,v in totals.items()},"cases":cases,
            "scope":"post-hoc sensitivity across declared finite one-PV policies; no independent causal or learner validation"}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("receipt")
    p.add_argument("--output",default="policy-sensitivity-audit.json")
    a=p.parse_args();raw=Path(a.receipt).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=RECEIPT_SHA:raise ValueError("POLICY_SENSITIVITY_HASH")
    out=audit(json.loads(raw))
    Path(a.output).write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("POLICY_SENSITIVITY_SUMMARY",json.dumps(out["summary"]),flush=True)
