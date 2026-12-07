"""Joint affordance portfolios with finite-search score censoring.

An action must witness ALL requested goals and be within margin of every
legal competitor at BOTH budgets. Unknown scores do not become failures.
Intervals describe reported finite score uncertainty, not true chess value.
"""
import math
from c3x_policy_effect_bounds import validate_policy

GOALS=("capture","check","center_gain","mobility_gain")
ALL=(1<<len(GOALS))-1

def interval(row):
    if row is None or row["mate"] is not None or row["cp"] is None or row["bound"]=="both":
        return -math.inf,math.inf
    x=row["cp"];b=row["bound"]
    if type(x) is not int or b not in ("none","lower","upper"):raise ValueError("PORTFOLIO_SCORE")
    return (-math.inf if b=="upper" else x,math.inf if b=="lower" else x)

def top_two(rows,index):
    """Two maxima from distinct action IDs, including equal-valued ties."""
    first=second=None
    for u,pair in rows.items():
        value=pair[index]
        if first is None or value>first[1]:
            second,first=first,(u,value)
        elif second is None or value>second[1]:
            second=(u,value)
    return first,second

def affordability(scores,margin):
    if not scores or type(margin) is not int or margin<0:raise ValueError("PORTFOLIO_MARGIN")
    rows={u:interval(r) for u,r in scores.items()}
    if len(rows)==1:return set(rows),set(rows)
    upper=top_two(rows,1);lower=top_two(rows,0)
    certain=set();possible=set()
    for u,(lo,hi) in rows.items():
        rival_hi=(upper[1] if upper[0][0]==u else upper[0])[1]
        rival_lo=(lower[1] if lower[0][0]==u else lower[0])[1]
        if rival_hi-lo<=margin:certain.add(u)
        if rival_lo-hi<=margin:possible.add(u)
    return certain,possible

def portfolios(masks,score_tables=None,margin=20):
    if not masks or any(type(x) is not int or not 0<=x<=ALL for x in masks.values()):
        raise ValueError("PORTFOLIO_MASK")
    certain=set();possible=set(masks)
    if score_tables is not None:
        if len(score_tables)!=2 or any(set(t)!=set(masks) for t in score_tables):
            raise ValueError("PORTFOLIO_SUPPORT")
        certain=set(masks)
        for t in score_tables:
            c,p=affordability(t,margin);certain&=c;possible&=p
    return {str(g):{"legal":sorted(u for u,m in masks.items() if m&g==g),
                    "certain":sorted(u for u in certain if masks[u]&g==g),
                    "possible":sorted(u for u in possible if masks[u]&g==g)}
            for g in range(1,ALL+1)}

def aggregate(policy,replies):
    validate_policy(policy)
    if set(policy)!=set(replies):raise ValueError("PORTFOLIO_POLICY_SUPPORT")
    out={}
    for g in range(1,ALL+1):
        rows=[(p,replies[u]) for u,p in policy.items()]
        # Terminal reply: no subsequent own action, separate mass, not a success.
        terminal=math.fsum(p for p,r in rows if r is None)
        lower=math.fsum(p for p,r in rows if r is not None and r[str(g)]["certain"])
        upper=math.fsum(p for p,r in rows if r is not None and r[str(g)]["possible"])
        legal=math.fsum(p for p,r in rows if r is not None and r[str(g)]["legal"])
        out[str(g)]={"lower":min(1.,lower),"upper":min(1.,upper),"legal_mass":min(1.,legal),"terminal_mass":terminal}
    return out

def relation(a,b,tol=1e-9):
    lo=a["lower"]-b["upper"];hi=a["upper"]-b["lower"]
    return "A_HIGHER" if lo>tol else "B_HIGHER" if hi<-tol else "UNRESOLVED"
