"""R74: finite-budget cross-engine opportunity cost on exposed R72 prefixes.

This is a method-development pilot. SF16 and Ethereal independently value
every child of a fixed position. Neither evaluates its own selected subset.
No causal preference or objective game-theoretic value claim.
"""
import argparse,collections,hashlib,json,statistics
from pathlib import Path
import chess,chess.engine
from c3x_034_r72_candidate_admission import BINARY,board_from
from c3x_034_r72_b1_pilot import LOCK,after
from c3x_goal_certificate import GOALS,measures,observed_goals
from r71_shared_portfolio import require
REF="81f506090fedec334a119226129e155b823cb76656a3ec45a283e80af86c396c"
DEPTH=6

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def evaluate(engine,b,color):
    if b.is_game_over(claim_draw=False):
        return {"kind":"TERMINAL","result":b.result(claim_draw=False),"cp":None,"nodes":0}
    info=engine.analyse(b,chess.engine.Limit(depth=DEPTH),game=object(),info=chess.engine.INFO_ALL)
    require(info.get("depth",0)>=DEPTH and info.get("nodes",0)>0 and info.get("score") is not None,"incomplete judge")
    require(info.get("pv") and info["pv"][0] in b.legal_moves,"illegal or absent PV")
    score=info["score"].pov(color)
    bound=bool(info.get("lowerbound") or info.get("upperbound"))
    return {"kind":"BOUND" if bound else "MATE" if score.is_mate() else "CP",
            "cp":score.score() if not bound else None,"mate":score.mate(),
            "depth":info["depth"],"nodes":info["nodes"],"pv_uci":[m.uci() for m in info["pv"]]}

def costs(rows,name):
    if not rows:raise ValueError("R74_EMPTY_SUPPORT")
    eligible=[r for r in rows if r["goals"] is not None]
    all_finite=len(eligible)==len(rows) and all(r[name]["kind"]=="CP" and type(r[name]["cp"]) is int for r in rows)
    out={}
    for g in GOALS:
        support=[r for r in eligible if g in r["goals"]]
        # Terminal paths have undefined goal status, so they cannot certify impossibility.
        if not support:
            out[g]={"status":"IMPOSSIBLE" if len(eligible)==len(rows) else "UNDEFINED_TERMINAL","cost":None,"support":0}
        elif not all_finite:
            out[g]={"status":"UNDEFINED_VALUE","cost":None,"support":len(support)}
        else:
            best=max(r[name]["cp"] for r in rows)
            constrained=max(r[name]["cp"] for r in support)
            out[g]={"status":"FINITE","cost":best-constrained,"support":len(support),
                    "unconstrained_best":best,"constrained_best":constrained,
                    "best_actions":[r["uci"] for r in rows if r[name]["cp"]==best],
                    "goal_best_actions":[r["uci"] for r in support if r[name]["cp"]==constrained]}
    return out

def agreement(a,b):
    if a["status"]!="FINITE" or b["status"]!="FINITE":return None
    return {str(t): (a["cost"]<=t)==(b["cost"]<=t) for t in (0,20,50,100)}

def run(candidate,reference,sf,eth,out):
    require(sha(candidate)==LOCK and sha(reference)==REF and sha(sf)==BINARY,"input SHA")
    cases={r["game_sha256"]:r for r in json.loads(Path(candidate).read_text())["screenings"] if r["admitted"]}
    prefixes=json.loads(Path(reference).read_text())["raw_prefixes"]
    require(len(cases)==7 and len(prefixes)==28,"source support")
    # Freeze the first ranked second reply per prefix, never inspect goal labels for selection.
    chosen=[(p,p["ranked"][0]) for p in prefixes]
    records=[]
    with chess.engine.SimpleEngine.popen_uci(str(Path(sf).resolve()),timeout=120) as a, chess.engine.SimpleEngine.popen_uci(str(Path(eth).resolve()),timeout=120) as e:
        require("stockfish" in a.id["name"].lower() and "ethereal" in e.id["name"].lower(),"judge identity")
        a.configure({"Threads":1,"Hash":16,"Use NNUE":False})
        e.configure({k:v for k,v in {"Threads":1,"Hash":16}.items() if k in e.options})
        ids={"sf":a.id,"eth":e.id}
        for p,v in chosen:
            root=board_from(cases[p["case"]]);color=root.turn
            q=after(after(root,p["root"]),p["first"])
            base=measures(q,color)
            require(base==p["baseline"],"baseline drift")
            s=after(after(q,p["first_own"]),v)
            legal=sorted(m.uci() for m in s.legal_moves) if not s.is_game_over(claim_draw=False) else []
            if not legal:
                records.append({"case":p["case"],"root":p["root"],"first":p["first"],"second":v,"status":"TERMINAL_PREFIX","rows":[]});continue
            rows=[]
            for u in legal:
                end=after(s,u)
                goals=None if end.is_game_over(claim_draw=False) else observed_goals(base,measures(end,color))
                rows.append({"uci":u,"goals":goals,"sf":evaluate(a,end,color),"eth":evaluate(e,end,color)})
            c={name:costs(rows,name) for name in ("sf","eth")}
            rec={"case":p["case"],"root":p["root"],"first":p["first"],"second":v,"status":"OBSERVED","fen":s.fen(en_passant="fen"),"rows":rows,"costs":c,
                 "agreement":{g:agreement(c["sf"][g],c["eth"][g]) for g in GOALS}}
            records.append(rec)
            print("R74_PREFIX",p["case"][:12],p["root"],p["first"],v,len(rows),json.dumps({g:[c[n][g]["cost"] for n in ("sf","eth")] for g in GOALS}),flush=True)
    finite=[(r,g) for r in records if r["status"]=="OBSERVED" for g in GOALS if r["agreement"][g] is not None]
    summary={"prefixes":len(records),"legal_final_moves":sum(len(r["rows"]) for r in records),
             "native_queries":sum(x[n]["kind"]!="TERMINAL" for r in records for x in r["rows"] for n in ("sf","eth")),
             "nodes":{n:sum(x[n]["nodes"] for r in records for x in r["rows"]) for n in ("sf","eth")},
             "finite_both":len(finite),"goal_status":{n:dict(collections.Counter(r["costs"][n][g]["status"] for r in records if r["status"]=="OBSERVED" for g in GOALS)) for n in ("sf","eth")},
             "threshold_agreement":{str(t):sum(r["agreement"][g][str(t)] for r,g in finite) for t in (0,20,50,100)},
             "median_cost":{n:statistics.median([r["costs"][n][g]["cost"] for r,g in finite]) if finite else None for n in ("sf","eth")},
             "by_goal":{g:{"finite":sum(gg==g for _,gg in finite),"agreement_20":sum(r["agreement"][gg]["20"] for r,gg in finite if gg==g)} for g in GOALS}}
    result={"scope":"exposed development pilot; fixed first-ranked second replies, all own final moves; finite child depth6; independent codebase not independent ground truth","input_sha":REF,"engine_sha":{"sf":sha(sf),"eth":sha(eth)},"engine_ids":ids,"summary":summary,"records":records}
    dest=Path(out);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print("R74_FINAL",json.dumps(summary,sort_keys=True),sha(dest),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("candidate","reference","sf","eth","out"):p.add_argument(k)
    a=p.parse_args();run(a.candidate,a.reference,a.sf,a.eth,a.out)
