"""Native Cui-style reconstruction diagnostic on two exposed study positions.

Fixed initial candidate, three solver conditions: Maia1800 alone, main-line
structured guidance + Maia fallback, top-three partial strategy + fallback.
No natural language, human subject, or full paper reproduction.
"""
import argparse
import json
import math
from pathlib import Path
from collections import Counter
import chess
from c3x_analysis_application import NativeEngineSessions
from c3x_explain_two_moves import evaluation_profile
from c3x_assistant import search,policy_check
from c3x_assistant_maia import MaiaPolicy,MODEL_SHA
from c3x_strategy_reconstruction import partial_strategy,principal_subset,play
from native_c3x_mcp_diagnostic import B5,QC3

NODES=40000
ELO=1800
HORIZON=5
K=3

def player_score(cp):
    # Cui et al. Sec.6.1 Lichess sigmoid convention.
    if type(cp) is not int:raise ValueError("RECONSTRUCTION_CP")
    x=.00368*cp
    return 1/(1+math.exp(-x)) if x>=0 else math.exp(x)/(1+math.exp(x))

class Oracle:
    def __init__(self,engine,maia,color):
        self.engine,self.maia,self.color=engine,maia,color
        self.cache={};self.human={};self.counts=Counter()
    def key(self,b):
        return (b.fen(en_passant="fen"),tuple(m.uci() for m in b.move_stack))
    def query(self,b,k):
        key=(self.key(b),k)
        if key not in self.cache:
            rows,n=search(self.engine,b,NODES,k)
            self.counts["engine_calls"]+=1;self.counts["reported_nodes"]+=n
            self.cache[key]=rows
        else:self.counts["engine_cache_hits"]+=1
        return self.cache[key]
    def rank(self,b,k):
        width=K if b.turn!=self.color else 1
        return [r["uci"] for r in self.query(b,width)[:k]]
    def baseline(self,b,path):
        key=self.key(b)
        if key not in self.human:
            p=self.maia(b,ELO);self.human[key]=policy_check(b,p)[0]
            self.counts["maia_calls"]+=1
        return self.human[key],"MAIA_FALLBACK"
    def solver(self,guide):
        def solve(b,path):
            if path in guide:return guide[path],"GUIDED"
            return self.baseline(b,path)
        return solve
    def evaluate(self,b):
        outcome=b.outcome(claim_draw=False)
        if outcome is not None:
            v=.5 if outcome.winner is None else float(outcome.winner==self.color)
            return {"score":v,"terminal":outcome.result(),"bound":"terminal"}
        r=self.query(b,1)[0]
        sign=1 if b.turn==self.color else -1
        if r["mate"] is not None:
            v=float(sign*r["mate"]>0)
        else:v=player_score(sign*r["cp"])
        bound=r["bound"] if sign==1 else {"none":"none","lower":"upper","upper":"lower","both":"both"}[r["bound"]]
        return {"score":v,"cp":None if r["cp"] is None else sign*r["cp"],
                "mate":None if r["mate"] is None else sign*r["mate"],
                "bound":bound,"terminal":None}

def evaluate_case(board,candidate,engine,maia):
    o=Oracle(engine,maia,board.turn)
    guide=partial_strategy(board,candidate,o.rank,horizon=HORIZON,k=K)
    single=principal_subset(guide,board,candidate,o.rank,horizon=HORIZON)
    construct=dict(o.counts)
    conditions={}
    for name,g in (("no_guidance",{}),("mainline",single),("partial_tree",guide)):
        r=play(board,candidate,o.rank,o.solver(g),o.evaluate,horizon=HORIZON,k=K)
        conditions[name]=r
    return {"fen":board.fen(en_passant="fen"),"candidate":candidate,
            "guide":[{"prefix":list(p),"move":u} for p,u in sorted(guide.items())],
            "mainline":[{"prefix":list(p),"move":u} for p,u in sorted(single.items())],
            "construction_counts":construct,"counts":dict(o.counts),"conditions":conditions}

def summarize(cases):
    out={"cases":len(cases),"engine_calls":sum(c["counts"]["engine_calls"] for c in cases),
         "reported_nodes":sum(c["counts"]["reported_nodes"] for c in cases),
         "maia_calls":sum(c["counts"].get("maia_calls",0) for c in cases),
         "guide_entries":sum(len(c["guide"]) for c in cases)}
    for name in ("no_guidance","mainline","partial_tree"):
        rows=[c["conditions"][name] for c in cases]
        out[name]={"mean_final_score":sum(r["final"]["score"] for r in rows)/len(rows),
                   "bound_final":sum(r["final"]["bound"] not in ("none","terminal") for r in rows),
                   "guided_selected_actions":sum(next(x for x in s["options"] if x["reply"]==s["selected_reply"])["source"]=="GUIDED" for r in rows for s in r["steps"])}
    for name in ("mainline","partial_tree"):
        out[name]["better_than_baseline"]=sum(c["conditions"][name]["final"]["score"]>c["conditions"]["no_guidance"]["final"]["score"]+1e-9 for c in cases)
        out[name]["worse_than_baseline"]=sum(c["conditions"][name]["final"]["score"]<c["conditions"]["no_guidance"]["final"]["score"]-1e-9 for c in cases)
    return out

def run(args):
    maia=MaiaPolicy(args.maia_checkpoint)
    sessions=NativeEngineSessions(args.stockfish,evaluation_profile("nnue",args.nnue))
    cases=[]
    with sessions.session() as (engine,provenance):
        for fen,a,b in [(B5,"b7b5","b7b6"),(QC3,"a3c3","a3a7")]:
            for candidate in (a,b):cases.append(evaluate_case(chess.Board(fen),candidate,engine,maia))
    result={"summary":summarize(cases),"cases":cases,"engine_provenance":provenance,
            "maia_checkpoint_sha256":MODEL_SHA,
            "scope":"exposed positions, fixed initial move, structured guidance and Maia fallback; greedy sampled rollouts; no text, no human learning, no exhaustive worst-case proof"}
    Path(args.output).write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("STRATEGY_RECONSTRUCTION_SUMMARY",json.dumps(result["summary"]),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--stockfish",required=True);p.add_argument("--nnue",required=True)
    p.add_argument("--maia-checkpoint",required=True);p.add_argument("--output",default="strategy-reconstruction-receipt.json")
    run(p.parse_args())
