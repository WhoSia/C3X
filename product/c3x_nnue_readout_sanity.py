"""Readout-local XAI sanity checks on fixed real NNUE activation contrasts.

Adapt Adebayo et al. (NeurIPS 2018): explanations intended to reflect model
parameters should change when those parameters change. Here permute the
isolated affine output coefficients (not a native Stockfish model edit).
Compare signed and absolute rank correlations, and exact readout gap
reconstruction with a fixed number of retained features. No semantic,
search-causal or human learning interpretation.
"""
import argparse
import hashlib
import json
import math
from collections import Counter,defaultdict
from pathlib import Path
import random
import statistics
import zipfile

NATIVE_ZIP="3c412699f4e3b92b834f52a09c3d6e3ffa95253d7e2a4384ad5c966e887ded4d"
READOUT_ZIP="0750a70cce0da50297292ebfeee698a86280d900cb0d2f68d3eac141cd76b01e"
SEED=20261207
REPEATS=32
KS=(1,4,8,16)

def load(path,sha,name):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError("XAI_ARCHIVE_HASH")
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:raise ValueError("XAI_ARCHIVE_CRC")
        return json.loads(z.read(name))

def ranks(x):
    order=sorted(range(len(x)),key=lambda i:x[i])
    out=[0.]*len(x);i=0
    while i<len(order):
        j=i+1
        while j<len(order) and x[order[j]]==x[order[i]]:j+=1
        for t in order[i:j]:out[t]=(i+j-1)/2
        i=j
    return out

def spearman(x,y):
    if len(x)!=len(y) or len(x)<2:raise ValueError("XAI_RANK_LENGTH")
    a,b=ranks(x),ranks(y);ma,mb=statistics.mean(a),statistics.mean(b)
    a=[v-ma for v in a];b=[v-mb for v in b]
    den=math.sqrt(sum(v*v for v in a)*sum(v*v for v in b))
    return None if den==0 else sum(v*w for v,w in zip(a,b))/den

def contribution(w,d):
    if len(w)!=32 or len(d)!=32 or any(type(x) is not int for x in [*w,*d]):
        raise ValueError("XAI_VECTOR")
    return [a*b for a,b in zip(w,d)]

def top(values,k):
    return sorted(range(len(values)),key=lambda i:(-abs(values[i]),i))[:k]

def summarize(values):
    v=[x for x in values if x is not None]
    return {"n":len(v),"undefined":len(values)-len(v),
            "mean":statistics.mean(v) if v else None,
            "median":statistics.median(v) if v else None}

def audit(native,readout):
    if native["candidate_sha"]!=readout["candidate_sha"]:raise ValueError("XAI_JOIN")
    if set(readout["groups"])!={str(i) for i in range(8)}:raise ValueError("XAI_BUCKETS")
    rng=random.Random(SEED)
    counts=Counter();rows=[];agg=defaultdict(list)
    seen=set()
    for r in native["records"]:
        if r["case"] in seen:raise ValueError("XAI_DUPLICATE")
        seen.add(r["case"])
        if [x["uci"] for x in r["children"]]!=r["pair"]:raise ValueError("XAI_PAIR")
        for c in r["children"]:
            x=c.get("activation")
            if not x:continue
            g=readout["groups"][str(x["meta"][0])]
            y=sum(contribution(g["weights"],x["ac1"]))+g["bias"]
            if y!=x["scalar"][0]:raise ValueError("XAI_RAW_PARITY")
            counts["verified_children"]+=1
        if r["split"]!="test":continue
        counts["test_roots"]+=1
        a,b=[c.get("activation") for c in r["children"]]
        if not a or not b:
            counts["missing_pair"]+=1;continue
        if a["meta"][0]!=b["meta"][0]:
            counts["different_bucket"]+=1;continue
        w=readout["groups"][str(a["meta"][0])]["weights"]
        d=[x-y for x,y in zip(a["ac1"],b["ac1"])]
        c=contribution(w,d);target=a["scalar"][0]-b["scalar"][0]
        if sum(c)!=target:raise ValueError("XAI_GAP_PARITY")
        counts["same_bucket_pairs"]+=1
        # Compare original readout with shuffled coefficient vectors.
        # |delta activation| is exactly invariant to this parameter control.
        active=[i for i,x in enumerate(d) if x!=0]
        counts["active_coordinates"]+=len(active)
        controls=[]
        for _ in range(REPEATS):
            wp=w.copy();rng.shuffle(wp);cp=contribution(wp,d)
            controls.append({"signed_rank":spearman(c,cp),
                             "absolute_rank":spearman(list(map(abs,c)),list(map(abs,cp))),
                             "output_delta_changed":sum(cp)!=target,
                             "active_absolute_rank":spearman([abs(c[i]) for i in active],[abs(cp[i]) for i in active]) if len(active)>=2 else None,
                             "active_signed_rank":spearman([c[i] for i in active],[cp[i] for i in active]) if len(active)>=2 else None,
                             "top4_overlap":len(set(top(c,4))&set(top(cp,4)))/4,
                             "active_sign_agreement":sum((c[i]>0)-(c[i]<0)==(cp[i]>0)-(cp[i]<0) for i in active)/len(active) if active else None})
        # Evaluate ranking methods using the same real contributions when
        # retaining channels. Absolute gap error is not necessarily monotone
        # because positive and negative terms can cancel.
        methods={"weight_times_delta":c,"activation_only":d,"weight_only":w}
        errors={}
        for name,values in methods.items():
            errors[name]={}
            for k in KS:
                error=abs(target-sum(c[i] for i in top(values,k)))
                errors[name][str(k)]=error
                agg[name+"_k"+str(k)].append(error)
        for name in ("signed_rank","absolute_rank","active_absolute_rank","active_signed_rank","top4_overlap","active_sign_agreement"):
            agg[name].append(summarize([x[name] for x in controls])["mean"])
        agg["changed_fraction"].append(sum(x["output_delta_changed"] for x in controls)/REPEATS)
        agg["activation_control_rank"].append(spearman(list(map(abs,d)),list(map(abs,d))))
        rows.append({"case":r["case"],"bucket":a["meta"][0],"gap_raw":target,"active_coordinates":len(active),
                     "controls":controls,"errors":errors})
    if counts["verified_children"]!=706:raise ValueError("XAI_ARCHIVE_COUNT")
    return {"summary":{"counts":dict(counts),"metrics":{k:summarize(v) for k,v in agg.items()},
                       "seed":SEED,"controls_per_pair":REPEATS},"rows":rows,
            "scope":"offline isolated fc2 affine contrast; real archived activation/weights, shuffled readout control only; not native search, semantic causality, or independent transfer"}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("native");p.add_argument("readout");p.add_argument("--output",default="nnue-xai-sanity.json")
    a=p.parse_args()
    result=audit(load(a.native,NATIVE_ZIP,"R82B_ACTIVATIONS.json"),
                 load(a.readout,READOUT_ZIP,"R83B_READOUT.json"))
    Path(a.output).write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("NNUE_XAI_SUMMARY",json.dumps(result["summary"]),flush=True)
