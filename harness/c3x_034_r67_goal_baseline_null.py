#!/usr/bin/env python3
"""R67 retrospective baseline and combinatorial size-null audit."""
import argparse,json,math
from pathlib import Path
from collections import Counter
import chess
from c3x_033_r64_macro_plan_contrast import metrics,hits,after,sha,require,write
R64="03116f7b0bb3bd18148852cd16149e3ee3568be0b47f87a83b3eada333be7208"
R66="d63bb0d57c3319f8ec115aa2b042c170f9858b9a6a871a5b531a00140bdca8de"
GOALS=("central_influence","minor_mobility","king_zone_pressure")
def choose(n,k):return math.comb(n,k) if 0<=k<=n else 0
def audit_mask(legal,mask,scores):
    n,k=len(legal),len(mask);out={"n":n,"k":k,"fraction":k/n if n else None}
    if not n or not all(x[w]["status"]=="finite" for x in scores.values() for w in legal):
        return dict(out,label="HOLD_NONFINITE")
    near=[];regret=[]
    for d,s in sorted(scores.items()):
        mx=max(s[w]["cp"] for w in legal)
        near.append({w for w in legal if mx-s[w]["cp"]<=20})
        regret.append(mx-max(s[w]["cp"] for w in mask) if k else None)
    a,b=near;den=choose(n,k);miss=lambda s:choose(n-len(s),k)/den
    both=1-miss(a)-miss(b)+miss(a|b)
    common=1-miss(a&b)
    out.update(regret=regret,near_counts=[len(a),len(b),len(a&b)],null_both=round(max(0,min(1,both)),12),null_common=round(max(0,min(1,common)),12),
               actual_both=bool(mask&a) and bool(mask&b),actual_common=bool(mask&a&b))
    out["label"]="EMPTY" if not k else "UNIVERSAL" if k==n else "LOW" if all(x<=20 for x in regret) else "HIGH" if all(x>20 for x in regret) else "HOLD"
    return out
def audit_leaf(c,u,v,l,lookup,group):
    root=chess.Board(c["root_fen"]);color=root.turn;first=after(root,u);leaf=after(first,v)
    require(leaf.fen()==l["fen"],"leaf FEN")
    legal=set(l["legal"]);require(legal=={m.uci() for m in leaf.legal_moves},"legal drift")
    orig=metrics(root,color);post=metrics(leaf,color)
    old={g:set() for g in GOALS};new={g:set() for g in GOALS}
    for w in legal:
        m=metrics(after(leaf,w),color)
        for g,x,y in zip(GOALS,hits(m,orig),hits(m,post),strict=True):
            if x:old[g].add(w)
            if y:new[g].add(w)
    require(all(old[g]==set(l["goals"][g]) for g in GOALS),"archived mask parity")
    rr=lookup[c["id"]]["roots"][u];deltas=[]
    for d in ("10","12"):
        x=rr["depths"][d]["replies"][v];mn=rr["summary"][d]["full"]
        deltas.append(x["cp"]-mn if x["status"]=="finite" and mn is not None else None)
    return {"group":group,"case":c["id"],"root":u,"reply":v,"san":c["roots"][u]["san"],"reply_san":first.san(chess.Move.from_uci(v)),
            "plausibility_loss":deltas,"plausible_both":all(x is not None and 0<=x<=50 for x in deltas),
            "goals":{g:{"root_achieved":hits(metrics(first,color),orig)[i],"post_reply_achieved":hits(post,orig)[i],
                        "mask_equal":old[g]==new[g],"original":audit_mask(legal,old[g],l["scores"]),
                        "incremental":audit_mask(legal,new[g],l["scores"])} for i,g in enumerate(GOALS)}}
def main():
    p=argparse.ArgumentParser()
    for k in ("r64","r66","out"):p.add_argument(k,type=Path)
    a=p.parse_args();require(sha(a.r64.read_bytes())==R64 and sha(a.r66.read_bytes())==R66,"identity")
    r64=json.loads(a.r64.read_text());r66=json.loads(a.r66.read_text());by={c["id"]:c for c in r66["cases"]}
    rows=[]
    for c in r64["cases"]:
        for u,r in c["roots"].items():
            for v,l in r["leaves"].items():rows.append(audit_leaf(c,u,v,l,by,"R64"))
    for w in r66["witnesses"]:
        c=by[w["case"]]
        for l in w["leaves"]:rows.append(audit_leaf(c,w["root"],l["reply"],l,by,"R66"))
    require(len(rows)==32,"denominator")
    summary={}
    for group in ("R64","R66"):
        subset=[x for x in rows if x["group"]==group];g=[y for x in subset for y in x["goals"].values()]
        res={"leaves":len(subset),"plausible_both":sum(x["plausible_both"] for x in subset),
             "mask_equal":sum(x["mask_equal"] for x in g),"goal_rows":len(g),
             "original":dict(Counter(x["original"]["label"] for x in g)),
             "incremental":dict(Counter(x["incremental"]["label"] for x in g)),
             "root_achieved":sum(x["root_achieved"] for x in g),"post_reply_achieved":sum(x["post_reply_achieved"] for x in g),
             "changed_labels":sum(x["original"]["label"]!=x["incremental"]["label"] for x in g)}
        for k in ("original","incremental"):
            low=[x[k] for x in g if x[k]["label"]=="LOW"];res[k+"_low_null_both_ge_half"]=sum(x["null_both"]>=.5 for x in low)
        summary[group]=res
    a.out.mkdir(parents=True,exist_ok=True)
    result={"scope":"retrospective goal baseline and subset-size control, not statistical significance or preference proof","new_searches":0,"summary":summary,"rows":rows}
    print("R67_FINAL",json.dumps(summary),write(a.out/"R67_RESULTS.json",result),flush=True)
if __name__=="__main__":main()
