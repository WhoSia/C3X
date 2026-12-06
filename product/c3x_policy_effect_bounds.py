"""Partial identification of directional-effect probability under explicit reply policies.

A full legal policy may assign mass to unsearched replies. A screened policy
is conditional on its stated menu. Neither missing replies nor short PVs count
as evidence of absence. Bounds are algebraic for the chosen one-PV observation
model, not confidence intervals or guarantees over subsequent play.
"""
import math

def normalize(weights):
    if not weights or any(isinstance(v,bool) or not isinstance(v,(float,int)) or not math.isfinite(v) or v<0 for v in weights.values()):
        raise ValueError("DISTRIBUTION_WEIGHTS")
    total=math.fsum(weights.values())
    if not math.isfinite(total) or total<=0:
        raise ValueError("DISTRIBUTION_TOTAL")
    return {k:v/total for k,v in weights.items()}

def uniform(legal):
    keys=sorted(legal)
    if len(keys)!=len(set(keys)):
        raise ValueError("DISTRIBUTION_DUPLICATE")
    return normalize(dict.fromkeys(keys,1))

def rank_policy(order):
    """Explicit synthetic reciprocal-rank policy, conditional on screen."""
    if len(order)!=len(set(order)):
        raise ValueError("DISTRIBUTION_DUPLICATE")
    return normalize({r:1/(i+1) for i,r in enumerate(order)})

def validate_policy(probabilities):
    if not probabilities or any(isinstance(v,bool) or not isinstance(v,(float,int)) or not math.isfinite(v) or not 0<=v<=1 for v in probabilities.values()):
        raise ValueError("DISTRIBUTION_PROBABILITY")
    if abs(math.fsum(probabilities.values())-1)>1e-6:
        raise ValueError("DISTRIBUTION_SUM")

def effect_bounds(probabilities, observations, event):
    """Event = (metric, sign) at final two checkpoints.
    observations: reply -> replay trajectory, or None for unknown.
    """
    validate_policy(probabilities)
    if event[1] not in (-1,1):
        raise ValueError("DISTRIBUTION_EVENT")
    hit=[];miss=[];short=[];unsearched=[]
    for r,p in probabilities.items():
        t=observations.get(r)
        if t is None:
            unsearched.append(p)
        elif not t["complete"]:
            short.append(p)
        elif any(e["metric"]==event[0] and e["direction"]==event[1] and e["final_two_observed"] for e in t["effects"]):
            hit.append(p)
        else:
            miss.append(p)
    h,m,s,u=map(math.fsum,(hit,miss,short,unsearched))
    return {"lower":min(1,h),"upper":min(1,h+s+u),"hit_mass":h,"observed_absent_mass":m,
            "short_mass":s,"unsearched_mass":u,"observed_mass":h+m,
            "conditional_observed_rate":h/(h+m) if h+m>0 else None}

def difference(a,b,tolerance=1e-9):
    lo=max(-1,a["lower"]-b["upper"])
    hi=min(1,a["upper"]-b["lower"])
    return {"lower":lo,"upper":hi,
            "direction":"A_HIGHER" if lo>tolerance else "B_HIGHER" if hi< -tolerance else "UNRESOLVED"}

def coverage(probabilities, observations):
    validate_policy(probabilities)
    sampled=math.fsum(p for r,p in probabilities.items() if observations.get(r) is not None)
    complete=math.fsum(p for r,p in probabilities.items() if observations.get(r) is not None and observations[r]["complete"])
    return {"sampled_mass":sampled,"complete_mass":complete,"unsearched_mass":max(0,1-sampled),"short_mass":max(0,sampled-complete)}

def event_set(observations):
    return {(e["metric"],e["direction"]) for t in observations.values() if t is not None and t["complete"]
            for e in t["effects"] if e["final_two_observed"]}
