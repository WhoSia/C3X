"""Cost-aware reply-block acquisition for joint portfolios.

Selection sees only legal goal masks, policy weights and known block cost.
A block buys both fixed-budget forced-score tables for every legal action.
No unknown value is used to select a block. The goal-aware ranking maximizes
an upper bound on interval contraction per requested action-pair cost, not
an estimate of realized information gain.
"""
import math
from c3x_joint_portfolio import ALL,portfolios,aggregate
from c3x_policy_effect_bounds import validate_policy

JOINT=tuple(str(g) for g in range(1,ALL+1) if g.bit_count()>1)
METHODS=("mass","mass_cost","joint_cost")
FAIR_METHODS=("mass_filtered","mass_cost_filtered","joint_cost_filtered")

def rank_blocks(policy,masks_by_reply,remaining,method,budget):
    validate_policy(policy)
    if set(policy)!=set(masks_by_reply) or not set(remaining)<=set(policy):
        raise ValueError("ACQUIRE_SUPPORT")
    if method not in METHODS+FAIR_METHODS or type(budget) is not int or budget<0:
        raise ValueError("ACQUIRE_CONFIG")
    filtered=method in FAIR_METHODS
    base=method.removesuffix("_filtered")
    rows=[]
    for r in sorted(remaining):
        masks=masks_by_reply[r]
        if masks is None:continue
        cost=len(masks)
        if not cost or cost>budget:continue
        legal=portfolios(masks)
        joint=sum(bool(legal[g]["legal"]) for g in JOINT)
        p=policy[r]
        if p==0:continue
        utility=p if base=="mass" else p/cost if base=="mass_cost" else p*joint/(len(JOINT)*cost)
        if (filtered or base=="joint_cost") and joint==0:continue
        rows.append((r,utility,cost,joint))
    return sorted(rows,key=lambda x:(-x[1],x[0]))

def acquire(policy,masks_by_reply,method,budget,query,*,checkpoints=None):
    remaining=set(policy)
    evidence={r:None if m is None else portfolios(m) for r,m in masks_by_reply.items()}
    spent=0;trace=[]
    before=aggregate(policy,evidence)
    width=lambda x:math.fsum(x[g]["upper"]-x[g]["lower"] for g in JOINT)/len(JOINT)
    initial=width(before)
    while True:
        if method in FAIR_METHODS and width(before)<=1e-12:break
        ranked=rank_blocks(policy,masks_by_reply,remaining,method,budget-spent)
        if not ranked:break
        r,utility,cost,joint=ranked[0]
        tables=query(r)
        new=portfolios(masks_by_reply[r],tables)
        evidence[r]=new;remaining.remove(r);spent+=cost
        after=aggregate(policy,evidence)
        w=width(after)
        if w>width(before)+1e-9:raise ValueError("ACQUIRE_NONMONOTONIC")
        trace.append({"reply":r,"cost":cost,"cumulative_cost":spent,"priority":utility,
                      "legal_joint_goals":joint,"width":w,"contraction":width(before)-w})
        before=after
    return {"method":method,"budget_action_pairs":budget,"spent_action_pairs":spent,
            "initial_joint_width":initial,"final_joint_width":width(before),
            "trace":trace,"portfolio":before,
            "scope":"block selection bound; no estimated value oracle; two searches per action pair"}
