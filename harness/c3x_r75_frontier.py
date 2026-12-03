"""R75 ordinal opportunity frontier, independent of absolute engine cp scale.

Local, conditional, finite-search evidence only. The competition rank
permits ties; rank<=k is not necessarily a set of exactly k moves.
"""
from collections import Counter
GOALSETS={"central":frozenset(("central",)),"mobility":frozenset(("mobility",)),
          "joint":frozenset(("central","mobility")),"material_control":frozenset(("material",))}
KS=(1,3,5)
ENGINES=("sf","eth")

def require(x,msg):
    if not x:raise ValueError(msg)

def frontier(rows,judge):
    require(rows and len({r["uci"] for r in rows})==len(rows),"legal support")
    unknown=any(r["goals"] is None for r in rows)
    finite=not unknown and all(r[judge]["kind"]=="CP" and type(r[judge]["cp"]) is int for r in rows)
    result={}
    for name,goal in GOALSETS.items():
        achievers=[r for r in rows if r["goals"] is not None and goal<=set(r["goals"])]
        if not achievers and not unknown:
            result[name]={"status":"IMPOSSIBLE","rank":None,"cost":None,"support":0,"legal":len(rows)}
        elif not finite:
            result[name]={"status":"UNDEFINED","rank":None,"cost":None,"support":len(achievers),"legal":len(rows)}
        else:
            best=max(r[judge]["cp"] for r in achievers)
            rank=1+sum(r[judge]["cp"]>best for r in rows)
            result[name]={"status":"FINITE","rank":rank,"cost":max(r[judge]["cp"] for r in rows)-best,
                          "support":len(achievers),"legal":len(rows),
                          "best_actions":[r["uci"] for r in achievers if r[judge]["cp"]==best]}
    return result

def affordable(record,k):
    if record["status"]=="IMPOSSIBLE":return 0
    if record["status"]!="FINITE":return None
    return int(record["rank"]<=k)

def direction(a,b):
    return None if a is None or b is None else (a>b)-(a<b)

def compare_directions(a,b):
    if a is None or b is None:return "UNDEFINED"
    if a==b:return "BOTH_TIE" if a==0 else "AGREE_NONTIE"
    return "ONE_TIE" if a==0 or b==0 else "OPPOSITE"

def compare_roots(roots,root_scores):
    require(len(roots)==2,"root cardinality")
    result={}
    for name in GOALSETS:
        result[name]={}
        for k in KS:
            counts={}
            for j in ENGINES:
                ns=[]
                for root in roots:
                    values=[affordable(p["frontier"][j][name],k) for p in root["prefixes"] if p["status"]=="OBSERVED"]
                    ns.append(sum(values) if len(root["prefixes"])==2 and len(values)==2 and None not in values else None)
                counts[j]=ns
            dirs={j:direction(*counts[j]) for j in ENGINES}
            result[name][str(k)]={"counts":counts,"directions":dirs,
                 "agreement":compare_directions(dirs["sf"],dirs["eth"]),
                 "against_eth_root":{j:compare_directions(dirs[j],root_scores["eth"]) for j in ENGINES}}
    return result

def summary(games):
    return {g:{str(k):{"agreement":dict(Counter(x["comparison"][g][str(k)]["agreement"] for x in games)),
              "against_eth_root":{j:dict(Counter(x["comparison"][g][str(k)]["against_eth_root"][j] for x in games)) for j in ENGINES}}
              for k in KS} for g in GOALSETS}
