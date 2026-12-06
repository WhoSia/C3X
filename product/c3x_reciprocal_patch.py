"""Reciprocal same-bucket ac1 patch design and metric audit.

Inspired by Zhang & Nanda (2024), not an LLM patching reproduction.
A/B are two actual observed child vectors. Hybrid vectors are admissible
integer states, not guaranteed to be on the natural activation manifold.
Raw fc2 is the primary outcome. Sigmoid is an explicitly synthetic
bounded transform for a metric-nonlinearity negative control.
"""
from itertools import permutations
import hashlib
import math
import statistics

WIDTH=32
LIMIT=127

def vector(x,width=WIDTH):
    if type(width) is not int or width<2 or len(x)!=width or any(type(v) is not int or not 0<=v<=LIMIT for v in x):
        raise ValueError("PATCH_VECTOR")
    return list(x)

def signed_weights(w):
    if len(w)!=WIDTH or any(type(v) is not int or not -128<=v<=127 for v in w):
        raise ValueError("PATCH_WEIGHTS")
    return list(w)

def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))

def patch(base,delta,width=WIDTH):
    a=vector(base,width)
    if len(delta)!=width or any(type(v) is not int for v in delta):
        raise ValueError("PATCH_DELTA")
    return vector([x+y for x,y in zip(a,delta)],width)

def negate(d):
    return [-v for v in d]

def choose_control(a,b,d,case):
    # Enumerate all distinct placements of the two nonzero values on
    # disjoint support. Preserve the signed multiset and both L1/L2 norms.
    # Select using hash only, no output score or weight in this choice.
    support=[i for i,x in enumerate(d) if x]
    if len(support)!=2:raise ValueError("PATCH_SUPPORT")
    values=[d[i] for i in support]
    width=len(a)
    if len(b)!=width or len(d)!=width:raise ValueError("PATCH_CONTROL_WIDTH")
    pool=[i for i in range(width) if i not in support]
    feasible=[]
    for i,j in permutations(pool,2):
        x,y=values
        if x==y and i>j:continue
        if not (0<=a[i]+x<=LIMIT and 0<=b[i]-x<=LIMIT and
                0<=a[j]+y<=LIMIT and 0<=b[j]-y<=LIMIT):continue
        feasible.append((i,j))
    if not feasible:return None,0
    i,j=min(feasible,key=lambda p:(hashlib.sha256((case+"|"+str(p)).encode()).hexdigest(),p))
    out=[0]*width;out[i],out[j]=values
    return out,len(feasible)

def design_channels(a,b,scores,case,width):
    a,b=vector(a,width),vector(b,width)
    if len(scores)!=width or any(type(x) is not int for x in scores):
        raise ValueError("PATCH_RANK_SCORE")
    d=[y-x for x,y in zip(a,b)]
    candidates=[i for i,x in enumerate(d) if x]
    if len(candidates)<2:return None
    chosen=sorted(candidates,key=lambda i:(-abs(scores[i]),i))[:2]
    single=[]
    for i in chosen:
        v=[0]*width;v[i]=d[i];single.append(v)
    pair=[x+y for x,y in zip(*single)]
    control,n=choose_control(a,b,pair,case)
    plans={"sham":[0]*width,"single_1":single[0],"single_2":single[1],"joint":pair,"full":d}
    if control is not None:plans["matched"]=control
    for v in plans.values():
        patch(a,v,width);patch(b,negate(v),width)
    return {"selected":chosen,"deltas":plans,"feasible_controls":n}

def design(a,b,w,case):
    a,b,w=vector(a),vector(b),signed_weights(w)
    return design_channels(a,b,[v*(y-x) for v,x,y in zip(w,a,b)],case,WIDTH)

def mixed0_design(a,b,case):
    a,b=vector(a,30),vector(b,30)
    # Rank only by observed activation change, no downstream response.
    return design_channels(a,b,[y-x for x,y in zip(a,b)],case,30)

def sigmoid(x):
    z=math.exp(-abs(x))
    return 1/(1+z) if x>=0 else z/(1+z)

def metric_report(base,donor,deltas,scale,*,expect_affine=True):
    if type(base) is not int or type(donor) is not int or not math.isfinite(scale) or scale<=0:
        raise ValueError("PATCH_METRIC")
    if any(type(v) is not int for v in deltas.values()):raise ValueError("PATCH_METRIC_DELTA")
    if not {"sham","single_1","single_2","joint","full"}<=set(deltas):
        raise ValueError("PATCH_METRIC_ARMS")
    if deltas["sham"]!=0 or deltas["full"]!=donor-base:
        raise ValueError("PATCH_RECIPROCAL_PARITY")
    raw_joint=deltas["joint"]-deltas["single_1"]-deltas["single_2"]
    if expect_affine and raw_joint!=0:raise ValueError("PATCH_AFFINE_INTERACTION")
    p0=sigmoid(base/scale);p1=sigmoid(donor/scale)
    bounded={k:sigmoid((base+v)/scale)-p0 for k,v in deltas.items()}
    full=donor-base
    return {"raw_deltas":deltas,"raw_recovery":{k:(v/full if full else None) for k,v in deltas.items()},
            "bounded_deltas":bounded,
            "bounded_recovery":{k:(v/(p1-p0) if abs(p1-p0)>=1e-9 else None) for k,v in bounded.items()},
            "raw_interaction":raw_joint,
            "bounded_interaction":bounded["joint"]-bounded["single_1"]-bounded["single_2"],
            "scope":"sigmoid on raw fc2 is a synthetic metric, not calibrated win probability"}

def train_scale(records):
    # Estimate one scale on historical TRAIN pairs only; no held-out fit.
    gaps=[]
    for r in records:
        if r["split"]!="train":continue
        a,b=[c.get("activation") for c in r["children"]]
        if not a or not b or a["meta"][0]!=b["meta"][0]:continue
        g=abs(a["scalar"][0]-b["scalar"][0])
        if g:gaps.append(g)
    if not gaps:raise ValueError("PATCH_SCALE_EMPTY")
    return float(statistics.median(gaps)),len(gaps)
