#!/usr/bin/env python3
"""Macro plan contrast on archived completed-game histories; independent bounded judge."""
import argparse,hashlib,json
from pathlib import Path
from collections import Counter
import chess,chess.engine
SOURCE="3bcff94621968cfd8a62dad4fc12331fc00c7041d633fbaec041b5a14434fa88"
NET="9b84c340af7e45f6e07f0046235ccb327f4ae0840c8ee2c4b97b99121e5c5084"
GOALS=("central_influence","minor_mobility","king_zone_pressure")
def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def write(p,x):
    p.write_text(json.dumps(x,sort_keys=True,indent=2)+"\n");return sha(p.read_bytes())
def board(r):
    b=chess.Board(r["initial_fen"])
    for u in r["moves_before_uci"]:b.push_uci(u)
    require(b.fen()==chess.Board(r["position_fen"]).fen(),"history drift")
    return b
def metrics(b,color):
    central=chess.SquareSet([chess.D4,chess.E4,chess.D5,chess.E5])
    king=b.king(not color);require(king is not None,"no king")
    zone=chess.SquareSet(chess.BB_KING_ATTACKS[king])|chess.SquareSet([king])
    own=chess.SquareSet(b.occupied_co[color])
    pieces=lambda kinds:[s for k in kinds for s in b.pieces(k,color)]
    return [sum(len(b.attacks(s)&central) for s in pieces((chess.PAWN,chess.KNIGHT,chess.BISHOP))),
            sum(len(b.attacks(s)-own) for s in pieces((chess.KNIGHT,chess.BISHOP))),
            sum(len(b.attacks(s)&zone) for s in pieces((chess.PAWN,chess.KNIGHT,chess.BISHOP,chess.ROOK,chess.QUEEN)))]
def hits(m,b):return [x-y>=d for x,y,d in zip(m,b,(1,2,1),strict=True)]
def select(rows):
    used=set();out=[]
    for phase in ("opening","middlegame","endgame"):
        eligible=sorted((r for r in rows if r["case_kind"]=="base" and r["phase"]==phase),
                         key=lambda r:sha(("C3X-R64-case-v1|"+r["case_id"]).encode()))
        n=0
        for r in eligible:
            if r["game_id"] in used:continue
            used.add(r["game_id"]);out.append(r);n+=1
            if n==2:break
        require(n==2,"phase support")
    return out
def freeze(rows):
    out=[]
    for r in select(rows):
        b=board(r);color=b.turn;base=metrics(b,color)
        pair=r["p0"]["candidate_pair"].split("::");require(len(set(pair))==2,"pair")
        c={"id":r["case_id"],"phase":r["phase"],"game_id":r["game_id"],"initial_fen":r["initial_fen"],"moves_before_uci":r["moves_before_uci"],
           "root_fen":b.fen(),"color":"white" if color else "black","pair":pair,"base_metrics":base,"roots":{}}
        kids={}
        for u in pair:
            child=b.copy(stack=True);child.push_uci(u);kids[u]=child
            replies=sorted(m.uci() for m in child.legal_moves)
            c["roots"][u]={"san":b.san(b.parse_uci(u)),"legal_replies":replies,"immediate_metrics":metrics(child,color),"leaves":{}}
        common=set.intersection(*(set(c["roots"][u]["legal_replies"]) for u in pair))
        eligible=[]
        for v in common:
            if all(not after(kids[u],v).is_game_over(claim_draw=False) for u in pair):eligible.append(v)
        chosen=sorted(eligible,key=lambda v:sha(("C3X-R64-reply-v1|"+r["case_id"]+"|"+v).encode()))[:2]
        c.update(common_replies=len(common),eligible_common=len(eligible),sampled_replies=chosen)
        for u in pair:
            for v in chosen:
                leaf=after(kids[u],v);legal=sorted(m.uci() for m in leaf.legal_moves);masks={g:[] for g in GOALS}
                for w in legal:
                    entry=after(leaf,w)
                    for g,yes in zip(GOALS,hits(metrics(entry,color),base),strict=True):
                        if yes:masks[g].append(w)
                c["roots"][u]["leaves"][v]={"reply_san":kids[u].san(kids[u].parse_uci(v)),"fen":leaf.fen(),"legal":legal,"goals":masks,
                                           "entry_san":{w:leaf.san(leaf.parse_uci(w)) for w in legal}}
        out.append(c)
    return out
def after(b,u):
    b=b.copy(stack=True);b.push_uci(u);return b
def measure(e,b,d,color):
    if b.is_game_over(claim_draw=False):return {"status":"terminal","outcome":str(b.outcome(claim_draw=False)),"nodes":0}
    info=e.analyse(b,chess.engine.Limit(depth=d),game=object(),info=chess.engine.INFO_ALL)
    pv=info.get("pv",[]);t=b.copy(stack=True)
    for m in pv:
        require(m in t.legal_moves,"illegal judge PV");t.push(m)
    score=info.get("score");cp=score.pov(color).score(mate_score=None) if score else None
    nodes=info.get("nodes");require(type(nodes) is int and nodes>0,"missing nodes")
    valid=type(cp) is int and info.get("depth",-1)>=d and not(info.get("lowerbound") or info.get("upperbound")) and bool(pv)
    return {"status":"finite" if valid else "mate_bound_incomplete","cp":cp,"nodes":nodes,"depth":info.get("depth"),"pv":[m.uci() for m in pv]}
def summarize(leaf):
    legal=leaf["legal"];result={}
    for g,admit in leaf["goals"].items():
        row={"admitted":len(admit),"legal":len(legal),"status":"empty" if not admit else "universal" if admit==legal else "selective","depths":{}}
        for d,scores in leaf["scores"].items():
            if not all(scores[u]["status"]=="finite" for u in legal):row["depths"][d]={"status":"unresolved"};continue
            best=max(legal,key=lambda u:(scores[u]["cp"],u))
            if not admit:row["depths"][d]={"status":"unavailable","open_best":best,"open_cp":scores[best]["cp"]};continue
            preferred=max(admit,key=lambda u:(scores[u]["cp"],u));gap=scores[best]["cp"]-scores[preferred]["cp"]
            require(gap>=0,"negative exact entry cost")
            row["depths"][d]={"status":"finite","gap":gap,"open_best":best,"open_cp":scores[best]["cp"],"goal_best":preferred,"goal_cp":scores[preferred]["cp"]}
        ds=list(row["depths"].values())
        row["label"]=("LOW" if all(x.get("gap",21)<=20 for x in ds) else "HIGH" if all(x.get("gap",-1)>20 for x in ds) else "HOLD") if row["status"]=="selective" else row["status"].upper()
        result[g]=row
    return result
def run(e,c):
    b=board({"initial_fen":c["initial_fen"],"moves_before_uci":c["moves_before_uci"],"position_fen":c["root_fen"]})
    color=b.turn;calls=0
    for u,root in c["roots"].items():
        child=after(b,u);root["root_judge"]={}
        for d in (12,14):
            m=measure(e,child,d,color);root["root_judge"][str(d)]=m;calls+=m["nodes"]>0
        for v,leaf in root["leaves"].items():
            lb=after(child,v);require(lb.fen()==leaf["fen"],"leaf drift");leaf["scores"]={}
            for d in (8,10):
                scores={}
                for w in leaf["legal"]:
                    m=measure(e,after(lb,w),d,color);scores[w]=m;calls+=m["nodes"]>0
                leaf["scores"][str(d)]=scores
            leaf["summary"]=summarize(leaf)
    a,bb=c["pair"];roots=c["roots"];gaps={}
    for d in ("12","14"):
        x,y=(roots[u]["root_judge"][d] for u in (a,bb));gaps[d]=x["cp"]-y["cp"] if x["status"]==y["status"]=="finite" else None
    vals=list(gaps.values());pref="A" if all(v is not None and v>20 for v in vals) else "B" if all(v is not None and v< -20 for v in vals) else "HOLD"
    c.update(root_gaps=gaps,root_preference=pref,near_equal=all(v is not None and abs(v)<=50 for v in vals),contrasts={})
    for i,g in enumerate(GOALS):
        labels={}
        for side,u in (("A",a),("B",bb)):
            ss=[leaf["summary"][g] for leaf in roots[u]["leaves"].values()]
            labels[side]=("LOW" if all(s["label"]=="LOW" for s in ss) else "HIGH" if any(s["label"]=="HIGH" for s in ss) else "HOLD") if len(ss)==2 and all(s["status"]=="selective" and all(x["status"]=="finite" for x in s["depths"].values()) for s in ss) else "HOLD"
        direction="A" if labels=={"A":"LOW","B":"HIGH"} else "B" if labels=={"A":"HIGH","B":"LOW"} else "NONE"
        x,y=roots[a]["immediate_metrics"][i],roots[bb]["immediate_metrics"][i]
        c["contrasts"][g]={"labels":labels,"direction":direction,"geometry_direction":"A" if x>y else "B" if y>x else "TIE"}
    return calls
def main():
    p=argparse.ArgumentParser()
    for k in ("source","engine","net","out"):p.add_argument(k,type=Path)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    require(sha(a.source.read_bytes())==SOURCE,"source mismatch");require(sha(a.net.read_bytes())==NET,"network mismatch")
    rows=freeze(json.loads(a.source.read_text())["cases"]);lock=write(a.out/"R64_SUPPORT.json",rows);print("R64_LOCK",lock,flush=True)
    count=0
    with chess.engine.SimpleEngine.popen_uci(str(a.engine.resolve()),cwd=a.net.parent,timeout=120) as e:
        require("berserk" in e.id.get("name","").lower(),"judge identity");e.configure({"Threads":1,"Hash":16})
        for c in rows:
            count+=run(e,c);print("R64_CASE",json.dumps({k:c[k] for k in ("id","phase","pair","root_gaps","root_preference","near_equal","contrasts")}),flush=True)
    require(sha((a.out/"R64_SUPPORT.json").read_bytes())==lock,"support changed")
    counts=Counter();nodes=0
    for c in rows:
        for r in c["roots"].values():
            nodes+=sum(x["nodes"] for x in r["root_judge"].values())
            for l in r["leaves"].values():
                nodes+=sum(x["nodes"] for s in l["scores"].values() for x in s.values())
                counts.update(s["label"] for s in l["summary"].values())
    result={"scope":"exposed historical development; sampled responses, geometric proxies, finite independent judge; no causal or human efficacy claim","support_sha256":lock,"new_native_searches":count,"nodes":nodes,"leaf_goal_labels":dict(counts),"judge_binary_sha256":sha(a.engine.read_bytes()),"source_sha256":SOURCE,"net_sha256":NET,"cases":rows}
    print("R64_FINAL",count,nodes,dict(counts),write(a.out/"R64_RESULTS.json",result),flush=True)
if __name__=="__main__":main()
