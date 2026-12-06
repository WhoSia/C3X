"""Stratify matched effects by sampled opponent relevance.

An effect observed after an inferior reply is still a legal observation,
but must not be presented as evidence of a robust candidate preference.
No missing or ambiguous score is silently converted to a negative result.
"""
from c3x_contrast_profiles import contrast_profiles

STRATA=("BOTH_WITHIN","AT_LEAST_ONE_OUTSIDE","UNRESOLVED","UNAVAILABLE")

def qualified_effects(pairs,joint):
    pmap={p["reply"]:p for p in pairs}
    jmap={p["reply"]:p["joint_status"] for p in joint}
    if len(pmap)!=len(pairs) or len(jmap)!=len(joint):
        raise ValueError("QUALIFIED_DUPLICATE")
    if not set(jmap)<=set(pmap) or any(s not in STRATA[:-1] for s in jmap.values()):
        raise ValueError("QUALIFIED_SCOPE")
    groups={s:[] for s in STRATA}
    for reply,p in pmap.items():
        groups[jmap.get(reply,"UNAVAILABLE")].append(p)
    reports={s:contrast_profiles(g) for s,g in groups.items()}
    relevant=reports["BOTH_WITHIN"]
    repeated=[p for p in relevant["profiles"] if len(p["support"])>=2]
    return {"strata":reports,
            "relevant_complete_pairs":relevant["complete"],
            "repeated_relevant_effects":repeated,
            "scope":"observed equal-horizon contrasts within sampled relevance strata only; no causal or strategic value guarantee"}
