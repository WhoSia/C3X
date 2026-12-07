"""Frozen rule-to-raw-gap surrogates, trained without held-out output access.

Compare absolute child-level ridge to paired contrast ridge and a nuisance
only paired model. The output is fc2 raw integer units, not UCI evaluation.
No causal interpretation of a regression coefficient.
"""
import numpy as np
from c3x_conditional_alignment import matrix,standardize,ridge

NUISANCE=(0,1,4,5)

def fit_level(features,raw):
    x=matrix(features,6);y=np.asarray(raw,dtype=float)
    if y.shape!=(len(x),) or len(x)<32 or not np.isfinite(y).all():raise ValueError("SURROGATE_LEVEL")
    z,mean,scale=standardize(x)
    return (ridge(z,y-y.mean())/scale).tolist()

def fit_pair(features,raw,columns=tuple(range(6))):
    x=matrix(features,6);y=np.asarray(raw,dtype=float)
    if y.shape!=(len(x),) or len(x)<16 or not np.isfinite(y).all():raise ValueError("SURROGATE_PAIR")
    if not columns or len(set(columns))!=len(columns) or not set(columns)<=set(range(6)):raise ValueError("SURROGATE_COLUMNS")
    z=x[:,columns];scale=np.sqrt(np.mean(z*z,axis=0));scale=np.where(scale>0,scale,1.)
    c=np.zeros(6);c[list(columns)]=ridge(z/scale,y)/scale
    return c.tolist()

def predict(coefficients,delta):
    c=np.asarray(coefficients,dtype=float);x=np.asarray(delta,dtype=float)
    if c.shape!=(6,) or x.shape!=(6,) or not np.isfinite(c).all() or not np.isfinite(x).all():raise ValueError("SURROGATE_VECTOR")
    return float(c@x)
