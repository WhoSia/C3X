"""Exact cardinality-constrained signed affine gap reconstruction.

A meet-in-the-middle oracle for a local already-observed raw scalar.
It minimizes absolute reconstruction error, NOT causal/semantic importance.
Count all cooptimal subsets, with deterministic lexicographic witness.
Zero-contribution channels are excluded to avoid artificial multiplicity.
"""
from bisect import bisect_left
from itertools import combinations

MAX_WIDTH=32

def groups(items,k):
    # Map (cardinality, sum) to (multiplicity, lexicographic witness).
    out=[{} for _ in range(k+1)]
    for n in range(min(k,len(items))+1):
        for subset in combinations(items,n):
            value=sum(v for _,v in subset)
            ids=tuple(i for i,_ in subset)
            count,witness=out[n].get(value,(0,ids))
            out[n][value]=(count+1,min(witness,ids))
    return out

def optimal_subset(contributions,k):
    if not 1<=len(contributions)<=MAX_WIDTH or any(type(v) is not int for v in contributions):
        raise ValueError("SUBSET_CONTRIBUTIONS")
    if type(k) is not int or not 0<=k<=MAX_WIDTH:
        raise ValueError("SUBSET_CARDINALITY")
    active=[(i,v) for i,v in enumerate(contributions) if v]
    m=min(k,len(active))
    target=sum(contributions)
    mid=len(active)//2
    left=groups(active[:mid],m);right=groups(active[mid:],m)
    sorted_right=[sorted(g) for g in right]
    best=None;count=0;witness=None;selected_sum=None
    for n,lg in enumerate(left):
        rg=right[m-n];rs=sorted_right[m-n]
        if not rs:continue
        for s,(lc,li) in lg.items():
            i=bisect_left(rs,target-s)
            for j in {i-1,i}:
                if not 0<=j<len(rs):continue
                t=rs[j];rc,ri=rg[t]
                error=abs(target-s-t);candidate=li+ri
                if best is None or error<best:
                    best,count,witness,selected_sum=error,lc*rc,candidate,s+t
                elif error==best:
                    count+=lc*rc
                    if candidate<witness:witness,selected_sum=candidate,s+t
    if best is None:raise RuntimeError("SUBSET_EMPTY")
    return {"requested_k":k,"effective_k":m,"active":len(active),"target":target,
            "sum":selected_sum,"error":best,"indices":list(witness),
            "cooptimal_count":count,
            "scope":"exact cardinality among nonzero contributions; target already observed; no semantic uniqueness"}

def ranking_error(contributions,ranking,k):
    if len(ranking)!=len(contributions) or any(type(v) is not int for v in ranking):
        raise ValueError("SUBSET_RANKING")
    active=[i for i,v in enumerate(contributions) if v]
    chosen=sorted(active,key=lambda i:(-abs(ranking[i]),i))[:k]
    return abs(sum(contributions)-sum(contributions[i] for i in chosen))
