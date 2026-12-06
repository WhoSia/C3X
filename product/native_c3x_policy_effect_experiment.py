"""Native candidate-specific policy effect comparison and acquisition replication.

Select replies from each candidate's own engine and Maia top three.
Use full legal uniform/Maia distributions and explicitly conditional
reciprocal-rank engine distributions; never renormalize missing mass.
Compare actual adaptive and fixed searches on the identical selected pairs.
"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from time import perf_counter
import chess
from c3x_analysis_application import NativeEngineSessions
from c3x_explain_two_moves import board_from_history,evaluation_profile
from c3x_assistant import search,policy_check
from c3x_assistant_maia import MaiaPolicy,MODEL_SHA
from c3x_focused_probe import execute_probe
from c3x_post_reply_probe import post_reply_probe
from c3x_adaptive_acquisition import AcquisitionPolicy,acquire
from c3x_effect_trajectory import trajectory
from c3x_policy_effect_bounds import uniform,rank_policy,coverage,event_set,effect_bounds,difference

POLICY=AcquisitionPolicy()
ELOS=(1200,1800,2400)
K=3

def compare(a,b):
    obs_a,obs_b=a["observations"],b["observations"]
    events=sorted(event_set(obs_a)|event_set(obs_b))
    result={}
    for name,pa in a["policies"].items():
        pb=b["policies"][name]
        rows=[]
        for event in events:
            x,y=effect_bounds(pa,obs_a,event),effect_bounds(pb,obs_b,event)
            rows.append({"metric":event[0],"direction":event[1],"a":x,"b":y,"difference":difference(x,y)})
        result[name]={"a_coverage":coverage(pa,obs_a),"b_coverage":coverage(pb,obs_b),"events":rows}
    return result

def evaluate(board,engine,maia,key):
    start=perf_counter()
    roots,n=search(engine,board,40000,2)
    out={"root_scores":roots,"screen_calls":1,"screen_nodes":n,"branches":[]}
    if len(roots)!=2:return {**out,"reason":"insufficient_candidates"}
    children=[]
    for r in roots:
        child=board.copy(stack=True);child.push_uci(r["uci"])
        if child.is_game_over(claim_draw=False):return {**out,"reason":"terminal_candidate"}
        children.append(child)
    for r,child in zip(roots,children):
        u=r["uci"];a=chess.Move.from_uci(u)
        screen,n=search(engine,child,40000,K)
        out["screen_calls"]+=1;out["screen_nodes"]+=n
        engine_order=[x["uci"] for x in screen]
        policies={"uniform_full":uniform([m.uci() for m in child.legal_moves]),
                  "engine_rank_conditional":rank_policy(engine_order),
                  "engine_first_only":{engine_order[0]:1.0}}
        for elo in ELOS:
            p=maia(child,elo);policy_check(child,p);policies["maia_"+str(elo)]=p
        human_order=sorted(policies["maia_1800"],key=lambda x:(-policies["maia_1800"][x],x))[:K]
        selected=list(dict.fromkeys(engine_order+human_order))
        branch={"uci":u,"engine_order":engine_order,"maia_1800_order":human_order,
                "policies":policies,"observations":{},"paths":[]}
        for reply in selected:
            m=chess.Move.from_uci(reply)
            def forced(n):return execute_probe(board,child,a,m,n,engine)
            def suffix(n):return post_reply_probe(board,child,a,m,n,engine)
            # Deterministic counterbalanced order, distinct game token per search.
            flip=int(hashlib.sha256((key+u+reply).encode()).hexdigest(),16)%2
            if flip:
                t=perf_counter();adaptive=acquire(POLICY,forced,suffix);ta=perf_counter()-t
                t=perf_counter();fixed=forced(POLICY.ceiling);tf=perf_counter()-t
            else:
                t=perf_counter();fixed=forced(POLICY.ceiling);tf=perf_counter()-t
                t=perf_counter();adaptive=acquire(POLICY,forced,suffix);ta=perf_counter()-t
            traj=trajectory(board,adaptive["receipt"]["line"]["uci"],8)
            branch["observations"][reply]=traj
            branch["paths"].append({"reply":reply,"fixed":fixed,"adaptive":adaptive,
                                    "fixed_seconds":tf,"adaptive_seconds":ta,"adaptive_first":bool(flip)})
        out["branches"].append(branch)
    out["comparisons"]=compare(*out["branches"])
    out["elapsed_seconds"]=perf_counter()-start
    return out

def summarize(cases):
    eligible=[c for c in cases if len(c["branches"])==2]
    totals=Counter();policies={}
    for c in eligible:
        totals["screen_calls"]+=c["screen_calls"];totals["screen_nodes"]+=c["screen_nodes"]
        for b in c["branches"]:
            for p in b["paths"]:
                f,a=p["fixed"],p["adaptive"]
                totals["paths"]+=1
                totals["fixed_full"]+=len(f["line"]["uci"])>=8
                totals["adaptive_full"]+=a["complete"]
                totals["fixed_calls"]+=f["engine_calls"];totals["adaptive_calls"]+=a["engine_calls"]
                totals["fixed_nodes"]+=f["reported_nodes"];totals["adaptive_nodes"]+=a["reported_nodes"]
                totals["fixed_seconds"]+=p["fixed_seconds"];totals["adaptive_seconds"]+=p["adaptive_seconds"]
        for name,r in c["comparisons"].items():
            q=policies.setdefault(name,Counter())
            q["roots"]+=1
            for side in ("a","b"):
                q["sampled_mass_sum"]+=r[side+"_coverage"]["sampled_mass"]
                q["complete_mass_sum"]+=r[side+"_coverage"]["complete_mass"]
            resolved=[e for e in r["events"] if e["difference"]["direction"]!="UNRESOLVED"]
            q["events"]+=len(r["events"]);q["resolved_events"]+=len(resolved)
            q["roots_with_resolved"]+=bool(resolved)
            # Naive complete-case rate suggests difference >= .25, but
            # uncertainty bounds may fail to support its direction.
            for e in r["events"]:
                x,y=e["a"]["conditional_observed_rate"],e["b"]["conditional_observed_rate"]
                if x is not None and y is not None and abs(x-y)>=.25:
                    q["naive_large_gap"]+=1
                    q["naive_large_gap_unresolved"]+=e["difference"]["direction"]=="UNRESOLVED"
    return {"roots":len(cases),"eligible":len(eligible),"acquisition":dict(totals),
            "policies":{name:{**q,"mean_sampled_mass":q["sampled_mass_sum"]/(2*q["roots"]),
                               "mean_complete_mass":q["complete_mass_sum"]/(2*q["roots"])}
                        for name,q in policies.items()}}

def run(args):
    raw=Path(args.cohort).read_bytes();data=json.loads(raw)
    maia=MaiaPolicy(args.maia_checkpoint)
    sessions=NativeEngineSessions(args.stockfish,evaluation_profile("nnue",args.nnue))
    cases=[]
    with sessions.session() as (engine,provenance):
        for row in data["positions"]:
            b=board_from_history(row["fen"],row["history"])
            r=evaluate(b,engine,maia,row["game_hash"])
            r.update(game_hash=row["game_hash"],ply=row["ply"],event=row["event"])
            cases.append(r)
            print("POLICY_EFFECT_CASE",json.dumps({"game_hash":r["game_hash"],"branches":len(r["branches"]),
                "paths":sum(len(b["paths"]) for b in r["branches"]),"reason":r.get("reason")}),flush=True)
    result={"summary":summarize(cases),"cases":cases,"provenance":provenance,
            "cohort_sha256":hashlib.sha256(raw).hexdigest(),"maia_checkpoint_sha256":MODEL_SHA,
            "scope":"one finite continuation per reply; partial identification under stated policies; no causal or learner claim"}
    Path(args.output).write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("POLICY_EFFECT_SUMMARY",json.dumps(result["summary"]),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--stockfish",required=True);p.add_argument("--nnue",required=True)
    p.add_argument("--maia-checkpoint",required=True);p.add_argument("--cohort",required=True)
    p.add_argument("--output",default="policy-effect-receipt.json")
    run(p.parse_args())
