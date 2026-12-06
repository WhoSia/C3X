"""Selective evidence statements from matched-reply contrasts.

A profile counts supporting, opposite, neutral/unresolved, and short cases.
It never promotes a metric to a strategic reason or a causal explanation.
"""
from collections import Counter

def contrast_profiles(pairs):
    if len({p["reply"] for p in pairs})!=len(pairs):
        raise ValueError("PROFILE_DUPLICATE_REPLY")
    complete=[];short=[]
    for p in pairs:
        c=p["contrast"]
        if c["status"]=="SHORT":
            if c["effects"]:raise ValueError("PROFILE_SHORT_EFFECT")
            short.append(p["reply"])
        elif c["status"]=="COMPLETE":
            effects=c["effects"]
            keys=[e["metric"] for e in effects]
            if len(keys)!=len(set(keys)) or any(e["direction"] not in (-1,1) for e in effects):
                raise ValueError("PROFILE_EFFECT")
            complete.append((p["reply"],{e["metric"]:e for e in effects}))
        else:raise ValueError("PROFILE_STATUS")
    metrics=sorted({m for _,e in complete for m in e})
    rows=[]
    for m in metrics:
        for d in (-1,1):
            support=[];opposite=[];neutral=[];same_material=[]
            for r,es in complete:
                e=es.get(m)
                if e is None:
                    neutral.append(r)
                elif e["direction"]==d:
                    support.append(r)
                    if e["same_material_balance"]:same_material.append(r)
                else:opposite.append(r)
            if not support:continue
            # A bounded claim: all sampled replies (not all legal replies).
            label=("UNANIMOUS_OBSERVED" if len(support)>=2 and len(support)==len(pairs)
                   else "MIXED_DIRECTION" if opposite
                   else "PARTIAL_OBSERVED")
            rows.append({"metric":m,"direction":d,"status":label,
                         "support":support,"opposite":opposite,
                         "neutral_or_inconsistent":neutral,"short":list(short),
                         "same_material_support":same_material})
    return {"sampled":len(pairs),"complete":len(complete),"profiles":rows,
            "scope":"matched finite continuations; neutral includes inconsistent final directions; no claim of strategic value"}

def summarize_profiles(profile):
    return dict(Counter(row["status"] for row in profile["profiles"]))
