"""Replay all archived policy queries and benchmark exact affordability kernels.
No new engine work or new statistical evidence. Measured timing is runner-local.
"""
import argparse,hashlib,json,time,statistics
from pathlib import Path
from c3x_nnue_readout_sanity import load
from c3x_joint_portfolio import affordability,portfolios,aggregate
from c3x_action_acquisition import width
from test_c3x_affordability_linear import quadratic

ZIP="adac558933d9fcbacc37db6523c29e431d614605ed6c971193c9d646cc9f08e5"

def run(path):
    data=load(path,ZIP,"action-acquisition.json");fixtures=[];steps=0;methods=0
    for case in data["cases"]:
        for branch in case["branches"]:
            masks=branch["masks"];policy=branch["policy"]
            cache={(r["reply"],r["action"]):r["reports"] for r in branch["evaluated"]}
            for m,old in branch["methods"].items():
                tables={r:[dict.fromkeys(ms),dict.fromkeys(ms)] for r,ms in masks.items() if ms is not None}
                evidence={r:None if ms is None else portfolios(ms,tables[r]) for r,ms in masks.items()}
                for t in old["trace"]:
                    r,u=t["reply"],t["action"]
                    for j,report in enumerate(cache[r,u]):
                        if tables[r][j][u] is not None:raise ValueError("REPLAY_DUPLICATE")
                        tables[r][j][u]=report
                        table=tables[r][j].copy()
                        if affordability(table,20)!=quadratic(table,20):raise ValueError("REPLAY_KERNEL_PARITY")
                        fixtures.append(table)
                    evidence[r]=portfolios(masks[r],tables[r])
                    if abs(width(aggregate(policy,evidence))-t["width"])>1e-12:raise ValueError("REPLAY_WIDTH")
                    steps+=1
                if aggregate(policy,evidence)!=old["portfolio"]:raise ValueError("REPLAY_FINAL")
                methods+=1
    times={"linear":[],"quadratic":[]}
    # Alternate order to limit order bias; repeated same tables, no IO.
    for i in range(5):
        for name,fn in ((("linear",affordability),("quadratic",quadratic)) if i%2==0 else (("quadratic",quadratic),("linear",affordability))):
            start=time.perf_counter()
            for t in fixtures:fn(t,20)
            times[name].append(time.perf_counter()-start)
    med={k:statistics.median(v) for k,v in times.items()}
    return {"methods_replayed":methods,"action_pairs":steps,"score_tables":len(fixtures),"legal_action_counts":[min(map(len,fixtures)),max(map(len,fixtures))],
            "times_seconds":times,"median_seconds":med,"median_speed_ratio":med["quadratic"]/med["linear"],
            "scope":"exact archived replay and runner-local kernel timing; no end-to-end runtime or new engine searches"}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("archive");p.add_argument("output");a=p.parse_args()
    r=run(a.archive);Path(a.output).write_text(json.dumps(r,indent=2,allow_nan=False)+"\n")
    print("AFFORDABILITY_REPLAY",json.dumps(r),flush=True)
