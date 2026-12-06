"""Policy mass scheduling under equal per-query requested cost.

Greedy mass is optimal for additive sampled mass in a fixed pool with
equal cost and independent selection, not necessarily complete mass,
wall time, information gain, or explanation quality.
"""
import math
from c3x_policy_effect_bounds import validate_policy

def mass_schedule(branches, policy_weights, budget, *, balanced=False):
    if type(budget) is not int or budget<0 or not branches:
        raise ValueError("MASS_BUDGET")
    validate_policy(policy_weights)
    names=sorted(branches)
    pool=[]
    for name in names:
        b=branches[name]
        candidates=b["available"]
        if len(candidates)!=len(set(candidates)):
            raise ValueError("MASS_DUPLICATE")
        for p in policy_weights:
            validate_policy(b["policies"][p])
            if not set(candidates)<=set(b["policies"][p]):
                raise ValueError("MASS_SCOPE")
        for reply in candidates:
            value=math.fsum(w*b["policies"][p][reply] for p,w in policy_weights.items())
            pool.append((name,reply,value))
    selected=[];counts=dict.fromkeys(names,0)
    while pool and len(selected)<budget:
        allowed=pool
        if balanced:
            min_count=min(counts[name] for name,_,_ in pool)
            allowed=[x for x in pool if counts[x[0]]==min_count]
        row=min(allowed,key=lambda x:(-x[2],x[0],x[1]))
        pool.remove(row)
        name,reply,value=row
        counts[name]+=1
        selected.append({"branch":name,"reply":reply,"weighted_mass":value})
    return selected
