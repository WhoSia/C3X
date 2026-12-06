"""Frozen effect-recurrence diagnostic with matched candidate/foil acquisition.

Historical tactical games are reused; a separate rook-ending game provides
a positional stress case, not an independently certified holdout. No
claims of strategic correctness or learner improvement from coverage alone.
"""
import argparse
import json
from pathlib import Path
import chess
from c3x_analysis_application import NativeEngineSessions
from c3x_explain_two_moves import evaluation_profile
from c3x_assistant import search, line
from c3x_effect_trajectory import trajectory, recurring_effects
from native_c3x_reply_selection_experiment import GAMES
from native_c3x_relevance_experiment import PLIES, target_support

CAPABLANCA = "d4 e6 Nf3 f5 c4 Nf6 Bg5 Be7 Nc3 O-O e3 b6 Bd3 Bb7 O-O Qe8 Qe2 Ne4 Bxe7 Nxc3 bxc3 Qxe7 a4 Bxf3 Qxf3 Nc6 Rfb1 Rae8 Qh3 Rf6 f4 Na5 Qf3 d6 Re1 Qd7 e4 fxe4 Qxe4 g6 g3 Kf8 Kg2 Rf7 h4 d5 cxd5 exd5 Qxe8+ Qxe8 Rxe8+ Kxe8 h5 Rf6 hxg6 hxg6 Rh1 Kf8 Rh7 Rc6 g4 Nc4 g5 Ne3+ Kf3 Nf5 Bxf5 gxf5 Kg3 Rxc3+ Kh4 Rf3 g6 Rxf4+ Kg5 Re4 Kf6 Kg8 Rg7+ Kh8 Rxc7 Re8 Kxf5 Re4 Kf6 Rf4+ Ke5 Rg4 g7+ Kg8 Rxa7 Rg1 Kxd5 Rc1 Kd6 Rc2 d5 Rc1 Rc7 Ra1 Kc6 Rxa4 d6"
CAPABLANCA_PLIES=(35,36,51,52,67,68,79,80)
HORIZON=8
ROOT_NODES=40000
REPLY_NODES=40000

def cohort():
    for name, game, plies in [(n,g,PLIES) for n,g in GAMES.items()]+[
            ("capablanca-tartakower-1924",CAPABLANCA,CAPABLANCA_PLIES)]:
        b=chess.Board()
        saved={}
        for i,san in enumerate(game.split(),1):
            b.push_san(san)
            if i in plies: saved[i]=b.copy(stack=True)
        # Capablanca game ended by resignation, explicitly 1-0 in source.
        if name!="capablanca-tartakower-1924" and not b.is_game_over(claim_draw=False):
            raise ValueError("EFFECT_COHORT_COMPLETION")
        for i in plies: yield name,i,saved[i]

def collect(board,engine,root):
    u=root["uci"]
    child=board.copy(stack=True)
    child.push_uci(u)
    if child.is_game_over(claim_draw=False):
        return {"uci":u,"san":root["san"],"calls":0,"reported_nodes":0,"sampled":0,
                "legal":0,"full":0,"target_recurrent":False,"recurring":[],"paths":[]}
    replies,n=search(engine,child,REPLY_NODES,3)
    paths=[]
    lines=[]
    for r in replies:
        pv=[u]+r["pv"]
        l=line(board,pv,HORIZON)
        lines.append(l)
        paths.append({"reply":r["uci"],"line":l["uci"],"trajectory":trajectory(board,pv,HORIZON)})
    out=recurring_effects(paths)
    # Same fully observed paths for both representations.
    full_lines=[l for l,p in zip(lines,paths) if p["trajectory"]["complete"]]
    targets=target_support(full_lines)
    return {"uci":u,"san":root["san"],"calls":1,"reported_nodes":n,
            "legal":child.legal_moves.count(),"sampled":len(paths),"full":out["complete"],
            "target_recurrent":bool(targets and targets[0][1]>=2),
            "recurring":out["recurring"],"paths":paths}

def evaluate(board,engine):
    roots,n=search(engine,board,ROOT_NODES,2)
    branches=[collect(board,engine,r) for r in roots]
    full_pair=len(branches)==2 and all(b["full"]>=2 for b in branches)
    specific=[]
    shared=[]
    if full_pair:
        a,b=branches
        # Match common first-reply UCI where possible, preventing an apparent
        # contrast caused solely by choosing different opponent responses.
        common=sorted({p["reply"] for p in a["paths"] if p["trajectory"]["complete"]}&
                      {p["reply"] for p in b["paths"] if p["trajectory"]["complete"]})
        def keys(x): return {(e["metric"],e["direction"]) for e in x["recurring"]}
        ka,kb=keys(a),keys(b)
        specific=sorted(ka-kb)
        shared=sorted(ka&kb)
        matched=[]
        for r in common:
            pa=next(p for p in a["paths"] if p["reply"]==r)
            pb=next(p for p in b["paths"] if p["reply"]==r)
            def effects(p):
                return {(e["metric"],e["direction"]) for e in p["trajectory"]["effects"] if e["final_two_observed"]}
            matched.append({"reply":r,"candidate_only":sorted(effects(pa)-effects(pb))})
    else:
        common=[];matched=[]
    return {"fen":board.fen(en_passant="fen"),"history":[m.uci() for m in board.move_stack],
            "branches":branches,"full_pair":full_pair,"candidate_only":specific,"shared":shared,
            "common_replies":common,"matched_reply_effects":matched,
            "engine_calls":1+sum(b["calls"] for b in branches),
            "reported_nodes":n+sum(b["reported_nodes"] for b in branches)}

def summarize(cases):
    eligible=[r for r in cases if r["branches"][0]["full"]>=2]
    pairs=[r for r in cases if r["full_pair"]]
    return {"roots":len(cases),"eligible":len(eligible),
            "target_recurrence":sum(r["branches"][0]["target_recurrent"] for r in eligible),
            "effect_recurrence":sum(bool(r["branches"][0]["recurring"]) for r in eligible),
            "effect_without_target":sum(bool(r["branches"][0]["recurring"]) and not r["branches"][0]["target_recurrent"] for r in eligible),
            "eligible_pairs":len(pairs),"candidate_only":sum(bool(r["candidate_only"]) for r in pairs),
            "shared":sum(bool(r["shared"]) for r in pairs),
            "pairs_with_common_reply":sum(bool(r["common_replies"]) for r in pairs),
            "pairs_with_matched_effect_difference":sum(any(m["candidate_only"] for m in r["matched_reply_effects"]) for r in pairs),
            "engine_calls":sum(r["engine_calls"] for r in cases),
            "reported_nodes":sum(r["reported_nodes"] for r in cases)}

def run(args):
    sessions=NativeEngineSessions(args.stockfish,evaluation_profile("nnue",args.nnue))
    cases=[]
    with sessions.session() as (engine,provenance):
        for game,ply,board in cohort():
            r=evaluate(board,engine)
            r.update(game=game,ply=ply)
            cases.append(r)
    summary=summarize(cases)
    groups={"historical_tactical":summarize([r for r in cases if r["game"]!="capablanca-tartakower-1924"]),
            "capablanca":summarize([r for r in cases if r["game"]=="capablanca-tartakower-1924"])}
    Path(args.output).write_text(json.dumps({"summary":summary,"groups":groups,"provenance":provenance,"cases":cases},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("EFFECT_SUMMARY",json.dumps(summary),flush=True)
    print("EFFECT_GROUPS",json.dumps(groups),flush=True)
    for r in cases:
        print("EFFECT_CASE",json.dumps({"game":r["game"],"ply":r["ply"],"moves":[b["san"] for b in r["branches"]],
            "full":[b["full"] for b in r["branches"]],"target":r["branches"][0]["target_recurrent"],
            "recurring":r["branches"][0]["recurring"],"candidate_only":r["candidate_only"],
            "shared":r["shared"],"matched":r["matched_reply_effects"]},ensure_ascii=False),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--stockfish",required=True)
    p.add_argument("--nnue",required=True)
    p.add_argument("--output",default="effect-trajectory-receipt.json")
    run(p.parse_args())
