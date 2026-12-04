"""R78: exposed same-capture response graph vs distinct finite-depth value estimates."""
import argparse,hashlib,json,collections
from pathlib import Path
import chess,chess.engine
from c3x_034_r72_candidate_admission import BINARY,board_from
from c3x_034_r75_frontier_experiment import LOCK
from c3x_candidate_hypotheses import after
from c3x_counterfactual_graph import CounterfactualGraph
from c3x_r75_frontier import direction,compare_directions
R76="f8dce7025db2042ca205db081237c8b580a376c38e7a2a35d1a5e85bc8cf6086"

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(x,m):
    if not x:raise ValueError(m)
def judge(e,b,color):
    require(not b.is_game_over(claim_draw=False),"R78_TERMINAL")
    info=e.analyse(b,chess.engine.Limit(depth=8),game=object(),info=chess.engine.INFO_ALL)
    require(info["depth"]>=8 and info["nodes"]>0 and info["pv"] and info["pv"][0] in b.legal_moves,"R78_SEARCH")
    s=info["score"].pov(color)
    k="BOUND" if info.get("lowerbound") or info.get("upperbound") else "MATE" if s.is_mate() else "CP"
    return {"kind":k,"cp":s.score() if k=="CP" else None,"mate":s.mate(),"nodes":info["nodes"],"depth":info["depth"],"pv_uci":[m.uci() for m in info["pv"]]}

def summarize(rows):
    edges=[e for r in rows for e in r["edges"]]
    comparable=[e for e in edges if e["direction"] is not None]
    return {"games":len(rows),"games_with_edges":sum(bool(r["edges"]) for r in rows),
            "edges":len(edges),"comparable":len(comparable),
            "branch_status":dict(collections.Counter(b["status"] for e in edges for b in e["branches"])),
            "edge_value_agreement":dict(collections.Counter(e["judges_agreement"] for e in comparable)),
            "material_vs_judge":{n:dict(collections.Counter(compare_directions(e["direction"],e["directions"][n]) for e in comparable)) for n in ("sf","eth")},
            "material_vs_archived_root":dict(collections.Counter(compare_directions(e["direction"],r["root_direction"]) for r in rows for e in r["edges"] if e["direction"] is not None))}
def run(candidate,r76,sf,eth,out):
    require(sha(candidate)==LOCK and sha(r76)==R76 and sha(sf)==BINARY,"R78_INPUT_SHA")
    src=json.loads(Path(candidate).read_text())["screenings"]
    old={r["case"]:r for r in json.loads(Path(r76).read_text())["rows"]}
    require(len(src)==len(old)==48 and sum(r["stable"] for r in src)==11,"R78_SUPPORT")
    records=[];calls=collections.Counter();nodes=collections.Counter()
    with chess.engine.SimpleEngine.popen_uci(str(Path(sf).resolve()),timeout=120) as a,chess.engine.SimpleEngine.popen_uci(str(Path(eth).resolve()),timeout=120) as e:
        require("stockfish" in a.id["name"].lower() and "ethereal" in e.id["name"].lower(),"R78_ENGINE")
        a.configure({"Threads":1,"Hash":16,"Use NNUE":False})
        e.configure({k:v for k,v in {"Threads":1,"Hash":16}.items() if k in e.options})
        for r in src:
            key=r["game_sha256"];b=board_from(r);prev=old[key]
            require(r["pair"]==prev["pair"] and r["stable"]==prev["stable"],"R78_SCOPE")
            graph=CounterfactualGraph().build(b,*r["pair"],hypotheses=prev["packet"])
            CounterfactualGraph().verify(b,graph)
            for edge in graph["edges"]:
                vals={n:[None,None] for n in ("sf","eth")}
                for i,t in enumerate(edge["branches"]):
                    if t["status"]!="MATCHED_CAPTURE":continue
                    q=b.copy(stack=True)
                    for u in t["trace_uci"][:2]:q=after(q,chess.Move.from_uci(u))
                    for n,j in (("sf",a),("eth",e)):
                        v=judge(j,q,b.turn);vals[n][i]=v;calls[n]+=1;nodes[n]+=v["nodes"]
                ds={n:direction(*[x["cp"] if x and x["kind"]=="CP" else None for x in vs]) for n,vs in vals.items()}
                edge["values"]=vals;edge["directions"]=ds
                edge["judges_agreement"]=compare_directions(ds["sf"],ds["eth"])
            records.append({"case":key,"stable":r["stable"],"pair":r["pair"],"san":prev["san"],"root_direction":prev["root_direction"],"edges":graph["edges"]})
    data={"scope":"exposed R76 48 pairs, all maximal positive residual capture signatures, depth8 child estimates; not root causal explanation",
          "candidate_sha":LOCK,"r76_sha":R76,"engine_sha":{"sf":sha(sf),"eth":sha(eth)},
          "queries":dict(calls),"nodes":dict(nodes),"all":summarize(records),
          "stable":summarize([r for r in records if r["stable"]]),"records":records}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    print("R78_FINAL",json.dumps({k:v for k,v in data.items() if k!="records"},sort_keys=True),sha(p),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("candidate","r76","sf","eth","out"):p.add_argument(k)
    x=p.parse_args();run(x.candidate,x.r76,x.sf,x.eth,x.out)
