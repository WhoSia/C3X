"""R75 prospective ordinal goal frontier with frozen source policy and two judges."""
import argparse,hashlib,json
from pathlib import Path
import chess,chess.engine
from c3x_034_r72_candidate_admission import BINARY,board_from
from c3x_034_r72_b1_pilot import after
from c3x_recursive_strategy import opponent_ranked,player_best
from c3x_goal_certificate import measures,observed_goals
from c3x_034_r74_goal_value import evaluate
from c3x_r75_frontier import frontier,compare_roots,summary,direction,require
LOCK="30e0a18c0cae42d5b0fa412f6c2c393c223bd3acfd9b34c79d0ac4c9c259e79f"
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,d):
    p.write_text(json.dumps(d,sort_keys=True,indent=2)+"\n")
    return sha(p)
def replay(b,trace):
    for u in trace:b=after(b,u)
    return b

def select_prefixes(e,r):
    b=board_from(r)
    roots=[];nodes=0;queries=0
    for u in r["pair"]:
        p=after(b,u);prefixes=[]
        ranked=opponent_ranked(p,e,2,8)
        if ranked:queries+=1;nodes+=max(x["nodes"] for x in ranked)
        for f in ranked:
            v=f["action_uci"];q=after(p,v);base=measures(q,b.turn)
            own=player_best(q,e,8)
            trace=[u,v]
            if own is None:
                prefixes.append({"status":"TERMINAL","trace":trace});continue
            queries+=1;nodes+=own["nodes"];trace.append(own["action_uci"])
            s=after(q,own["action_uci"])
            ranked2=opponent_ranked(s,e,1,8)
            if not ranked2:
                prefixes.append({"status":"TERMINAL","trace":trace});continue
            queries+=1;nodes+=ranked2[0]["nodes"];trace.append(ranked2[0]["action_uci"])
            end=replay(b,trace)
            if end.is_game_over(claim_draw=False):
                prefixes.append({"status":"TERMINAL","trace":trace});continue
            prefixes.append({"status":"OBSERVED","trace":trace,"baseline":base,"fen":end.fen(en_passant="fen"),
                "legal":sorted(m.uci() for m in end.legal_moves)})
        roots.append({"uci":u,"prefixes":prefixes})
    return {"case":r["game_sha256"],"family":r["family"],"pair":r["pair"],"roots":roots,"source_queries":queries,"source_nodes":nodes}

def root_eval(e,b,color):
    if b.is_game_over(claim_draw=False):return {"kind":"TERMINAL","cp":None,"nodes":0}
    info=e.analyse(b,chess.engine.Limit(depth=10),game=object(),info=chess.engine.INFO_ALL)
    require(info.get("depth",0)>=10 and info.get("nodes",0)>0 and info.get("score") is not None and info.get("pv") and info["pv"][0] in b.legal_moves,"root judge incomplete")
    s=info["score"].pov(color)
    kind="BOUND" if info.get("lowerbound") or info.get("upperbound") else "MATE" if s.is_mate() else "CP"
    return {"kind":kind,"cp":s.score() if kind=="CP" else None,"mate":s.mate(),"nodes":info["nodes"],"depth":info["depth"],"pv_uci":[m.uci() for m in info["pv"]]}

def run(candidate,sf,eth,out):
    require(sha(candidate)==LOCK and sha(sf)==BINARY,"candidate or SF identity")
    data=json.loads(Path(candidate).read_text())
    require(data["goal_outcomes_seen"] is False and data["status"]=="ADMITTED" and data["screened"]==48,"candidate lock state")
    rows=[r for r in data["screenings"] if r["stable"]][:16]
    require([r["game_sha256"] for r in rows]==data["selected_games"] and len(rows)>=8 and len({r["family"] for r in rows})>=4,"admission support")
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    games=[]
    with chess.engine.SimpleEngine.popen_uci(str(Path(sf).resolve()),timeout=120) as a,chess.engine.SimpleEngine.popen_uci(str(Path(eth).resolve()),timeout=120) as e:
        require("stockfish" in a.id["name"].lower() and "ethereal" in e.id["name"].lower(),"judge identity")
        a.configure({"Threads":1,"Hash":16,"Use NNUE":False})
        e.configure({k:v for k,v in {"Threads":1,"Hash":16}.items() if k in e.options})
        ids={"sf":a.id,"eth":e.id}
        plans=[select_prefixes(a,r) for r in rows]
        lock=write(out/"R75_PREFIX_LOCK.json",plans)
        print("R75_PREFIX_LOCK",lock,len(plans),flush=True)
        for r,p in zip(rows,plans,strict=True):
            b=board_from(r);color=b.turn
            scores=[root_eval(e,after(b,u),color) for u in r["pair"]]
            root_dir=direction(*[s["cp"] if s["kind"]=="CP" else None for s in scores])
            roots=[]
            for root in p["roots"]:
                prefixes=[]
                for q in root["prefixes"]:
                    if q["status"]!="OBSERVED":
                        prefixes.append(q);continue
                    end=replay(b,q["trace"])
                    require(end.fen(en_passant="fen")==q["fen"] and sorted(m.uci() for m in end.legal_moves)==q["legal"],"locked state")
                    require(measures(replay(b,q["trace"][:2]),color)==q["baseline"],"baseline drift")
                    records=[]
                    for u in q["legal"]:
                        child=after(end,u)
                        goals=None if child.is_game_over(claim_draw=False) else observed_goals(q["baseline"],measures(child,color))
                        records.append({"uci":u,"goals":goals,"sf":evaluate(a,child,color),"eth":evaluate(e,child,color)})
                    prefixes.append({**q,"rows":records,"frontier":{n:frontier(records,n) for n in ("sf","eth")}})
                roots.append({"uci":root["uci"],"prefixes":prefixes})
            game={**p,"roots":roots,"eth_root_scores":scores,"eth_root_direction":root_dir,
                  "comparison":compare_roots(roots,{"eth":root_dir})}
            games.append(game)
            print("R75_GAME",r["game_sha256"][:12],r["pair"],root_dir,json.dumps(game["comparison"]["joint"]["3"],sort_keys=True),flush=True)
        require(sha(out/"R75_PREFIX_LOCK.json")==lock,"prefix lock mutated")
    rr=[x for g in games for r in g["roots"] for p in r["prefixes"] if p["status"]=="OBSERVED" for x in p["rows"]]
    pref=[s for g in games for s in g["eth_root_scores"]]
    result={"scope":"prospective stable candidate new-source sample, mixed time controls, incomplete historical overlap; finite source policy local rank contrast not causality",
            "candidate_sha":LOCK,"prefix_sha":lock,"engine_ids":ids,"engine_sha":{"sf":sha(sf),"eth":sha(eth)},
            "games":games,"selected_games":len(games),"selected_families":data["selected_families"],
            "source_queries":sum(g["source_queries"] for g in games),"source_nodes":sum(g["source_nodes"] for g in games),
            "prefix_count":sum(len(r["prefixes"]) for g in games for r in g["roots"]),
            "legal_final_moves":len(rr),"child_queries":sum(x[n]["kind"]!="TERMINAL" for x in rr for n in ("sf","eth")),
            "root_queries":sum(s["kind"]!="TERMINAL" for s in pref),
            "child_nodes":{n:sum(x[n]["nodes"] for x in rr) for n in ("sf","eth")},"root_nodes":sum(s["nodes"] for s in pref),
            "summary":summary(games)}
    digest=write(out/"R75_RESULTS.json",result)
    print("R75_FINAL",json.dumps({k:v for k,v in result.items() if k!="games"},sort_keys=True),digest,flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("candidate","sf","eth","out"):p.add_argument(k)
    a=p.parse_args();run(a.candidate,a.sf,a.eth,a.out)
