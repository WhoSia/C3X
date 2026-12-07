"""Offline fixed-node two-candidate search with scoped ac1 exchange.

Each arm starts a fresh engine process. Equal requested node counts, not
equal elapsed time. No-hit is an explicit censored result. Original and
disabled/sham controls must agree in deterministic search fields.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import queue
import subprocess
import threading
import time
import chess
from c3x_c40_native_reciprocal_patch import inputs,eligible,source_history,require,sha,SALT,CAP_PER_BUCKET
from c3x_reciprocal_patch import design,patch,negate,dot

NODES=40000
ENV=("C3X_TARGET_FEN","C3X_EXPECTED_AC1","C3X_REPLACEMENT_AC1")

def parse_info(line):
    t=line.split()
    if not t or t[0]!="info" or "pv" not in t or "score" not in t or "multipv" not in t:return None
    def field(k):return int(t[t.index(k)+1])
    i=t.index("score");kind=t[i+1]
    require(kind in ("cp","mate"),"SEARCH_SCORE")
    return {"rank":field("multipv"),"depth":field("depth"),"nodes":field("nodes"),
            "kind":kind,"score":int(t[i+2]),"bound":"lower" if "lowerbound" in t else "upper" if "upperbound" in t else "none",
            "pv":t[t.index("pv")+1:]}

def validate_pv(board,pv,pair):
    require(bool(pv) and pv[0] in pair,"SEARCH_PV_ROOT")
    b=board.copy(stack=True)
    for u in pv:
        m=chess.Move.from_uci(u)
        require(m in b.legal_moves,"SEARCH_PV_ILLEGAL")
        b.push(m)

def search(binary,board,history,pair,target=None,expected=None,replacement=None,*,nodes=NODES,scalar_delta=None):
    require(type(nodes) is int and nodes>0,"SEARCH_BUDGET")
    env=os.environ.copy()
    for k in (*ENV,"C3X_SCALAR_DELTA"):env.pop(k,None)
    if scalar_delta is not None:
        require(target is not None and expected is None and replacement is None and type(scalar_delta) is int and abs(scalar_delta)<=100000,"SEARCH_SCALAR_CONFIG")
        env.update({"C3X_TARGET_FEN":target,"C3X_SCALAR_DELTA":str(scalar_delta)})
    elif target is not None:
        require(expected is not None and replacement is not None,"SEARCH_CONFIG")
        env.update(dict(zip(ENV,[target," ".join(map(str,expected))," ".join(map(str,replacement))])))
    q=queue.Queue();raw=[]
    p=subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                       text=True,bufsize=1,env=env)
    def pump():
        for line in p.stdout:q.put(line.rstrip("\n"))
        q.put(None)
    threading.Thread(target=pump,daemon=True).start()
    deadline=time.monotonic()+120
    def send(s):p.stdin.write(s+"\n");p.stdin.flush()
    def receive():
        line=q.get(timeout=max(.01,deadline-time.monotonic()))
        require(line is not None,"SEARCH_PREMATURE_EOF")
        raw.append(line);return line
    def until(marker):
        while receive()!=marker:pass
    rows={};hits=[]
    try:
        send("uci");until("uciok")
        for name,value in (("Threads",1),("Hash",16),("Use NNUE","true"),("MultiPV",2)):
            send(f"setoption name {name} value {value}")
        send("ucinewgame");send("isready");until("readyok")
        send("position startpos moves "+" ".join(history))
        send(f"go nodes {nodes} searchmoves "+" ".join(pair))
        while True:
            line=receive()
            if line.startswith("C3X_HIT "):
                _,a,b=line.split();hits.append([int(a),int(b)])
            elif line.startswith("bestmove "):
                best=line.split()[1];break
            else:
                r=parse_info(line)
                if r:
                    validate_pv(board,r["pv"],pair);rows[r["rank"]]=r
        send("quit");p.wait(timeout=10);require(p.returncode==0,"SEARCH_EXIT")
    finally:
        if p.poll() is None:p.kill();p.wait()
        p.stdin.close();p.stdout.close()
    require(best in pair and set(rows)=={1,2},"SEARCH_FINAL_ROWS")
    require({r["pv"][0] for r in rows.values()}==set(pair),"SEARCH_FINAL_PAIR")
    require(rows[1]["pv"][0]==best,"SEARCH_BESTMOVE")
    return {"best":best,"rows":[rows[1],rows[2]],"hits":hits,
            "reported_nodes":max(r["nodes"] for r in rows.values()),
            "transcript_sha256":hashlib.sha256(("\n".join(raw)+"\n").encode()).hexdigest()}

def signature(r):
    return r["best"],r["rows"]

def compare(base,arm,pair):
    a={r["pv"][0]:r for r in base["rows"]};b={r["pv"][0]:r for r in arm["rows"]}
    exact=all(r["kind"]=="cp" and r["bound"]=="none" for r in [*a.values(),*b.values()])
    gap=lambda x:x[pair[0]]["score"]-x[pair[1]]["score"]
    return {"best_changed":base["best"]!=arm["best"],
            "gap_delta_cp":gap(b)-gap(a) if exact else None,
            "base_gap_cp":gap(a) if exact else None,"arm_gap_cp":gap(b) if exact else None,
            "hit":bool(arm["hits"]),"exact_cp":exact}

def run(args):
    nodes=args.nodes
    n,r,src=inputs(args.native_zip,args.readout_zip);buckets,counts=eligible(n)
    results=[]
    for bucket,rows in sorted(buckets.items()):
        g=r["groups"][str(bucket)]
        for row in sorted(rows,key=lambda x:(sha((SALT+x["case"]).encode()),x["case"]))[:CAP_PER_BUCKET]:
            history=source_history(row,src[row["case"]]);board=chess.Board()
            for u in history:board.push_uci(u)
            pair=row["pair"];a,b=[c["activation"] for c in row["children"]]
            vectors=[a["ac1"],b["ac1"]]
            plan=design(*vectors,g["weights"],row["case"])
            require(plan is not None,"SEARCH_DESIGN")
            original=search(args.original,board,history,pair,nodes=nodes)
            disabled=search(args.patched,board,history,pair,nodes=nodes)
            require(signature(original)==signature(disabled) and not disabled["hits"],"SEARCH_DISABLED_PARITY")
            out={"case":row["case"],"pair":pair,"original":original,"disabled":disabled,"directions":[]}
            for i in (0,1):
                child=board.copy(stack=True);child.push_uci(pair[i])
                target=child.fen(en_passant="legal")
                arms={};comparisons={}
                for name in ("sham","joint","full","matched"):
                    if name not in plan["deltas"]:continue
                    d=plan["deltas"][name];d=d if i==0 else negate(d)
                    v=patch(vectors[i],d)
                    report=search(args.patched,board,history,pair,target,vectors[i],v,nodes=nodes)
                    y=sum(x*y for x,y in zip(g["weights"],vectors[i]))+g["bias"]
                    require(all(h==[y,y+dot(g["weights"],d)] for h in report["hits"]),"SEARCH_HIT_PARITY")
                    if name=="sham":require(signature(original)==signature(report),"SEARCH_SHAM_PARITY")
                    if not report["hits"]:require(signature(original)==signature(report),"SEARCH_NO_HIT_PARITY")
                    arms[name]=report
                    comparisons[name]=compare(original,report,pair)
                out["directions"].append({"target":target,"candidate":pair[i],"arms":arms,"comparisons":comparisons})
            results.append(out)
            print("SCOPED_CASE",row["case"][:12],[(d["candidate"],{k:(len(v["hits"]),v["best"]) for k,v in d["arms"].items()}) for d in out["directions"]],flush=True)
    searches=[x for r in results for x in (r["original"],r["disabled"])]+[v for r in results for d in r["directions"] for v in d["arms"].values()]
    summary={"roots":len(results),"searches":len(searches),"reported_nodes":sum(x["reported_nodes"] for x in searches)}
    for name in ("sham","joint","full","matched"):
        ds=[d["comparisons"][name] for r in results for d in r["directions"] if name in d["comparisons"]]
        summary[name]={"arms":len(ds),"hit":sum(x["hit"] for x in ds),"best_changed":sum(x["best_changed"] for x in ds),
                       "exact_cp":sum(x["exact_cp"] for x in ds),
                       "exact_hit_gap_changed":sum(x["hit"] and x["gap_delta_cp"] not in (None,0) for x in ds)}
    result={"requested_nodes_per_search":nodes,"summary":summary,"records":results,"original_sha":sha(Path(args.original).read_bytes()),
            "patched_sha":sha(Path(args.patched).read_bytes()),
            "scope":"historical exposed pairs, restricted two-root-candidate MultiPV search, one exact FEN target per process; effects conditional on finite modified engine; no semantic or learner claim"}
    Path(args.output).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print("SCOPED_SEARCH_SUMMARY",json.dumps(summary),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("native-zip","readout-zip","original","patched","output"):p.add_argument("--"+name,required=True)
    p.add_argument("--nodes",type=int,default=NODES,choices=(20000,40000,80000))
    run(p.parse_args())
