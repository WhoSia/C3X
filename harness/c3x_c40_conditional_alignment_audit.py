"""Cross-game donor diagnostic, separate from search sensitivity.

Historical train/test families disjoint, but both previously exposed.
Nuisance matching tolerances frozen after exploratory support inspection.
No new on-manifold or semantic intervention claim. Raw fc2 only.
"""
import argparse
from collections import defaultdict,Counter
from itertools import combinations
import hashlib,json,random,statistics
from pathlib import Path
from c3x_nnue_readout_sanity import load,NATIVE_ZIP,READOUT_ZIP
from c3x_conditional_alignment import fit,exchange_delta,eligible_pair,TARGETS,WIDTH

SALT="C40|conditional-alignment|20261207|"
CAP=12
TOLERANCES=(0,2,5)
KS=(2,4)
REPEATS=16

def extract(n,r):
    if n["candidate_sha"]!=r["candidate_sha"]:raise ValueError("ALIGN_LINEAGE")
    rows=defaultdict(list)
    for case in n["records"]:
        for c in case["children"]:
            a=c.get("activation")
            if not a:continue
            g=r["groups"][str(a["meta"][0])]
            if sum(w*v for w,v in zip(g["weights"],a["ac1"],strict=True))+g["bias"]!=a["scalar"][0]:raise ValueError("ALIGN_PARITY")
            z={"case":case["case"],"family":case["family"],"uci":c["uci"],"bucket":a["meta"][0],"turn":a["meta"][2],"features":c["rule_features"],"h":a["ac1"],"raw":a["scalar"][0]}
            rows[(case["split"],z["bucket"])].append(z)
    if sum(map(len,rows.values()))!=706:raise ValueError("ALIGN_COUNT")
    families=lambda split:{v["family"] for (s,b),rs in rows.items() if s==split for v in rs}
    if families("train")&families("test"):raise ValueError("ALIGN_SPLIT")
    return rows

def key(a,b,target):
    return "|".join((SALT,str(target),a["case"],a["uci"],b["case"],b["uci"]))

def audit(n,r):
    groups=extract(n,r);models=[];records=[];support=[]
    for bucket in range(8):
        train=groups["train",bucket];test=groups["test",bucket];w=r["groups"][str(bucket)]["weights"]
        for target in TARGETS:
            if len(train)<32:
                support.append({"bucket":bucket,"target":target,"status":"HOLD_TRAIN","train":len(train)});continue
            model=fit([x["features"] for x in train],[x["h"] for x in train],[x["raw"] for x in train],target)
            models.append({"bucket":bucket,**model})
            bands=defaultdict(list)
            for a,b in combinations(test,2):
                for t in TOLERANCES:
                    if eligible_pair(a,b,target,t):
                        bands[t].append((a,b));break
            for t in TOLERANCES:
                rows=sorted(bands[t],key=lambda p:hashlib.sha256(key(*p,target).encode()).hexdigest())
                support.append({"bucket":bucket,"target":target,"tolerance_band":t,"eligible":len(rows),"sampled":min(CAP,len(rows))})
                for a,b in rows[:CAP]:
                    rng=random.Random(key(a,b,target))
                    # One random index family per unordered pair; reciprocal
                    # directions use the same masks, not independent trials.
                    for k in KS:
                        high=model["coefficient_raw_per_unit"]*(b["features"][target]-a["features"][target])
                        indices=model["rank"][:k]
                        magnitude=sorted(range(WIDTH),key=lambda i:(-abs(b["h"][i]-a["h"][i]),i))[:k]
                        randoms=[rng.sample(range(WIDTH),k) for _ in range(REPEATS)]
                        learned=exchange_delta(a["h"],b["h"],w,indices)
                        controls=[exchange_delta(a["h"],b["h"],w,j) for j in randoms]
                        m=exchange_delta(a["h"],b["h"],w,magnitude)
                        records.append({"bucket":bucket,"target":target,"tolerance_band":t,"a":[a["case"],a["uci"]],"b":[b["case"],b["uci"]],
                             "features_a":a["features"],"features_b":b["features"],"k":k,"high_delta":high,"learned_delta":learned,
                             "magnitude_delta":m,"random_deltas":controls,"learned_indices":indices,
                             "full_donor_gap":b["raw"]-a["raw"]})
    result={}
    for t in TARGETS:
        for k in KS:
            for band in TOLERANCES:
                rs=[x for x in records if (x["target"],x["k"],x["tolerance_band"])==(t,k,band)]
                if not rs:continue
                errors=lambda x:[abs(x["high_delta"]),abs(x["learned_delta"]-x["high_delta"]),abs(x["magnitude_delta"]-x["high_delta"]),statistics.mean(abs(d-x["high_delta"]) for d in x["random_deltas"])]
                es=[errors(x) for x in rs]
                result[f"{t}:{k}:{band}"]={"pairs":len(rs),"mae":dict(zip(("zero","learned","activation_magnitude","random"),map(statistics.mean,zip(*es)))),
                    "learned_beats_zero":sum(e[1]<e[0] for e in es),"learned_beats_random_mean":sum(e[1]<e[3] for e in es)}
    return {"summary":result,"support":support,"models":models,"records":records,
            "scope":"exposed train/test family disjoint diagnostic; independently fit rule-output surrogate and conditional association; exact offline affine exchange, not true semantic/causal abstraction"}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("native");p.add_argument("readout");p.add_argument("--output",required=True);a=p.parse_args()
    r=audit(load(a.native,NATIVE_ZIP,"R82B_ACTIVATIONS.json"),load(a.readout,READOUT_ZIP,"R83B_READOUT.json"))
    Path(a.output).write_text(json.dumps(r,indent=2,allow_nan=False)+"\n")
    print("ALIGNMENT_SUMMARY",json.dumps(r["summary"]),flush=True)
