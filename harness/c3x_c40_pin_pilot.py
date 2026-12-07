"""Frozen seven-root natural pin pilot. No source selection after outcomes.
Raw fc2, full static score and finite search are distinct estimands.
No learned channel selection or isolated causal pin effect is claimed.
"""
import argparse,collections,json,hashlib
from pathlib import Path
import chess
from c3x_pin_contrast_cohort import load
from c3x_pin_contrast import contrasts
from c3x_029_p34_r3_direct_nnue_classical_eval_trace import trace
from c3x_037_r81_activation import parse
from c3x_nnue_readout_sanity import load as load_zip,READOUT_ZIP
from c3x_assistant import search
from c3x_analysis_application import NativeEngineSessions
from c3x_explain_two_moves import evaluation_profile

LOCK="82e1f9db9b69bd2c2dc088fa8570e32d0c25edc99c7b88fb30a4e69730a1ba63"
BUDGETS=(20000,80000)
def require(x,msg):
    if not x:raise ValueError(msg)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def exact_gap(a,b):
    if any(r["cp"] is None or r["mate"] is not None or r["bound"]!="none" for r in (a,b)):return None
    return a["cp"]-b["cp"]
def sign(x):return None if x is None else (x>0)-(x<0)
def run(a):
    lock=load(a.lock,LOCK);require(lock["selected"]==7 and lock["engine_calls"]==0,"PIN_LOCK")
    weights=load_zip(a.readout,READOUT_ZIP,"R83B_READOUT.json")["groups"]
    rows=[];counts=collections.Counter()
    with NativeEngineSessions(a.original,evaluation_profile("nnue",a.nnue)).session() as (engine,provenance):
        for r in lock["positions"]:
            b=chess.Board()
            for u in r["history"]:b.push_uci(u)
            p=r["contrast"];require(p in contrasts(b),"PIN_REPLAY")
            children=[]
            for arm in ("pin","control"):
                u=p[arm];hist=r["history"]+[u];child=b.copy(stack=True);child.push_uci(u)
                require(child.fen(en_passant="fen")==p[arm+"_fen"],"PIN_FEN")
                t,raw=trace(a.patched,hist);t0,_=trace(a.original,hist);counts["static_calls"]+=2
                require(t==t0 and t["status"]=="DIRECT_STATIC_TRACE_OK","PIN_STATIC_PARITY")
                h=parse(raw);g=weights[str(h["meta"][0])]
                require(sum(x*y for x,y in zip(g["weights"],h["ac1"],strict=True))+g["bias"]==h["scalar"][0],"PIN_READOUT_PARITY")
                rr={}
                for n in BUDGETS:
                    z,k=search(engine,b,n,forced=chess.Move.from_uci(u))
                    rr[str(n)]=z[0];counts["searches"]+=1;counts["nodes"]+=k
                children.append({"arm":arm,"uci":u,"trace":t,"activation":h,"search":rr})
            x,y=children
            # meta[1] is the learned PSQT scalar, not a material-count label.
            # Quiet moves preserve bucket and side, not PSQT values.
            require(all(x["activation"]["meta"][i]==y["activation"]["meta"][i] for i in (0,2)),"PIN_BUCKET")
            # raw scores are in side-to-move (opponent) perspective.
            raw_gap=y["activation"]["scalar"][0]-x["activation"]["scalar"][0]
            mover_sign=1 if b.turn else -1
            gaps={"raw_fc2":raw_gap,"raw_skip":y["activation"]["scalar"][1]-x["activation"]["scalar"][1],
                  "raw_positional":y["activation"]["scalar"][2]-x["activation"]["scalar"][2],
                  "raw_psqt":y["activation"]["meta"][1]-x["activation"]["meta"][1],"nnue_pawns":mover_sign*(x["trace"]["nnue_white_pawns"]-y["trace"]["nnue_white_pawns"]),
                  "final_pawns":mover_sign*(x["trace"]["final_white_pawns"]-y["trace"]["final_white_pawns"]),
                  "classical_pawns":mover_sign*(x["trace"]["classical_white_pawns"]-y["trace"]["classical_white_pawns"])}
            for n in BUDGETS:gaps[str(n)]=exact_gap(x["search"][str(n)],y["search"][str(n)])
            rows.append({"case":r["game_hash"],"event":r["event"],"contrast":p,"gaps":gaps,"children":children})
            print("PIN_CASE",r["game_hash"][:12],json.dumps(gaps),flush=True)
    metrics={k:dict(collections.Counter(str(sign(r["gaps"][k])) for r in rows)) for k in rows[0]["gaps"]}
    result={"summary":{"roots":len(rows),**counts,"signs":metrics},"records":rows,"provenance":provenance,
            "lock_sha":LOCK,"patched_sha":sha(a.patched),"scope":"seven outcome-blind natural contrasts; no isolated pin effect; static perspective and finite root forced scores separate"}
    Path(a.output).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print("PIN_PILOT_SUMMARY",json.dumps(result["summary"]),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("lock","readout","original","patched","nnue","output"):p.add_argument("--"+k,required=True)
    run(p.parse_args())
