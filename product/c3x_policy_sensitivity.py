"""Sensitivity of one finite effect contrast across named reply policies.

Do not average conflicting policies or assume independence. A robust
direction is an intersection of entailments for the declared policy family.
"""
import math

def sensitivity(intervals,tolerance=1e-9):
    if not intervals or not math.isfinite(tolerance) or tolerance<0:
        raise ValueError("POLICY_SENSITIVITY_INPUT")
    directions={}
    for name,x in intervals.items():
        lo,hi=x["lower"],x["upper"]
        if not all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) for v in (lo,hi)) or not -1<=lo<=hi<=1:
            raise ValueError("POLICY_SENSITIVITY_INTERVAL")
        directions[name]="A_HIGHER" if lo>tolerance else "B_HIGHER" if hi< -tolerance else "UNRESOLVED"
    a=sorted(n for n,d in directions.items() if d=="A_HIGHER")
    b=sorted(n for n,d in directions.items() if d=="B_HIGHER")
    u=sorted(n for n,d in directions.items() if d=="UNRESOLVED")
    status=("POLICY_CONFLICT" if a and b else
            "ROBUST_A" if a and not u else
            "ROBUST_B" if b and not u else
            "PARTIAL_DIRECTION" if a or b else "UNRESOLVED")
    # Union envelope describes the range across the declared policy family,
    # not a pooled probability estimate.
    envelope={"lower":min(x["lower"] for x in intervals.values()),
              "upper":max(x["upper"] for x in intervals.values())}
    return {"status":status,"a_higher":a,"b_higher":b,"unresolved":u,
            "envelope":envelope,"scope":"declared finite reply-policy family only"}

def compare_family(comparisons,names):
    if not names or len(names)!=len(set(names)) or not set(names)<=set(comparisons):
        raise ValueError("POLICY_SENSITIVITY_FAMILY")
    maps={}
    for name in names:
        events=comparisons[name]["events"]
        d={(e["metric"],e["direction"]):e["difference"] for e in events}
        if len(d)!=len(events):
            raise ValueError("POLICY_SENSITIVITY_DUPLICATE")
        maps[name]=d
    keys=set(maps[names[0]])
    if any(set(d)!=keys for d in maps.values()):
        raise ValueError("POLICY_SENSITIVITY_EVENT_SCOPE")
    return [{"metric":m,"direction":d,**sensitivity({n:maps[n][(m,d)] for n in names})}
            for m,d in sorted(keys)]
