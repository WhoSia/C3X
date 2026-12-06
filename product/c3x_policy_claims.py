"""Structured policy-contrast claim checking, not natural-language verification.

Only accept a direction and optional minimum probability gap when the
observed-mass interval entails it. Input observations must originate from
validated replay, not a model-generated trajectory.
"""
import hashlib
import json
import math
from c3x_policy_effect_bounds import effect_bounds,difference,event_set

def verify_claim(a,b,claim):
    fields={"policy","metric","effect_direction","relation","min_gap"}
    if not isinstance(claim,dict) or set(claim)!=fields:
        raise ValueError("CLAIM_FIELDS")
    policy=claim["policy"];metric=claim["metric"];sign=claim["effect_direction"]
    relation=claim["relation"];gap=claim["min_gap"]
    if not isinstance(policy,str) or not isinstance(metric,str) or type(sign) is not int or sign not in (-1,1):
        raise ValueError("CLAIM_EVENT")
    if relation not in ("A_HIGHER","B_HIGHER") or isinstance(gap,bool) or not isinstance(gap,(int,float)) or not math.isfinite(gap) or not 0<=gap<=1:
        raise ValueError("CLAIM_RELATION")
    if policy not in a["policies"] or policy not in b["policies"]:
        return {"status":"UNAVAILABLE_POLICY"}
    event=(metric,sign)
    oa,ob=a["observations"],b["observations"]
    if event not in event_set(oa)|event_set(ob):
        return {"status":"NO_OBSERVED_EVENT"}
    pa,pb=a["policies"][policy],b["policies"][policy]
    x,y=effect_bounds(pa,oa,event),effect_bounds(pb,ob,event)
    delta=difference(x,y)
    lower=delta["lower"] if relation=="A_HIGHER" else -delta["upper"]
    upper=delta["upper"] if relation=="A_HIGHER" else -delta["lower"]
    # Use the same strict direction tolerance as difference().
    if lower>1e-9 and lower+1e-9>=gap:
        status="SUPPORTED"
    elif upper<=1e-9 or upper+1e-9<gap:
        status="CONTRADICTED_BY_INTERVAL"
    else:
        status="UNRESOLVED"
    evidence={"candidate_a":a["uci"],"candidate_b":b["uci"],"claim":claim,
              "a":x,"b":y,"difference":delta,
              "policy_a":pa,"policy_b":pb,"observations_a":oa,"observations_b":ob}
    fingerprint=hashlib.sha256(json.dumps(evidence,sort_keys=True,ensure_ascii=False,
        separators=(",",":"),allow_nan=False).encode()).hexdigest()
    return {"status":status,"claim":dict(claim),"a":x,"b":y,"difference":delta,
            "evidence_id":"sha256:"+fingerprint,
            "scope":"finite one-PV effect frequency under named supplied policy; not a causal explanation or natural-language verifier"}
