"""Action-granular dual-budget acquisition on a finite reported-score model.

Unqueried actions stay unknown. At every step all legal competitors remain
in the tables. Acquisition does not assume finite-search bounds certify
true minimax. One action pair buys two reports at the fixed budgets.
"""
import math
from c3x_joint_portfolio import ALL,portfolios,aggregate,affordability
from c3x_policy_effect_bounds import validate_policy
from c3x_portfolio_acquisition import JOINT

METHODS=("mass_lex","static_goal","adaptive")

def width(p):
    return math.fsum(p[g]["upper"]-p[g]["lower"] for g in JOINT)/len(JOINT)

def rank_actions(policy,masks,tables,evidence,method,weights=None):
    weights=dict.fromkeys(JOINT,1.) if weights is None else weights
    if set(weights)!=set(JOINT) or any(not math.isfinite(v) or v<0 for v in weights.values()):raise ValueError("ACTION_WEIGHTS")
    rows=[]
    for r,ms in sorted(masks.items()):
        if ms is None:continue
        unresolved=[g for g in JOINT if evidence[r][g]["possible"] and not evidence[r][g]["certain"]]
        legal=[g for g in JOINT if evidence[r][g]["legal"]]
        pending=[u for u in sorted(ms) if tables[r][0][u] is None]
        if not pending:continue
        for u in pending:
            goals=sum((ms[u]&int(g))==int(g) for g in legal)
            if method=="mass_lex":priority=(policy[r],)
            elif method=="static_goal":priority=(policy[r]*len(legal)/len(ms),goals)
            else:
                # After observations, skip resolved events in priority.
                # Witness queries reduce possible witnesses, whereas competitor
                # queries can bound all surviving witnesses. Prefer the latter
                # once witnesses have been evaluated and remain possible.
                missing_witness=sum(u in evidence[r][g]["possible"] for g in unresolved)
                observed_witness=sum(any(tables[r][0][v] is not None for v in evidence[r][g]["possible"]) for g in unresolved)
                gain=missing_witness+observed_witness
                priority=(policy[r]*math.fsum(weights[g] for g in unresolved)/len(pending),gain,missing_witness)
            rows.append((priority,r,u))
    return sorted(rows,key=lambda x:(tuple(-v for v in x[0]),x[1],x[2]))

def choose(policy,masks,tables,evidence,method):
    rows=rank_actions(policy,masks,tables,evidence,method)
    return rows[0][1:] if rows else None

def acquire_actions(policy,masks,method,budget,query,checkpoints=()):
    validate_policy(policy)
    if set(policy)!=set(masks) or method not in METHODS or type(budget) is not int or budget<0:
        raise ValueError("ACTION_ACQUIRE_CONFIG")
    tables={r:[dict.fromkeys(ms),dict.fromkeys(ms)] for r,ms in masks.items() if ms is not None}
    evidence={r:None if ms is None else portfolios(ms,tables[r]) for r,ms in masks.items()}
    current=aggregate(policy,evidence);initial=width(current)
    trace=[];snapshots={}
    for i in range(min(budget,sum(len(ms) for ms in masks.values() if ms is not None))):
        key=choose(policy,masks,tables,evidence,method)
        if key is None:raise RuntimeError("ACTION_ACQUIRE_EARLY_STOP")
        r,u=key
        reports=query(r,u)
        if len(reports)!=2 or any(not isinstance(x,dict) or x.get("uci")!=u for x in reports):
            raise ValueError("ACTION_ACQUIRE_REPORT")
        for j,x in enumerate(reports):tables[r][j][u]=x
        evidence[r]=portfolios(masks[r],tables[r])
        new=aggregate(policy,evidence);w=width(new)
        if w>width(current)+1e-9:raise ValueError("ACTION_ACQUIRE_NONMONOTONIC")
        trace.append({"reply":r,"action":u,"width":w,"contraction":width(current)-w})
        current=new
        if i+1 in checkpoints:snapshots[str(i+1)]={"width":w,"portfolio":new}
    return {"method":method,"spent":len(trace),"initial_width":initial,"final_width":width(current),
            "portfolio":current,"trace":trace,"checkpoints":snapshots,
            "scope":"fixed action-pair cost; partial finite reported scores; no true-value claim"}
