"""R76 exposed development diagnostic; no new source or causal claim."""
import argparse,hashlib,json,collections
from pathlib import Path
import chess,chess.engine
from c3x_034_r72_candidate_admission import BINARY,board_from
from c3x_034_r75_frontier_experiment import LOCK,root_eval
from c3x_r75_frontier import direction,compare_directions
from c3x_candidate_hypotheses import HypothesisComposer,after

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def summarize(rows):
    return {"n":len(rows),"liability_vs_root":dict(collections.Counter(r["agreement"] for r in rows)),
            "different":dict(collections.Counter(k for r in rows for k in r["selected"])),
            "no_difference":sum(not r["selected"] for r in rows),
            "root_direction":dict(collections.Counter(str(r["root_direction"]) for r in rows)),
            "max_abs_liability_gap":max((abs(r["values"][0]-r["values"][1]) for r in rows if None not in r["values"]),default=None)}

def run(candidate,eth,out):
    if sha(candidate)!=LOCK:raise ValueError("candidate SHA")
    src=json.loads(Path(candidate).read_text());rows=src["screenings"]
    if len(rows)!=48 or sum(r["stable"] for r in rows)!=11:raise ValueError("source scope")
    results=[];composer=HypothesisComposer()
    with chess.engine.SimpleEngine.popen_uci(str(Path(eth).resolve()),timeout=120) as e:
        if "ethereal" not in e.id["name"].lower():raise ValueError("judge identity")
        e.configure({k:v for k,v in {"Threads":1,"Hash":16}.items() if k in e.options})
        for r in rows:
            b=board_from(r);p=composer.compose(b,*r["pair"])
            # Swap symmetry is exact for all factual observations.
            q=composer.compose(b,*r["pair"][::-1])
            for x,y in zip(p["observations"],q["observations"],strict=True):
                if x["id"]!=y["id"] or x["values"]!=y["values"][::-1] or (x["direction"] is not None and x["direction"]!=-y["direction"]):raise ValueError("swap drift")
            scores=[root_eval(e,after(b,chess.Move.from_uci(u)),b.turn) for u in r["pair"]]
            d=direction(*[s["cp"] if s["kind"]=="CP" else None for s in scores])
            f=p["observations"][0]
            results.append({"case":r["game_sha256"],"stable":r["stable"],"pair":r["pair"],"san":[x["san"] for x in r["d8"]],
                            "root_scores":scores,"root_direction":d,"values":f["values"],"direction":f["direction"],
                            "agreement":compare_directions(f["direction"],d),"selected":p["selected"],"packet":p})
    report={"scope":"exposed R75 48 source positions, stable11 subgroup, development only","candidate_sha":LOCK,
            "eth_sha":sha(eth),"all":summarize(results),"stable":summarize([r for r in results if r["stable"]]),
            "native_queries":sum(s["kind"]!="TERMINAL" for r in results for s in r["root_scores"]),
            "nodes":sum(s["nodes"] for r in results for s in r["root_scores"]),"rows":results}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print("R76_FINAL",json.dumps({k:v for k,v in report.items() if k!="rows"},sort_keys=True),sha(p),flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser()
    for k in ("candidate","eth","out"):a.add_argument(k)
    x=a.parse_args();run(x.candidate,x.eth,x.out)
