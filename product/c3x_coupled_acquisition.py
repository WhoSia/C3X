"""Joint root-budget acquisition aimed at resolving candidate contrasts.

Each action pair is acquired once at the two declared finite node budgets.
Use only observed partial score tables, legal masks, and policy mass.
The priority is a heuristic, not expected information gain or proof of
value of information. Unqueried competitors remain unknown.
"""
import math
from c3x_joint_portfolio import portfolios,aggregate,relation
from c3x_action_acquisition import JOINT,rank_actions,width

def goal_weights(a,b):
    out={}
    for g in JOINT:
        x,y=a[g],b[g]
        if relation(x,y)!="UNRESOLVED":
            out[g]=0.
            continue
        # Required contraction towards either direction of strict dominance.
        need=max(0.,min(x["upper"]-y["lower"],y["upper"]-x["lower"]))
        out[g]=1./(.05+need) if x["upper"]>x["lower"] or y["upper"]>y["lower"] else 0.
    return out

def acquire_comparison(policies,masks,budget,query,checkpoints=()):
    if len(policies)!=2 or len(masks)!=2 or type(budget) is not int or budget<0:
        raise ValueError("COUPLED_CONFIG")
    tables=[{r:[dict.fromkeys(ms),dict.fromkeys(ms)] for r,ms in m.items() if ms is not None} for m in masks]
    evidence=[{r:None if ms is None else portfolios(ms,tables[i][r]) for r,ms in m.items()} for i,m in enumerate(masks)]
    current=[aggregate(p,e) for p,e in zip(policies,evidence)]
    def snapshot():
        return {"width":sum(width(x) for x in current)/2,
                "resolved":sum(relation(current[0][g],current[1][g])!="UNRESOLVED" for g in JOINT),
                "portfolios":current.copy()}
    initial=snapshot();trace=[];saved={};spent=[0,0]
    for step in range(min(budget,sum(len(ms) for m in masks for ms in m.values() if ms is not None))):
        weights=goal_weights(*current)
        options=[]
        for i in range(2):
            ranks=rank_actions(policies[i],masks[i],tables[i],evidence[i],"adaptive",weights)
            if ranks:
                priority,r,u=ranks[0]
                options.append((priority,i,r,u))
        if not options:raise RuntimeError("COUPLED_EARLY_STOP")
        _,i,r,u=min(options,key=lambda x:(tuple(-v for v in x[0]),spent[x[1]],x[1],x[2],x[3]))
        reports=query(i,r,u)
        if len(reports)!=2 or any(not isinstance(x,dict) or x.get("uci")!=u for x in reports):raise ValueError("COUPLED_REPORT")
        before=snapshot()
        for j,x in enumerate(reports):tables[i][r][j][u]=x
        evidence[i][r]=portfolios(masks[i][r],tables[i][r])
        current[i]=aggregate(policies[i],evidence[i]);spent[i]+=1
        after=snapshot()
        if after["width"]>before["width"]+1e-9 or after["resolved"]<before["resolved"]:raise ValueError("COUPLED_NONMONOTONIC")
        trace.append({"candidate_index":i,"reply":r,"action":u,"width":after["width"],"resolved":after["resolved"]})
        if step+1 in checkpoints:saved[str(step+1)]=after
    return {"initial":initial,"final":snapshot(),"spent":spent,"trace":trace,"checkpoints":saved,
            "scope":"comparison-oriented heuristic acquisition; fixed action-pair count; partial finite reports"}
