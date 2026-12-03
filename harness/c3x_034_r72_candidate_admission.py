"""R72 candidate admission, strictly before strategic reply outcomes."""
import argparse, hashlib, json
from pathlib import Path
import chess
import chess.engine

SOURCE="723450f51a8ac6977cbb444bd63ec1c201409e3498d1c680ecdaee4259b5583e"
BINARY="78cae269c73eb080c8a508e839dcde15ce48888b3fc4317fa3311de49e5ee7bb"

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(x,msg):
    if not x:raise ValueError(msg)

def quiet(b,m):
    return not (b.is_capture(m) or b.gives_check(m) or b.is_castling(m) or m.promotion)

def classify(records):
    require(len(records)==2 and len({r["uci"] for r in records})==2,"distinct pair required")
    reasons=[]
    if not all(r["quiet"] for r in records):reasons.append("NONQUIET")
    if not all(r["cp"] is not None and r["bound"]=="none" for r in records):
        reasons.append("NONFINITE_OR_BOUND")
        gap=None
    else:
        gap=abs(records[0]["cp"]-records[1]["cp"])
        if gap>50:reasons.append("GAP_GT_50")
    return {"admitted":not reasons,"reasons":reasons,"absolute_gap_cp":gap}

def board_from(r):
    require(r["initial_fen"]==chess.STARTING_FEN,"not standard start")
    b=chess.Board(r["initial_fen"])
    require(len(r["moves_before_uci"])==r["ply"],"ply mismatch")
    for u in r["moves_before_uci"]:
        require(not b.is_game_over(claim_draw=False),"early terminal prefix")
        m=chess.Move.from_uci(u)
        require(m in b.legal_moves,"illegal prefix")
        b.push(m)
    require(b.fen()==r["root_fen"] and b.legal_moves.count()==r["legal_count"],"state mismatch")
    require(not b.is_game_over(claim_draw=True) and not b.is_check() and b.legal_moves.count()>=2,"ineligible source")
    return b

def record(b,info):
    pv=info.get("pv",[])
    require(pv and pv[0] in b.legal_moves,"source PV missing or illegal")
    require(type(info.get("depth")) is int and info["depth"]>=8 and type(info.get("nodes")) is int and info["nodes"]>0 and info.get("score") is not None,"incomplete native report")
    m=pv[0];score=info["score"].pov(b.turn)
    bound="both" if info.get("lowerbound") and info.get("upperbound") else "lower" if info.get("lowerbound") else "upper" if info.get("upperbound") else "none"
    return {"uci":m.uci(),"san":b.san(m),"quiet":quiet(b,m),"cp":score.score(),"mate":score.mate(),"bound":bound,"depth":info["depth"],"nodes":info["nodes"]}

def run(source,binary,out):
    require(sha(source)==SOURCE and sha(binary)==BINARY,"source or binary SHA mismatch")
    src=json.loads(Path(source).read_text())
    rows=src["positions"]
    require(src["status"]=="FROZEN_SOURCE_PILOT" and src["engine_queries"]==0 and len(rows)==11,"source lock state")
    require(len({r["game_sha256"] for r in rows})==11 and len({" ".join(r["root_fen"].split()[:4]) for r in rows})==11,"duplicate source")
    boards=[board_from(r) for r in rows]
    screen=[];nodes=0
    with chess.engine.SimpleEngine.popen_uci(str(Path(binary).resolve()),timeout=120) as e:
        require("stockfish" in e.id["name"].lower() and "Use NNUE" in e.options,"engine identity")
        e.configure({"Threads":1,"Hash":16,"Use NNUE":False})
        for r,b in zip(rows,boards,strict=True):
            infos=e.analyse(b,chess.engine.Limit(depth=8),multipv=2,game=object(),info=chess.engine.INFO_ALL)
            require(isinstance(infos,list) and len(infos)==2,"MultiPV cardinality")
            rs=[record(b,i) for i in infos]
            decision=classify(rs)
            rec={**r,"pair":[x["uci"] for x in rs],"candidates":rs,**decision}
            screen.append(rec);nodes+=max(x["nodes"] for x in rs)
            print("R72_PAIR",r["game_sha256"][:12],[(x["san"],x["cp"],x["quiet"]) for x in rs],decision,flush=True)
    result={"schema":"c3x-r72-candidate-admission-v1","source_sha256":SOURCE,"engine_sha256":BINARY,"screened":len(screen),"admitted":sum(x["admitted"] for x in screen),"native_queries":len(screen),"nodes_estimate":nodes,"goal_outcomes_seen":False,"full_historical_disjointness_verified":False,"license":"CC BY-SA 4.0 (Lichess broadcast source histories)","screenings":screen}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print("R72_PAIR_LOCK",json.dumps({k:v for k,v in result.items() if k!="screenings"},sort_keys=True),sha(p),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("source","binary","out"):p.add_argument(k)
    a=p.parse_args();run(a.source,a.binary,a.out)
