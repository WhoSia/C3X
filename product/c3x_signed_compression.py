"""Exact cardinality-constrained signed sum compression.

A scalar-fit oracle is deliberately distinguished from explanatory fidelity:
it can select cancelling or coincidentally fitting terms. Meet-in-the-middle
has O(2^(n/2)) subset storage and preserves actual channel contributions.
"""
from bisect import bisect_left
from collections import defaultdict

def halves(values,offset,k):
    groups=defaultdict(list)
    def visit(i,s,indices):
        if i==len(values):
            groups[len(indices)].append((s,indices));return
        visit(i+1,s,indices)
        if len(indices)<k:visit(i+1,s+values[i],indices+(offset+i,))
    visit(0,0,())
    return groups

def exact_subset(values,k):
    n=len(values)
    if n>32 or type(k) is not int or not 0<=k<=n or any(type(v) is not int for v in values):
        raise ValueError("SUBSET_SCOPE")
    target=sum(values);mid=n//2
    a,b=halves(values[:mid],0,k),halves(values[mid:],mid,k)
    best=None
    for size,rows in a.items():
        if k-size not in b:continue
        # Collapse equal right sums with lexicographic tie breaking.
        right={}
        for s,idx in b[k-size]:
            if s not in right or idx<right[s]:right[s]=idx
        sums=sorted(right)
        for s,idx in rows:
            pos=bisect_left(sums,target-s)
            for j in (pos-1,pos):
                if 0<=j<len(sums):
                    t=sums[j];key=(abs(target-s-t),idx+right[t])
                    if best is None or key<best:best=key
    return {"indices":list(best[1]),"error":best[0]}

def greedy_signed(values,k):
    if type(k) is not int or not 0<=k<=len(values):raise ValueError("SUBSET_SCOPE")
    target=sum(values);total=0;chosen=[]
    for _ in range(k):
        i=min((i for i in range(len(values)) if i not in chosen),key=lambda i:(abs(target-total-values[i]),i))
        chosen.append(i);total+=values[i]
    return {"indices":sorted(chosen),"error":abs(target-total)}

def omission_bound(values,indices):
    chosen=set(indices)
    return sum(abs(v) for i,v in enumerate(values) if i not in chosen)
