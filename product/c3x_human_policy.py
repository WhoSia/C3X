"""Human behavior policy utilities: probability, coverage, and online belief updates.
No chess strength or cognition claims are made by these distributions."""
from __future__ import annotations
import math
from collections.abc import Mapping

ANCHORS=(1200,1800,2400)
EPS=1e-12

def validate(p,legal=None):
    if not isinstance(p,Mapping) or not p:raise ValueError("HUMAN_POLICY_EMPTY")
    if legal is not None and set(p)!=set(legal):raise ValueError("HUMAN_POLICY_LEGAL_SET")
    if any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=1 for v in p.values()):raise ValueError("HUMAN_POLICY_VALUE")
    if abs(math.fsum(p.values())-1)>1e-5:raise ValueError("HUMAN_POLICY_MASS")
    return dict(p)

def ranked(p):
    return sorted(validate(p),key=lambda a:(-p[a],a))

def prior(anchor):
    if anchor not in ANCHORS:raise ValueError("HUMAN_POLICY_ANCHOR")
    return {r:0.7 if r==anchor else 0.15 for r in ANCHORS}

def mixture(policies,weights):
    if set(policies)!=set(weights) or not policies:raise ValueError("HUMAN_POLICY_WEIGHT_KEYS")
    legal=set(next(iter(policies.values())))
    for p in policies.values():validate(p,legal)
    if any(not math.isfinite(w) or w<0 for w in weights.values()) or abs(math.fsum(weights.values())-1)>1e-9:raise ValueError("HUMAN_POLICY_WEIGHTS")
    return validate({a:math.fsum(weights[r]*policies[r][a] for r in weights) for a in sorted(legal)})

def posterior(weights,observations):
    """Each observation is (policies at a past position, its actual move)."""
    if not weights or any(not math.isfinite(w) or w<0 for w in weights.values()) or abs(math.fsum(weights.values())-1)>1e-9:raise ValueError("HUMAN_POLICY_WEIGHTS")
    logs={r:math.log(w) if w>0 else -math.inf for r,w in weights.items()}
    for ps,played in observations:
        if set(ps)!=set(weights):raise ValueError("HUMAN_POLICY_WEIGHT_KEYS")
        legal=set(next(iter(ps.values())))
        if played not in legal:raise ValueError("HUMAN_POLICY_PLAYED")
        for r,p in ps.items():
            validate(p,legal);logs[r]+=math.log(max(EPS,p[played]))
    m=max(logs.values());den=math.fsum(math.exp(v-m) for v in logs.values())
    return {r:math.exp(v-m)/den for r,v in logs.items()}

def candidate_portfolio(p,mandatory,k=2):
    """Maximum model mass for at most k additional distinct legal candidates."""
    p=validate(p);order=ranked(p);base=list(dict.fromkeys(mandatory))
    if not set(base)<=set(p) or type(k) is not int or not 0<=k<=10:raise ValueError("HUMAN_POLICY_BUDGET")
    top=order[:k];old=list(dict.fromkeys(base+top))
    extra=[a for a in order if a not in base][:k]
    new=base+extra
    return {"mandatory":base,"top_human":top,"additional":extra,"old_union":old,"new_union":new,
            "old_mass":math.fsum(p[a] for a in old),"new_mass":math.fsum(p[a] for a in new),
            "additional_budget":k,"old_extra_count":len(old)-len(base),"new_extra_count":len(extra)}

def metrics(p,played):
    p=validate(p)
    if played not in p:raise ValueError("HUMAN_POLICY_PLAYED")
    order=ranked(p);rank=order.index(played)+1
    return {"top1":rank==1,"top3":rank<=3,"rank":rank,"nll":-math.log(max(EPS,p[played])),"brier":math.fsum((v-(a==played))**2 for a,v in p.items())}

def continuation(p,engine_move):
    p=validate(p)
    if engine_move not in p:raise ValueError("HUMAN_POLICY_CONTINUATION")
    order=ranked(p)
    return {"engine_move":engine_move,"engine_probability":p[engine_move],"engine_rank":order.index(engine_move)+1,
            "human_top_move":order[0],"human_top_probability":p[order[0]],"legal_moves":len(p),
            "scope":"same-action likelihood, not strategic compatibility or measured human success"}
