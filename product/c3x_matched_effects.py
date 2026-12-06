"""Matched-reply effect contrast: exact finite observations, not causal attribution."""
from c3x_effect_trajectory import direction

def _checkpoints(path):
    return {c["ply"]:c["values"] for c in path["checkpoints"]}

def paired_effects(a,b,horizon=8):
    """Both trajectories are from the same root and after the same first reply.
    Direction is A minus B at the final two equal-parity checkpoints.
    Caller supplies legally replayed paths, not arbitrary LLM assertions.
    """
    if a["horizon"]!=horizon or b["horizon"]!=horizon:
        raise ValueError("PAIR_EFFECT_HORIZON")
    x,y=_checkpoints(a),_checkpoints(b)
    if x[0]!=y[0]:raise ValueError("PAIR_EFFECT_ROOT")
    if not a["complete"] or not b["complete"]:
        return {"status":"SHORT","effects":[]}
    effects=[]
    for metric in sorted(x[0]):
        ds=[x[p][metric]-y[p][metric] for p in (horizon-2,horizon)]
        signs=[direction(d,metric) for d in ds]
        if signs[0]==signs[1] and signs[0]!=0:
            effects.append({"metric":metric,"direction":signs[0],"deltas":ds,
                "same_material_balance":all(x[p]["material_balance"]==y[p]["material_balance"]
                                            for p in (horizon-2,horizon))})
    return {"status":"COMPLETE","effects":effects}

def summarize_pairs(pairs):
    if len({p["reply"] for p in pairs})!=len(pairs):
        raise ValueError("PAIR_EFFECT_DUPLICATE")
    complete=[p for p in pairs if p["contrast"]["status"]=="COMPLETE"]
    counts={}
    for p in complete:
        for e in p["contrast"]["effects"]:
            k=(e["metric"],e["direction"])
            counts.setdefault(k,[]).append(p["reply"])
    return {"sampled":len(pairs),"complete":len(complete),
            "recurring":[{"metric":m,"direction":d,"support":len(v),"replies":v}
                        for (m,d),v in sorted(counts.items()) if len(v)>=2]}

def score_gap(a,b):
    if any(s["bound"]!="none" or s["mate"] is not None or s["cp"] is None for s in (a,b)):
        return None
    return a["cp"]-b["cp"]
