"""Prospective specificity diagnostic on a deterministically frozen TWIC cohort.

Three roots: first and second returned MultiPV moves, and a uniformly
hash-ranked legal move excluding both. Opponent replies are shared across all
three. This tests evidence specificity, not explanation quality or causality.
"""
import argparse
import hashlib
import json
from pathlib import Path
import chess
from c3x_analysis_application import NativeEngineSessions
from c3x_explain_two_moves import board_from_history,evaluation_profile
from c3x_assistant import search
from c3x_focused_probe import execute_probe
from c3x_effect_trajectory import trajectory,recurring_effects
from c3x_matched_effects import paired_effects,summarize_pairs,score_gap

NODES=40000
HORIZON=8
K=3

def hash_rank(key,move):
    return hashlib.sha256((key+"|"+move).encode()).hexdigest()

def random_foil(board,exclude,key):
    legal=sorted(m.uci() for m in board.legal_moves if m.uci() not in exclude)
    return min(legal,key=lambda u:(hash_rank(key,u),u)) if legal else None

def shared_menu(legal_sets, rankings, key,k=K):
    common=set.intersection(*(set(x) for x in legal_sets))
    def rank(u):
        indices=[r.index(u) for r in rankings if u in r]
        return (-len(indices),sum(indices),hash_rank(key,u),u)
    return sorted(common,key=rank)[:k]

def evaluate(board,engine,key):
    roots,n=search(engine,board,NODES,2)
    record={"calls":1,"reported_nodes":n,"root_scores":roots}
    if len(roots)!=2:return {**record,"eligible":False,"reason":"insufficient_root_moves"}
    a,b=[r["uci"] for r in roots]
    c=random_foil(board,{a,b},key)
    if c is None:return {**record,"eligible":False,"reason":"no_random_foil"}
    moves=[a,b,c]
    children=[];legal_sets=[];rankings=[]
    for u in moves:
        child=board.copy(stack=True);child.push_uci(u)
        children.append(child)
        if child.is_game_over(claim_draw=False):
            return {**record,"eligible":False,"reason":"terminal_candidate","moves":moves}
        legal_sets.append({m.uci() for m in child.legal_moves})
    for child in children:
        rows,n=search(engine,child,NODES,3)
        record["calls"]+=1;record["reported_nodes"]+=n
        rankings.append([r["uci"] for r in rows])
    menu=shared_menu(legal_sets,rankings,key)
    if len(menu)<2:return {**record,"eligible":False,"reason":"insufficient_shared_replies","moves":moves,"menu":menu}
    branches=[]
    for u,child in zip(moves,children):
        probes=[]
        for r in menu:
            p=execute_probe(board,child,chess.Move.from_uci(u),chess.Move.from_uci(r),NODES,engine)
            record["calls"]+=1;record["reported_nodes"]+=p["reported_nodes"]
            t=trajectory(board,p["line"]["uci"],HORIZON)
            probes.append({"reply":r,"probe":p,"trajectory":t})
        branches.append({"uci":u,"san":board.san(chess.Move.from_uci(u)),"probes":probes})
    # Equal observed subset across all three candidates, not separate denominators.
    full=[i for i in range(len(menu)) if all(b["probes"][i]["trajectory"]["complete"] for b in branches)]
    record.update(moves=moves,menu=menu,full_replies=[menu[i] for i in full],
                  common_legal=len(set.intersection(*legal_sets)),branches=branches,
                  eligible=len(full)>=2)
    if len(full)<2:return {**record,"reason":"insufficient_complete_triples"}
    for b in branches:
        b["recurring"]=recurring_effects([b["probes"][i] for i in full])["recurring"]
    comparisons={}
    for label,i,j in [("top_vs_second",0,1),("top_vs_random",0,2),("random_vs_second",2,1)]:
        pairs=[]
        for t in full:
            p,q=branches[i]["probes"][t],branches[j]["probes"][t]
            pairs.append({"reply":menu[t],"contrast":paired_effects(p["trajectory"],q["trajectory"]),
                          "cp_gap":score_gap(p["probe"]["forced_reply_score"],q["probe"]["forced_reply_score"])})
        comparisons[label]={"summary":summarize_pairs(pairs),"pairs":pairs}
    record["comparisons"]=comparisons
    return record

def summary(cases):
    eligible=[r for r in cases if r["eligible"]]
    counts={}
    for label in ("top_vs_second","top_vs_random","random_vs_second"):
        pairs=[p for r in eligible for p in r["comparisons"][label]["pairs"]]
        exact=[p["cp_gap"] for p in pairs if p["cp_gap"] is not None]
        counts[label]={"recurring_roots":sum(bool(r["comparisons"][label]["summary"]["recurring"]) for r in eligible),
                       "pairs":len(pairs),"pairs_with_effect":sum(bool(p["contrast"]["effects"]) for p in pairs),
                       "exact_cp_pairs":len(exact),"a_ahead_30cp":sum(g>=30 for g in exact),
                       "b_ahead_30cp":sum(g<=-30 for g in exact)}
    return {"roots":len(cases),"eligible":len(eligible),
            "ineligible_reasons":{x:sum(r.get("reason")==x for r in cases) for x in sorted({r["reason"] for r in cases if not r["eligible"]})},
            "recurrence_by_branch":{name:sum(bool(r["branches"][i]["recurring"]) for r in eligible) for i,name in enumerate(("top","second","random"))},
            "comparisons":counts,"calls":sum(r["calls"] for r in cases),
            "reported_nodes":sum(r["reported_nodes"] for r in cases)}

def run(args):
    raw=Path(args.cohort).read_bytes()
    cohort=json.loads(raw)
    sessions=NativeEngineSessions(args.stockfish,evaluation_profile("nnue",args.nnue))
    cases=[]
    with sessions.session() as (engine,provenance):
        for row in cohort["positions"]:
            board=board_from_history(row["fen"],row["history"])
            r=evaluate(board,engine,row["game_hash"])
            r["game_hash"]=row["game_hash"];r["ply"]=row["ply"];r["event"]=row["event"]
            cases.append(r)
            print("SPECIFICITY_CASE",json.dumps({"game_hash":r["game_hash"],"ply":r["ply"],"eligible":r["eligible"],"reason":r.get("reason"),"moves":r.get("moves"),"menu":r.get("menu"),"full":r.get("full_replies")}),flush=True)
    result={"summary":summary(cases),"source_cohort_sha256":hashlib.sha256(raw).hexdigest(),
            "provenance":provenance,"cases":cases}
    Path(args.output).write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("SPECIFICITY_SUMMARY",json.dumps(result["summary"]),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--stockfish",required=True);p.add_argument("--nnue",required=True)
    p.add_argument("--cohort",required=True);p.add_argument("--output",default="specificity-receipt.json")
    run(p.parse_args())
