"""Test actual native interaction before the clipped ac1 layer.

Use the exact case selection from reciprocal ac1 audit, but rank mixed0
channels by activation changes (not downstream effects). The two sites
therefore have different channel choices and widths: not a matched-size
site-superiority test. Distinguish raw affine arithmetic, quantization,
clipping and metric-induced interaction.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
from c3x_037_r81_activation import parse
from c3x_029_p34_r3_direct_nnue_classical_eval_trace import parse_trace
from c3x_c40_native_reciprocal_patch import inputs,eligible,source_history,require,sha,SALT,CAP_PER_BUCKET
from c3x_reciprocal_patch import mixed0_design,patch,negate,metric_report,train_scale,dot

def native(binary,history,vector=None):
    env=os.environ.copy()
    env.pop("C3X_R83_AC1",None)
    env.pop("C3X_C40_MIXED0",None)
    if vector is not None:env["C3X_C40_MIXED0"]=" ".join(map(str,vector))
    commands=("uci\nsetoption name Threads value 1\nsetoption name Hash value 16\n"
              "setoption name Use NNUE value true\nucinewgame\nisready\nposition startpos moves "
              +" ".join(history)+"\neval\nquit\n")
    r=subprocess.run([binary],input=commands,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                     env=env,timeout=90,check=True)
    require("uciok" in r.stdout and "readyok" in r.stdout,"MIXED0_HANDSHAKE")
    require(parse_trace(r.stdout)["status"]=="DIRECT_STATIC_TRACE_OK","MIXED0_TRACE")
    return parse(r.stdout),sha(r.stdout.encode())

def ac1(x):return max(0,min(127,x>>6))

def difference(a,b):return [x-y for x,y in zip(a,b,strict=True)]

def interaction(base,s1,s2,joint):
    return [j-x-y+b for b,x,y,j in zip(base,s1,s2,joint,strict=True)]

def evaluate(row,source,g,scale,binary):
    history=source_history(row,source)
    require([c["uci"] for c in row["children"]]==row["pair"],"MIXED0_PAIR")
    a,b=[c["activation"] for c in row["children"]]
    vs=[a["mixed0"],b["mixed0"]]
    plan=mixed0_design(*vs,row["case"])
    out={"case":row["case"],"bucket":a["meta"][0],"pair":row["pair"],"design":plan,
         "directions":[],"native_calls":0,"status":"HOLD_TOO_FEW_COORDINATES" if plan is None else "TREATED"}
    if plan is None:return out
    for i,(old,donor) in enumerate(((a,b),(b,a))):
        hist=history+[row["pair"][i]]
        base,digest=native(binary,hist);out["native_calls"]+=1
        require(base==old,"MIXED0_BASELINE")
        arms={}
        for name,d in plan["deltas"].items():
            v=patch(vs[i],d if i==0 else negate(d),30)
            t,h=native(binary,hist,v);out["native_calls"]+=1
            require(all(t[k]==base[k] for k in ("meta","transform","fc0")),"MIXED0_UPSTREAM")
            require(t["mixed0"]==v,"MIXED0_EFFECTIVE")
            require(t["scalar"][1]==base["scalar"][1],"MIXED0_SKIP")
            require([ac1(x) for x in t["fc1"]]==t["ac1"],"MIXED0_AC1_ARITHMETIC")
            require(dot(g["weights"],t["ac1"])+g["bias"]==t["scalar"][0],"MIXED0_FC2_ARITHMETIC")
            if name=="sham":require(t==base,"MIXED0_SHAM")
            if name=="full":
                require(all(t[k]==donor[k] for k in ("mixed0","fc1","ac1")) and t["scalar"][0]==donor["scalar"][0],"MIXED0_FULL_DONOR")
            arms[name]={"mixed0":t["mixed0"],"fc1":t["fc1"],"ac1":t["ac1"],"scalar":t["scalar"],"raw_sha":h}
        ss=[arms[k] for k in ("single_1","single_2","joint")]
        fc1=interaction(base["fc1"],*(s["fc1"] for s in ss))
        require(not any(fc1),"MIXED0_FC1_NONLINEAR")
        ac=interaction(base["ac1"],*(s["ac1"] for s in ss))
        # Split the ac1 residual into the raw right-shift component and
        # the effect of clipping. This is arithmetic, not separate interventions.
        shifted=interaction([x>>6 for x in base["fc1"]],*([x>>6 for x in s["fc1"]] for s in ss))
        clip=difference(ac,shifted)
        metrics=metric_report(base["scalar"][0],donor["scalar"][0],
                              {k:v["scalar"][0]-base["scalar"][0] for k,v in arms.items()},scale,expect_affine=False)
        require(metrics["raw_interaction"]==dot(g["weights"],ac),"MIXED0_INTERACTION_IDENTITY")
        shift_raw=dot(g["weights"],shifted);clip_raw=dot(g["weights"],clip)
        require(shift_raw+clip_raw==metrics["raw_interaction"],"MIXED0_RESIDUE_DECOMP")
        out["directions"].append({"recipient":row["pair"][i],"baseline_sha":digest,
             "baseline_fc1":base["fc1"],"baseline_ac1":base["ac1"],"baseline_scalar":base["scalar"],
             "arms":arms,"metrics":metrics,"fc1_residual":fc1,"ac1_residual":ac,
             "right_shift_residual":shifted,"clipping_residual":clip,
             "shift_raw_contribution":shift_raw,"clip_raw_contribution":clip_raw})
    return out

def summarize(rows):
    treated=[r for r in rows if r["status"]=="TREATED"]
    d=[x for r in treated for x in r["directions"]]
    m=[x["metrics"] for x in d]
    return {"roots":len(rows),"treated":len(treated),"directions":len(d),
            "native_calls":sum(r["native_calls"] for r in rows),
            "matched":sum("matched" in r["design"]["deltas"] for r in treated),
            "fc1_nonadditive":sum(any(x["fc1_residual"]) for x in d),
            "ac1_nonadditive":sum(any(x["ac1_residual"]) for x in d),
            "raw_nonadditive":sum(x["raw_interaction"]!=0 for x in m),
            "raw_abs_interaction_median":statistics.median(abs(x["raw_interaction"]) for x in m) if m else None,
            "shift_nonzero":sum(x["shift_raw_contribution"]!=0 for x in d),
            "clip_nonzero":sum(x["clip_raw_contribution"]!=0 for x in d),
            "bounded_nonadditive_gt_1e_6":sum(abs(x["bounded_interaction"])>1e-6 for x in m),
            "bounded_normalization_hold":sum(x["bounded_recovery"]["full"] is None for x in m),
            "joint_larger_abs_than_matched":sum(abs(x["raw_deltas"]["joint"])>abs(x["raw_deltas"]["matched"]) for x in m if "matched" in x["raw_deltas"])}

def run(args):
    n,r,src=inputs(args.native_zip,args.readout_zip)
    buckets,counts=eligible(n)
    scale,train_n=train_scale(n["records"])
    rows=[]
    for bucket,rs in sorted(buckets.items()):
        for row in sorted(rs,key=lambda x:(sha((SALT+x["case"]).encode()),x["case"]))[:CAP_PER_BUCKET]:
            rows.append(evaluate(row,src[row["case"]],r["groups"][str(bucket)],scale,args.binary))
    report={"schema":"c3x-c40-mixed0-interaction-v1","counts":dict(counts),"scale":scale,"train_scale_pairs":train_n,
            "summary":summarize(rows),"records":rows,"binary_sha":sha(Path(args.binary).read_bytes()),
            "scope":"same exposed historical case selection as ac1; mixed0 trace-only; actual downstream native fc1 and ac1; no full eval, search or semantic claim"}
    Path(args.output).write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("MIXED0_SUMMARY",json.dumps({k:v for k,v in report.items() if k!="records"}),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("native-zip","readout-zip","binary","output"):p.add_argument("--"+x,required=True)
    run(p.parse_args())
