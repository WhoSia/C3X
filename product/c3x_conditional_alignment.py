"""Train-only conditional coordinate alignment for local semantic tests.

This is NOT DAS and not a causal abstraction by construction. High-level
surrogate fitted from chess rule features predicts a raw readout change
under a single-feature substitution. Separately fit feature-to-channel
association after residualizing nuisance features. A held-out coordinate
exchange tests the two predictions without using donor output to choose
coordinates. All low-level output changes are exact affine arithmetic.
"""
import numpy as np

TARGETS=(2,3) # root mover / opponent geometric attack counts
WIDTH=32
RIDGE=1.0

def matrix(x,n):
    a=np.asarray(x,dtype=float)
    if a.ndim!=2 or a.shape[1]!=n or not np.isfinite(a).all():raise ValueError("ALIGN_MATRIX")
    return a

def standardize(x):
    mean=x.mean(axis=0);scale=x.std(axis=0)
    scale=np.where(scale>0,scale,1.)
    return (x-mean)/scale,mean,scale

def ridge(x,y):
    return np.linalg.solve(x.T@x+RIDGE*np.eye(x.shape[1]),x.T@y)

def fit(features,activation,raw,target):
    f=matrix(features,6);h=matrix(activation,WIDTH);y=np.asarray(raw,dtype=float)
    if target not in TARGETS or len(f)<32 or len(f)!=len(h) or y.shape!=(len(f),) or not np.isfinite(y).all():
        raise ValueError("ALIGN_TRAIN")
    F,mean,scale=standardize(f);H,_,_=standardize(h)
    nuisance=[i for i in range(6) if i!=target]
    z=F[:,nuisance];t=F[:,target]
    t=t-z@ridge(z,t)
    hr=H-z@ridge(z,H)
    den=np.linalg.norm(hr,axis=0)*np.linalg.norm(t)
    assoc=np.divide(t@hr,den,out=np.zeros(WIDTH),where=den>1e-12)
    # Independent feature-only output fit: no activation inputs.
    coefficients=ridge(F,y-y.mean())/scale
    return {"target":target,"association":assoc.tolist(),"rank":sorted(range(WIDTH),key=lambda i:(-abs(assoc[i]),i)),
            "coefficient_raw_per_unit":float(coefficients[target]),
            "train_rows":len(f),"feature_coefficients":coefficients.tolist()}

def exchange_delta(base,donor,weights,indices):
    if any(len(v)!=WIDTH for v in (base,donor,weights)) or len(set(indices))!=len(indices) or any(type(i) is not int or not 0<=i<WIDTH for i in indices):
        raise ValueError("ALIGN_COORDINATES")
    if any(type(v) is not int or not 0<=v<=127 for v in [*base,*donor]):raise ValueError("ALIGN_ACTIVATION")
    return sum(weights[i]*(donor[i]-base[i]) for i in indices)

def eligible_pair(a,b,target,tolerance):
    if target not in TARGETS or tolerance not in (0,2,5):raise ValueError("ALIGN_MATCH")
    if a["case"]==b["case"] or a["family"]==b["family"] or a["bucket"]!=b["bucket"] or a["turn"]!=b["turn"]:return False
    x,y=a["features"],b["features"]
    return (all(x[i]==y[i] for i in (0,4,5)) and abs(x[target]-y[target])>=3
            and abs(x[1]-y[1])<=tolerance and abs(x[5-target]-y[5-target])<=tolerance)
