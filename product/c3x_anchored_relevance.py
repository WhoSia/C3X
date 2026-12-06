"""Compare finite opponent relevance before/after adding candidate-specific replies."""
from c3x_reply_regret import regret_profile

def anchored_relevance(shared, extra, margin=30):
    if not shared or set(shared)&set(extra):
        raise ValueError("RELEVANCE_OVERLAP_OR_EMPTY")
    before=regret_profile(shared,margin)
    after=regret_profile({**shared,**extra},margin)
    old={r["reply"]:r for r in before["rows"]}
    new={r["reply"]:r for r in after["rows"]}
    transitions=[]
    if old and new:
        for reply in shared:
            a,b=old[reply],new[reply]
            # In exact interval algebra adding alternatives cannot decrease
            # the attainable regret range for an existing reply.
            if b["lower_cp"]<a["lower_cp"] or (
                a["upper_cp"] is None and b["upper_cp"] is not None
            ) or (a["upper_cp"] is not None and b["upper_cp"] is not None
                  and b["upper_cp"]<a["upper_cp"]):
                raise ValueError("RELEVANCE_MONOTONICITY")
            transitions.append({"reply":reply,"before":a,"after":b})
    return {"shared":len(shared),"extra":len(extra),"before":before,"after":after,
            "transitions":transitions,
            "scope":"sampled alternatives plus candidate-specific anchor; not full legal reply optimum"}

def joint_relevance(a,b):
    """Only compare shared replies; no cross-candidate score subtraction."""
    x={r["reply"]:r["after"]["status"] for r in a["transitions"]}
    y={r["reply"]:r["after"]["status"] for r in b["transitions"]}
    return [{"reply":r,"a":x[r],"b":y[r],
             "joint_status":"BOTH_WITHIN" if x[r]==y[r]=="WITHIN_MARGIN"
                 else "AT_LEAST_ONE_OUTSIDE" if "OUTSIDE_MARGIN" in (x[r],y[r])
                 else "UNRESOLVED"} for r in sorted(set(x)&set(y))]
