"""R75 frozen d8/d14 candidate identity admission. No strategic outcomes."""
import argparse,hashlib,json
from pathlib import Path
import chess,chess.engine
from c3x_034_r72_candidate_admission import BINARY,board_from,record,classify,require
SOURCE="9039d8dbc7e52965fe51c7889378e1df0bad6d3767b5cd1af5ecb46175f4e3a8"

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def decide(a,b):
    da,db=classify(a),classify(b)
    reasons=[]
    if not da["admitted"]:reasons.append("D8_REJECT")
    if not db["admitted"]:reasons.append("D14_REJECT")
    if {x["uci"] for x in a}!={x["uci"] for x in b}:reasons.append("PAIR_DRIFT")
    return {"stable":not reasons,"reasons":reasons,"d8_decision":da,"d14_decision":db,
            "ordered_same":[x["uci"] for x in a]==[x["uci"] for x in b]}

def run(source,binary,out):
    require(sha(source)==SOURCE and sha(binary)==BINARY,"source or binary SHA")
    data=json.loads(Path(source).read_text());rows=data["positions"]
    require(data["status"]=="FROZEN" and data["engine_queries"]==0 and len(rows)==48,"source state")
    require(len({r["game_sha256"] for r in rows})==48 and len({r["family"] for r in rows})>=12,"source support")
    screened=[];nodes=0
    with chess.engine.SimpleEngine.popen_uci(str(Path(binary).resolve()),timeout=120) as e:
        require("stockfish" in e.id["name"].lower() and "Use NNUE" in e.options,"engine")
        e.configure({"Threads":1,"Hash":16,"Use NNUE":False})
        for r in rows:
            board=board_from(r);reports=[]
            for depth in (8,14):
                infos=e.analyse(board,chess.engine.Limit(depth=depth),multipv=2,game=object(),info=chess.engine.INFO_ALL)
                require(isinstance(infos,list) and len(infos)==2 and all(x["depth"]>=depth for x in infos),"native depth")
                rs=[record(board,x) for x in infos];reports.append(rs);nodes+=max(x["nodes"] for x in rs)
            a,b=reports;d=decide(a,b)
            screened.append({**r,"pair":[x["uci"] for x in a],"d8":a,"d14":b,**d})
    selected=[r for r in screened if r["stable"]][:16]
    families=len({r["family"] for r in selected})
    result={"schema":"c3x-r75-candidate-lock-v1","source_sha":SOURCE,"engine_sha":BINARY,
            "screened":48,"d8_admitted":sum(r["d8_decision"]["admitted"] for r in screened),
            "d14_admitted":sum(r["d14_decision"]["admitted"] for r in screened),
            "pair_identity":sum({x["uci"] for x in r["d8"]}=={x["uci"] for x in r["d14"]} for r in screened),
            "stable":sum(r["stable"] for r in screened),"selected_games":[r["game_sha256"] for r in selected],
            "selected_families":families,"native_queries":96,"nodes_estimate":nodes,
            "goal_outcomes_seen":False,"status":"ADMITTED" if len(selected)>=8 and families>=4 else "PILOT_HOLD",
            "screenings":screened}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print("R75_CANDIDATE",json.dumps({k:v for k,v in result.items() if k!="screenings"},sort_keys=True),sha(p),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("source","binary","out"):p.add_argument(k)
    a=p.parse_args();run(a.source,a.binary,a.out)
