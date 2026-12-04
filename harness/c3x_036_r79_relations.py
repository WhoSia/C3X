"""R79: prospective new-source comparison of factual coverage and geometry direction."""
import argparse,hashlib,json,collections
from pathlib import Path
import chess,chess.engine
from c3x_034_r72_candidate_admission import BINARY,board_from,record,require
from c3x_034_r75_candidates import decide
from c3x_034_r75_frontier_experiment import root_eval
from c3x_r75_frontier import direction,compare_directions
from c3x_candidate_hypotheses import HypothesisComposer,after
from c3x_relational_contrast import RelationalContrast
SOURCE="f6e90e28d9264530af2b85b7c45fd46581dfdd79c355f2a36544f0393da6e850"
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,x):
    p.write_text(json.dumps(x,sort_keys=True,indent=2)+"\n")
    return sha(p)
def coverage(old,new):
    return "both" if old and new else "added" if new else "old_only" if old else "neither"
def proxy(edges,color):
    victim=set("PNBRQ" if color else "pnbrq")
    return [sum(e["stationary"] and e["kind"]=="attack" and e["pieces"][1] in victim and e["present"][i] for e in edges) for i in range(2)]
def summarize(rows):
    return {"n":len(rows),"old_coverage":sum(bool(r["old_selected"]) for r in rows),
      "relation_coverage":sum(r["stationary_count"]>0 for r in rows),
      "paired_coverage":dict(collections.Counter(r["coverage"] for r in rows)),
      "all_edges":sum(r["edge_count"] for r in rows),"stationary_edges":sum(r["stationary_count"] for r in rows),
      "stationary_kinds":dict(collections.Counter(e["kind"] for r in rows for e in r["graph"]["edges"] if e["stationary"])),
      "proxy_vs_root":dict(collections.Counter(r["agreement"] for r in rows)),
      "root_direction":dict(collections.Counter(str(r["root_direction"]) for r in rows))}
def run(source,sf,eth,out):
    require(sha(source)==SOURCE and sha(sf)==BINARY,"R79 input identity")
    d=json.loads(Path(source).read_text());rows=d["positions"]
    require(d["status"]=="FROZEN" and d["engine_queries"]==0 and len(rows)==64 and len({r["game_sha256"] for r in rows})==64 and len({r["family"] for r in rows})>=16,"source scope")
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    screened=[];screen_nodes=0;results=[];judge_nodes=0
    with chess.engine.SimpleEngine.popen_uci(str(Path(sf).resolve()),timeout=120) as a,chess.engine.SimpleEngine.popen_uci(str(Path(eth).resolve()),timeout=120) as e:
        require("stockfish" in a.id["name"].lower() and "ethereal" in e.id["name"].lower(),"judge identity")
        a.configure({"Threads":1,"Hash":16,"Use NNUE":False})
        e.configure({k:v for k,v in {"Threads":1,"Hash":16}.items() if k in e.options})
        for r in rows:
            b=board_from(r);levels=[]
            for dep in (8,14):
                info=a.analyse(b,chess.engine.Limit(depth=dep),multipv=2,game=object(),info=chess.engine.INFO_ALL)
                require(len(info)==2 and all(x["depth"]>=dep for x in info),"native depth")
                rs=[record(b,x) for x in info];levels.append(rs);screen_nodes+=max(x["nodes"] for x in rs)
            x,y=levels
            screened.append({**r,"pair":[z["uci"] for z in x],"d8":x,"d14":y,**decide(x,y)})
        locked={"source_sha":SOURCE,"screened":64,"native_queries":128,"screen_nodes":screen_nodes,
                "stable":sum(r["stable"] for r in screened),"relation_outcomes_seen":False,"rows":screened}
        lock=write(out/"R79_CANDIDATE_LOCK.json",locked)
        print("R79_LOCK",json.dumps({k:v for k,v in locked.items() if k!="rows"}),lock,flush=True)
        for r in screened:
            b=board_from(r);pair=r["pair"]
            old=HypothesisComposer().compose(b,*pair)
            g=RelationalContrast().build(b,*pair);RelationalContrast().verify(b,g)
            rev=RelationalContrast().build(b,*pair[::-1])
            require(len(g["edges"])==len(rev["edges"]) and all(x["id"]==y["id"] and x["present"]==y["present"][::-1] and x["stationary"]==y["stationary"] for x,y in zip(g["edges"],rev["edges"],strict=True)),"swap mismatch")
            count=sum(x["stationary"] for x in g["edges"])
            scores=[root_eval(e,after(b,chess.Move.from_uci(u)),b.turn) for u in pair]
            judge_nodes+=sum(x["nodes"] for x in scores)
            rd=direction(*[x["cp"] if x["kind"]=="CP" else None for x in scores])
            values=proxy(g["edges"],b.turn);pd=direction(values[1],values[0])
            results.append({"case":r["game_sha256"],"family":r["family"],"stable":r["stable"],"pair":pair,"san":[x["san"] for x in r["d8"]],
               "old_selected":old["selected"],"graph":g,"edge_count":len(g["edges"]),"stationary_count":count,
               "coverage":coverage(bool(old["selected"]),count>0),"proxy_counts":values,"proxy_direction":pd,
               "root_scores":scores,"root_direction":rd,"agreement":compare_directions(pd,rd)})
    require(sha(out/"R79_CANDIDATE_LOCK.json")==lock,"candidate lock changed")
    stable=[r for r in results if r["stable"]]
    report={"scope":"new source relative to R64/G10/R72/R75 known exclusions; mixed levels/time controls, exact slugs only; coverage not usefulness",
       "source_sha":SOURCE,"candidate_sha":lock,"engine_sha":{"sf":sha(sf),"eth":sha(eth)},
       "screen_queries":128,"screen_nodes":screen_nodes,"judge_queries":sum(x["kind"]!="TERMINAL" for r in results for x in r["root_scores"]),"judge_nodes":judge_nodes,
       "all":summarize(results),"stable":summarize(stable),"stable_gate":"MET" if len(stable)>=8 else "HOLD","records":results}
    digest=write(out/"R79_RESULTS.json",report)
    print("R79_FINAL",json.dumps({k:v for k,v in report.items() if k!="records"},sort_keys=True),digest,flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("source","sf","eth","out"):p.add_argument(k)
    a=p.parse_args();run(a.source,a.sf,a.eth,a.out)
