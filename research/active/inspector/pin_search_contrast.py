"""Exploratory static-to-search pin bridge; rules frozen before engine runs.

Target: Search and planning. Learner sentence at stake: an immobile pinned
piece may be less valuable to a finite search than a mobile pinned piece.
Use all existing matched absolute-pin triples (exposed archive/synthetic).
SF16 official source 68e1e9b3, pinned network, bench 2593605, Threads=1,
Hash=16; each position cold (new game token), depth 8, exact cp only; mate,
bounds or wrong depth -> exclude whole triple with explicit count. Compare
pin minus mean free for both static and search and report sign agreement,
immobile/mobile stratification and free/free placebo abs. This is not causal
isolation or a best-move claim, controls may differ in other tactics.
"""
import argparse
import hashlib
import json
from pathlib import Path

import chess
import chess.engine
import numpy as np
from inspector import NETWORK

DEPTH=8


def score(engine,fen):
    b=chess.Board(fen)
    info=engine.analyse(b,chess.engine.Limit(depth=DEPTH),game=object())
    if info.get("depth")!=DEPTH or info.get("upperbound") or info.get("lowerbound"):
        return None
    return info["score"].pov(b.turn).score()


def summarize(rows):
    result={}
    for name,rs in (("all",rows),("immobile",[r for r in rows if r["immobile"]]),
                    ("mobile",[r for r in rows if not r["immobile"]])):
        if not rs:
            result[name]={"n":0};continue
        static=np.array([r["static"] for r in rs]);search=np.array([r["search"] for r in rs])
        result[name]={"n":len(rs),"static_mean_cp":float(static.mean()),"search_mean_cp":float(search.mean()),
                      "sign_agreement":float(np.mean(np.sign(static)==np.sign(search))),
                      "search_placebo_abs_cp":float(np.mean([abs(r["placebo"]) for r in rs]))}
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("engine",type=Path);p.add_argument("net",type=Path);p.add_argument("rows",type=Path)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    if hashlib.sha256(a.net.read_bytes()).hexdigest()!=NETWORK:raise ValueError("NETWORK_SHA")
    raw=a.rows.read_bytes();data=json.loads(raw)
    out={"rows_sha":hashlib.sha256(raw).hexdigest(),"engine_sha":hashlib.sha256(a.engine.read_bytes()).hexdigest()}
    with chess.engine.SimpleEngine.popen_uci(str(a.engine.resolve())) as e:
        if "Stockfish 16" not in e.id.get("name",""):raise ValueError("ENGINE")
        e.configure({"Threads":1,"Hash":16,"EvalFile":str(a.net.resolve())})
        for k in ("b","c"):
            results=[];excluded=[]
            for r in data[k]["rows"]:
                vals=[score(e,f) for f in r["fens"]]
                if None in vals:
                    excluded.append(r["game"]);continue
                positional,psqt=r["delta"]
                static=(1048*positional+1000*psqt)*100/328/16384
                results.append({"game":r["game"],"immobile":r["mobility"][0]==0,"static":static,
                                "search":vals[0]-(vals[1]+vals[2])/2,"placebo":vals[1]-vals[2],"scores":vals})
            out[k]={"total":len(data[k]["rows"]),"excluded":excluded,"groups":summarize(results),"rows":results}
    with a.output.open("x") as f:json.dump(out,f)
    print(json.dumps({k:v if not isinstance(v,dict) else {i:j for i,j in v.items() if i not in ("rows","excluded")} for k,v in out.items()},indent=2))


if __name__=="__main__":main()
