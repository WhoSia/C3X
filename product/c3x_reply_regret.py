"""Finite-search conditional reply regret intervals.

Bounds are UCI reports at finite search, not certified game-theoretic bounds.
All inputs must share root-side perspective, candidate, and search convention.
Mate scores are not coerced into centipawns.
"""
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class Interval:
    lo: float
    hi: float

def cp_interval(score):
    if score["mate"] is not None or score["cp"] is None or score["bound"]=="both":
        return None
    cp=score["cp"]
    if type(cp) is not int:
        raise ValueError("REGRET_CP")
    bound=score["bound"]
    if bound=="none":return Interval(cp,cp)
    if bound=="lower":return Interval(cp,math.inf)
    if bound=="upper":return Interval(-math.inf,cp)
    raise ValueError("REGRET_BOUND")

def finite(x):
    return x if math.isfinite(x) else None

def regret_profile(scores,margin=30):
    """Opponent regret Q(r) - min over sampled replies.

    Exact extrema given independent reported intervals, with self excluded
    from the competing minimum. Null endpoint means unbounded, not zero.
    Entire numeric profile withheld if any report is non-CP or ambiguous.
    """
    if not scores or type(margin) is not int or margin<0:
        raise ValueError("REGRET_INPUT")
    intervals={r:cp_interval(s) for r,s in scores.items()}
    if any(v is None for v in intervals.values()):
        return {"status":"NON_CP_OR_AMBIGUOUS","sampled":len(scores),"rows":[]}
    rows=[]
    for r,v in intervals.items():
        others=[x for u,x in intervals.items() if u!=r]
        if not others:
            lo=hi=0
        else:
            lo=max(0,v.lo-min(x.hi for x in others))
            hi=max(0,v.hi-min(x.lo for x in others))
        status=("WITHIN_MARGIN" if hi<=margin else "OUTSIDE_MARGIN" if lo>margin else "UNRESOLVED")
        rows.append({"reply":r,"lower_cp":finite(lo),"upper_cp":finite(hi),"status":status})
    return {"status":"NUMERIC","sampled":len(scores),"margin_cp":margin,
            "rows":rows,"scope":"relative to sampled finite-search reports only"}
