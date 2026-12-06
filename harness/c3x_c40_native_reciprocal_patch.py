"""Actual trace-only reciprocal ac1 intervention using inherited R83A hook.

Historical exposed data; fixed hash selection up to two eligible cases per
bucket, not a new independent holdout. No engine search intervention.
Verify actual integer vectors, upstream equality, unchanged skip and exact
affine readout for each arm in both recipient directions.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import statistics
import zipfile
import chess
from c3x_037_r83a_ac1_intervention import native,read_treatment
from c3x_reciprocal_patch import design,patch,negate,dot,metric_report,train_scale
from c3x_nnue_readout_sanity import load,NATIVE_ZIP,READOUT_ZIP

SALT="C40|reciprocal|20261207|"
CAP_PER_BUCKET=2

def require(ok,message):
    if not ok:raise ValueError(message)

def sha(b):return hashlib.sha256(b).hexdigest()

def inputs(native_zip,readout_zip):
    n=load(native_zip,NATIVE_ZIP,"R82B_ACTIVATIONS.json")
    r=load(readout_zip,READOUT_ZIP,"R83B_READOUT.json")
    with zipfile.ZipFile(native_zip) as z:
        c=z.read("R82B_CANDIDATE_LOCK.json")
    require(sha(c)==n["candidate_sha"]==r["candidate_sha"],"RECIPROCAL_LINEAGE")
    records=json.loads(c)["rows"]
    by_id={x["game_sha256"]:x for x in records}
    require(len(by_id)==len(records),"RECIPROCAL_DUPLICATE_LOCK")
    return n,r,by_id

def eligible(n):
    buckets=collections.defaultdict(list);counts=collections.Counter()
    for row in n["records"]:
        if row["split"]!="test":continue
        counts["test_roots"]+=1
        a,b=[x.get("activation") for x in row["children"]]
        if not a or not b:
            counts["missing"]+=1;continue
        if a["meta"][0]!=b["meta"][0]:
            counts["different_bucket"]+=1;continue
        buckets[a["meta"][0]].append(row)
        counts["eligible"]+=1
    return buckets,counts

def source_history(row,src):
    require(src["initial_fen"]==chess.STARTING_FEN and src["split"]==row["split"] and src["pair"]==row["pair"],"RECIPROCAL_SOURCE")
    b=chess.Board()
    for u in src["moves_before_uci"]:
        b.push_uci(u)
    require(b.fen()==chess.Board(src["root_fen"]).fen(),"RECIPROCAL_ROOT")
    require(all(chess.Move.from_uci(u) in b.legal_moves for u in row["pair"]),"RECIPROCAL_CANDIDATE")
    return src["moves_before_uci"]

def evaluate(row,src,w,bias,scale,binary=None):
    require([c["uci"] for c in row["children"]]==row["pair"],"RECIPROCAL_PAIR")
    history=source_history(row,src)
    a,b=[x["activation"] for x in row["children"]]
    vectors=[a["ac1"],b["ac1"]]
    outputs=[a["scalar"][0],b["scalar"][0]]
    for v,y in zip(vectors,outputs):
        require(dot(w,v)+bias==y,"RECIPROCAL_FROZEN_PARITY")
    p=design(*vectors,w,row["case"])
    result={"case":row["case"],"bucket":a["meta"][0],"pair":row["pair"],"design":p,
            "native_calls":0,"directions":[],"status":"HOLD_TOO_FEW_COORDINATES" if p is None else "TREATED"}
    if p is None:return result
    for i,old in enumerate((a,b)):
        baseline_sha=None
        if binary:
            baseline,baseline_sha=native(binary,history+[row["pair"][i]])
            result["native_calls"]+=1
            require(baseline==old,"RECIPROCAL_BASELINE")
        d={};arms={}
        for name,v in p["deltas"].items():
            signed=v if i==0 else negate(v)
            changed=patch(vectors[i],signed)
            expected=dot(w,signed)
            if binary:
                receipt=read_treatment(binary,history+[row["pair"][i]],baseline,changed)
                result["native_calls"]+=1
                require(receipt["delta"]==expected and receipt["scalar"][0]==outputs[i]+expected,"RECIPROCAL_NATIVE_AFFINE")
                arms[name]=receipt
            d[name]=expected
        result["directions"].append({"recipient":row["pair"][i],"baseline_sha":baseline_sha,"arms":arms,
                                    "metrics":metric_report(outputs[i],outputs[1-i],d,scale)})
    x,y=[r["metrics"] for r in result["directions"]]
    require(all(x["raw_deltas"][k]==-y["raw_deltas"][k] for k in x["raw_deltas"]),"RECIPROCAL_DIRECTION")
    return result

def summarize(rows):
    treated=[r for r in rows if r["status"]=="TREATED"]
    directions=[d["metrics"] for r in treated for d in r["directions"]]
    return {"roots":len(rows),"treated":len(treated),"matched":sum("matched" in r["design"]["deltas"] for r in treated),
            "native_calls":sum(r["native_calls"] for r in rows),
            "directions":len(directions),
            "raw_interaction_nonzero":sum(m["raw_interaction"]!=0 for m in directions),
            "bounded_interaction_abs_gt_1e_6":sum(abs(m["bounded_interaction"])>1e-6 for m in directions),
            "bounded_interaction_abs_median":statistics.median([abs(m["bounded_interaction"]) for m in directions]) if directions else None,
            "bounded_normalization_hold":sum(m["bounded_recovery"]["full"] is None for m in directions),
            "joint_negative_recovery":sum(m["raw_recovery"]["joint"] is not None and m["raw_recovery"]["joint"]<0 for m in directions),
            "joint_overshoot":sum(m["raw_recovery"]["joint"] is not None and m["raw_recovery"]["joint"]>1 for m in directions),
            "joint_larger_abs_than_matched":sum(abs(m["raw_deltas"]["joint"])>abs(m["raw_deltas"]["matched"]) for m in directions if "matched" in m["raw_deltas"])}

def run(args):
    n,r,src=inputs(args.native_zip,args.readout_zip);buckets,counts=eligible(n)
    scale,train_n=train_scale(n["records"])
    offline=[];native_rows=[];selected=[]
    for bucket,rows in sorted(buckets.items()):
        g=r["groups"][str(bucket)]
        ranked=sorted(rows,key=lambda x:(sha((SALT+x["case"]).encode()),x["case"]))
        for row in ranked:
            offline.append(evaluate(row,src[row["case"]],g["weights"],g["bias"],scale))
        for row in ranked[:CAP_PER_BUCKET]:
            selected.append(row["case"])
            native_rows.append(evaluate(row,src[row["case"]],g["weights"],g["bias"],scale,args.binary))
    off={r["case"]:r for r in offline}
    for r in native_rows:
        require(r["design"]==off[r["case"]]["design"],"RECIPROCAL_DESIGN_REPLAY")
        require([d["metrics"] for d in r["directions"]]==[d["metrics"] for d in off[r["case"]]["directions"]],"RECIPROCAL_METRIC_REPLAY")
    result={"schema":"c3x-c40-reciprocal-readout-v1","counts":dict(counts),"scale":scale,"train_scale_pairs":train_n,
            "selected":selected,"offline_summary":summarize(offline),"native_summary":summarize(native_rows),
            "offline":offline,"native":native_rows,
            "binary_sha":sha(Path(args.binary).read_bytes()) if args.binary else None,
            "scope":"exposed historical pairs; raw fc2 trace only; sigmoid synthetic, no full eval, search, semantic or human claim"}
    Path(args.output).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print("RECIPROCAL_SUMMARY",json.dumps({k:v for k,v in result.items() if k not in ("offline","native","selected")}),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--native-zip",required=True);p.add_argument("--readout-zip",required=True)
    p.add_argument("--binary",required=True);p.add_argument("--output",required=True)
    run(p.parse_args())
