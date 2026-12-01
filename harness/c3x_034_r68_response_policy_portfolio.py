"""R68: fixed historical candidate pairs; complete first-reply policy audit."""
import argparse, hashlib, json
from fractions import Fraction
from pathlib import Path
import chess, chess.engine
from c3x_plan_coach import measures, observed_goals, GOALS
from c3x_explain_two_moves import engine_score
from c3x_recursive_strategy import opponent_ranked

SOURCE="03116f7b0bb3bd18148852cd16149e3ee3568be0b47f87a83b3eada333be7208"
BINARY="78cae269c73eb080c8a508e839dcde15ce48888b3fc4317fa3311de49e5ee7bb"
def require(x,msg):
    if not x: raise ValueError(msg)
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def after(b,u):
    c=b.copy(stack=True);m=chess.Move.from_uci(u)
    require(m in c.legal_moves and not c.is_game_over(claim_draw=False),"illegal trace")
    c.push(m);return c
def summary(rows,keys):
    rs=[rows[k] for k in keys]
    valid=[r for r in rs if r["goals"] is not None]
    return {"n":len(rs),"eligible":len(valid),"terminal":len(rs)-len(valid),
            "hits":{g:sum(g in r["goals"] for r in valid) for g in GOALS}}
def contrast(a,b,g):
    if not a["eligible"] or not b["eligible"]:return None
    f=Fraction(a["hits"][g],a["eligible"])-Fraction(b["hits"][g],b["eligible"])
    return {"fraction":str(f),"direction":"A" if f>0 else "B" if f<0 else "TIE"}
def run(source,binary,out):
    require(sha(source)==SOURCE,"source SHA");require(sha(binary)==BINARY,"binary SHA")
    data=json.loads(Path(source).read_text());cases=data["cases"]
    require(len(cases)==6,"six fixed cases")
    result=[];queries=0;nodes=0
    with chess.engine.SimpleEngine.popen_uci(str(Path(binary).resolve()),timeout=120) as engine:
        engine.configure({"Threads":1,"Hash":16,"Use NNUE":False})
        for c in cases:
            b=chess.Board(c["initial_fen"])
            for u in c["moves_before_uci"]:b=after(b,u)
            require(b.fen()==c["root_fen"],"history mismatch")
            rec={"id":c["id"],"pair":c["pair"],"roots":{}}
            for u in c["pair"]:
                p=after(b,u);keys=sorted(m.uci() for m in p.legal_moves)
                require(set(keys)==set(c["roots"][u]["legal_replies"]),"reply support mismatch")
                r={"san":b.san(chess.Move.from_uci(u)),"legal":keys,"depths":{}}
                for d in (8,12):
                    sample=opponent_ranked(p,engine,2,d);queries+=bool(sample)
                    nodes+=max((x["nodes"] for x in sample),default=0)
                    selected=[x["action_uci"] for x in sample]
                    rows={}
                    for v in keys:
                        q=after(p,v)
                        item={"reply":v,"own":None,"goals":None,"terminal":None,"score":None}
                        if not q.is_game_over(claim_draw=False):
                            info=engine.analyse(q,chess.engine.Limit(depth=d),game=object(),info=chess.engine.INFO_ALL)
                            score=engine_score(info,q,b.turn,d)
                            require(score["pv_uci"],"missing PV")
                            w=score["pv_uci"][0];end=after(q,w)
                            item.update(own=w,score=score);queries+=1;nodes+=score["nodes"]
                            if not end.is_game_over(claim_draw=False):
                                item["goals"]=observed_goals(measures(q,b.turn),measures(end,b.turn))
                            else:item["terminal"]=end.result(claim_draw=False)
                        else:item["terminal"]=q.result(claim_draw=False)
                        rows[v]=item
                    full=summary(rows,keys);sub=summary(rows,selected)
                    unanimous=[g for g in GOALS if sub["eligible"]>0 and sub["eligible"]==sub["n"] and sub["hits"][g]==sub["eligible"] and full["hits"][g]<full["eligible"]]
                    r["depths"][str(d)]={"selected":selected,"sample_records":sample,"full":full,"sample":sub,"false_extrapolation":unanimous,"rows":rows}
                r["selected_set_stable"]=set(r["depths"]["8"]["selected"])==set(r["depths"]["12"]["selected"])
                rec["roots"][u]=r
            a,z=[rec["roots"][u] for u in c["pair"]]
            rec["contrasts"]={}
            for d in ("8","12"):
                rec["contrasts"][d]={g:{k:contrast(a["depths"][d][k],z["depths"][d][k],g) for k in ("sample","full")} for g in GOALS}
            result.append(rec)
            print("R68_CASE",rec["id"],json.dumps(rec["contrasts"]),flush=True)
    directions=[x for c in result for d in c["contrasts"].values() for x in d.values()]
    valid=[x for x in directions if x["sample"] is not None and x["full"] is not None]
    roots=[r for c in result for r in c["roots"].values()]
    ds=[d for r in roots for d in r["depths"].values()]
    totals={"queries":queries,"nodes_estimate":nodes,"reply_depth_rows":sum(d["full"]["n"] for d in ds),
            "eligible_rows":sum(d["full"]["eligible"] for d in ds),
            "stable_top2":sum(r["selected_set_stable"] for r in roots),"roots":len(roots),
            "comparable_contrasts":len(valid),"direction_disagreements":sum(x["sample"]["direction"]!=x["full"]["direction"] for x in valid),
            "opposite_directions":sum({x["sample"]["direction"],x["full"]["direction"]}=={"A","B"} for x in valid),
            "sample_unanimous_full_not":sum(len(d["false_extrapolation"]) for d in ds)}
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    p=out/"R68_RESULTS.json";p.write_text(json.dumps({"source":SOURCE,"scope":"exposed first-layer one-response descriptive audit; not P10 five-ply replication or probability","summary":totals,"cases":result},sort_keys=True,indent=2)+"\n")
    print("R68_FINAL",json.dumps(totals),sha(p),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("source","binary","out"):p.add_argument(key)
    a=p.parse_args();run(a.source,a.binary,a.out)
