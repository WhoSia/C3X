"""R72 pilot: new source, frozen d8 pairs; B1 endpoints before strategic outcomes."""
import argparse
import collections
import hashlib
import itertools
import json
from pathlib import Path
from time import perf_counter
import chess
import chess.engine
from c3x_034_r72_candidate_admission import BINARY, board_from, record, classify
from c3x_034_r70_counterexample_selection import geometry_capacity
from c3x_plan_coach import measures, observed_goals
from c3x_recursive_strategy import opponent_ranked, player_best
from c3x_explain_two_moves import engine_score
from r71_shared_portfolio import GOALS, objective, require
from r71_certificate_audit import certificate_first, compare, summary

LOCK="989557ac9f8c5f96567c62a3268e856545e64bf8c7681835cd37a7bed331acfb"
METHODS=("engine","lexical","joint_geometry","joint_hybrid","certificate_first")

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,obj):
    p.write_text(json.dumps(obj,sort_keys=True,indent=2)+"\n")
    return sha(p)
def after(b,u):
    c=b.copy(stack=True);m=chess.Move.from_uci(u)
    require(m in c.legal_moves and not c.is_game_over(claim_draw=False),"illegal trace")
    c.push(m);return c
def timed(fn,*args):
    t=perf_counter();v=fn(*args);return v,perf_counter()-t
def pair_stability(e,rows):
    out=[]
    for r in rows:
        b=board_from(r)
        infos=e.analyse(b,chess.engine.Limit(depth=14),multipv=2,game=object(),info=chess.engine.INFO_ALL)
        require(isinstance(infos,list) and len(infos)==2 and all(x["depth"]>=14 for x in infos),"d14 source")
        records=[record(b,i) for i in infos];p=[x["uci"] for x in records]
        require(len(set(p))==2,"d14 pair")
        out.append({"game":r["game_sha256"],"d8":r["pair"],"d14":p,"unordered_same":set(p)==set(r["pair"]),
                    "ordered_same":p==r["pair"],"d14_candidates":records,"d14_screen":classify(records)})
    return out

def selectors(keys,ranked,caps):
    k=min(2,len(keys));pairs=list(itertools.combinations(keys,k))
    require(k>0 and len(ranked)==k and len(set(ranked))==k and set(ranked)<=set(keys),"rank support")
    out={};times={}
    funcs={"engine":lambda:tuple(ranked),"lexical":lambda:tuple(keys[:k]),
           "joint_geometry":lambda:min(pairs,key=lambda q:objective(q,caps)),
           "joint_hybrid":lambda:min((q for q in pairs if ranked[0] in q),key=lambda q:objective(q,caps)),
           "certificate_first":lambda:certificate_first(keys,ranked,caps)}
    for m in METHODS:out[m],times[m]=timed(funcs[m])
    return out,times

def prefix_records(e,rows):
    plans=[];omitted=[];common={"nodes":0,"queries":0,"seconds":0.0}
    for r in rows:
        b=board_from(r)
        for u in r["pair"]:
            p=after(b,u)
            if p.is_game_over(claim_draw=False):
                omitted.append({"case":r["game_sha256"],"root":u,"reason":"ROOT_TERMINAL"});continue
            first,elapsed=timed(opponent_ranked,p,e,2,8)
            common["nodes"]+=max(x["nodes"] for x in first);common["queries"]+=1;common["seconds"]+=elapsed
            for f in first:
                v=f["action_uci"];q=after(p,v)
                own,elapsed=timed(player_best,q,e,8)
                if own is None:
                    omitted.append({"case":r["game_sha256"],"root":u,"first":v,"reason":"FIRST_REPLY_TERMINAL"});continue
                common["nodes"]+=own["nodes"];common["queries"]+=1;common["seconds"]+=elapsed
                baseline=measures(q,b.turn);s=after(q,own["action_uci"])
                if s.is_game_over(claim_draw=False):
                    omitted.append({"case":r["game_sha256"],"root":u,"first":v,"reason":"FIRST_OWN_TERMINAL"});continue
                keys=sorted(m.uci() for m in s.legal_moves)
                rank,t_rank=timed(opponent_ranked,s,e,2,8)
                ranked=[x["action_uci"] for x in rank]
                caps,t_geom=timed(lambda:{w:geometry_capacity(after(s,w),baseline,b.turn) for w in keys})
                selected,t_select=selectors(keys,ranked,caps)
                rec={"case":r["game_sha256"],"event":r["source_round"],"root":u,"root_san":b.san(chess.Move.from_uci(u)),
                     "first":v,"first_own":own["action_uci"],"baseline":baseline,"legal":keys,"ranked":ranked,
                     "capacities":caps,"selected":{m:list(x) for m,x in selected.items()},
                     "cost":{"rank_nodes":max(x["nodes"] for x in rank),"rank_seconds":t_rank,
                             "geometry_seconds":t_geom,"geometry_moves":sum(c["enumerated"] for c in caps.values()),
                             "selection_seconds":t_select}}
                plans.append((rec,s,b.turn))
    return plans,omitted,common

def outcomes(e,rec,s,color):
    rows={}
    for v in rec["legal"]:
        t=after(s,v)
        r={"reply":v,"own":None,"goals":None,"terminal":None,"nodes":0,"seconds":0.0}
        if t.is_game_over(claim_draw=False):
            r["terminal"]=t.result(claim_draw=False)
        else:
            info,elapsed=timed(lambda:e.analyse(t,chess.engine.Limit(depth=8),game=object(),info=chess.engine.INFO_ALL))
            score=engine_score(info,t,color,8);require(score["pv_uci"],"final PV")
            w=score["pv_uci"][0];end=after(t,w)
            r.update(own=w,nodes=score["nodes"],seconds=elapsed,score=score)
            if end.is_game_over(claim_draw=False):r["terminal"]=end.result(claim_draw=False)
            else:r["goals"]=observed_goals(rec["baseline"],measures(end,color))
        rows[v]=r
    rec["rows"]=rows
    result=compare(rec,rec["selected"])
    for m in METHODS:
        q=rec["selected"][m]
        result.setdefault("accounted_cost",{})[m]={
            "nodes":sum(rows[v]["nodes"] for v in q)+(rec["cost"]["rank_nodes"] if m in ("engine","joint_hybrid","certificate_first") else 0),
            "seconds":sum(rows[v]["seconds"] for v in q)+rec["cost"]["selection_seconds"][m]+(rec["cost"]["rank_seconds"] if m in ("engine","joint_hybrid","certificate_first") else 0)+(rec["cost"]["geometry_seconds"] if m in ("joint_geometry","joint_hybrid","certificate_first") else 0),
            "geometry_moves":rec["cost"]["geometry_moves"] if m in ("joint_geometry","joint_hybrid","certificate_first") else 0}
    return result

def paired(records):
    out={}
    for stratum in ("certificate","no_certificate"):
        xs=[r for p in records for r in p["records"] if r["stratum"]==stratum]
        out[stratum]={}
        for base in ("engine","certificate_first"):
            out[stratum][base]={"win":sum(r["detected"]["joint_geometry"] and not r["detected"][base] for r in xs),
                                "loss":sum(not r["detected"]["joint_geometry"] and r["detected"][base] for r in xs)}
    return out

def run(src,binary,out):
    require(sha(src)==LOCK and sha(binary)==BINARY,"frozen source or binary")
    data=json.loads(Path(src).read_text());rows=[x for x in data["screenings"] if x["admitted"]]
    require(data["goal_outcomes_seen"] is False and data["screened"]==11 and len(rows)==7,"candidate freeze")
    for r in rows:require(classify(r["candidates"])["admitted"],"candidate rule")
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    with chess.engine.SimpleEngine.popen_uci(str(Path(binary).resolve()),timeout=120) as e:
        e.configure({"Threads":1,"Hash":16,"Use NNUE":False})
        stable=pair_stability(e,rows);lock=write(out/"R72_DEPTH_LOCK.json",stable)
        print("R72_DEPTH_LOCK",lock,json.dumps(stable),flush=True)
        plans,omitted,common=prefix_records(e,rows)
        selection_lock=write(out/"R72_SELECTION_LOCK.json",[r for r,_,_ in plans])
        print("R72_SELECTION_LOCK",selection_lock,len(plans),flush=True)
        records=[]
        for rec,s,c in plans:records.append(outcomes(e,rec,s,c))
        require(sha(out/"R72_DEPTH_LOCK.json")==lock and sha(out/"R72_SELECTION_LOCK.json")==selection_lock,"lock mutated")
    stableids={r["game"] for r in stable if r["unordered_same"]}
    strata=summary(records)
    result={"scope":"seven admitted new-source games, full second replies at selected first prefixes; pilot HOLD, not independent confirmation",
            "candidate_lock":LOCK,"depth_lock":lock,"selection_lock":selection_lock,
            "status":"PILOT_HOLD_MIN_8_GAMES","admitted_games":len(rows),"stable_games":len(stableids),"stable_subset_status":"DESCRIPTIVE" if len(stableids)>=4 else "HOLD_MIN_4",
            "summary":strata,"paired":paired(records),"stable_summary":summary([r for r in records if r["case"] in stableids]),
            "by_game":{g["game_sha256"]:summary([r for r in records if r["case"]==g["game_sha256"]]) for g in rows},
            "by_goal":{g:summary([{**p,"records":[x for x in p["records"] if x["goal"]==g]} for p in records]) for g in GOALS},
            "common_prefix_cost":common,"cost":{m:{k:sum(r["accounted_cost"][m][k] for r in records) for k in ("nodes","seconds","geometry_moves")} for m in METHODS},
            "prefixes":len(plans),"legal_second_replies":sum(len(r["legal"]) for r,_,_ in plans),
            "full_final_queries":sum(sum(v["own"] is not None for v in r["rows"].values()) for r,_,_ in plans),
            "full_final_nodes":sum(sum(v["nodes"] for v in r["rows"].values()) for r,_,_ in plans),
            "omitted_prefixes":omitted,"records":records,"raw_prefixes":[r for r,_,_ in plans]}
    receipt=write(out/"R72_RESULTS.json",result)
    print("R72_FINAL",json.dumps({k:v for k,v in result.items() if k not in ("records","raw_prefixes","by_game")},sort_keys=True),receipt,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("source","binary","out"):p.add_argument(key)
    a=p.parse_args();run(a.source,a.binary,a.out)
