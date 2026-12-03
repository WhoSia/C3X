"""R77 exposed diagnostic: distinguish a legal material threat from a good opponent reply."""
import argparse,hashlib,json,collections
from pathlib import Path
import chess,chess.engine
from c3x_034_r72_candidate_admission import BINARY,board_from
from c3x_034_r75_frontier_experiment import LOCK
from c3x_034_r74_goal_value import evaluate
from c3x_candidate_hypotheses import after,liability
R76="f8dce7025db2042ca205db081237c8b580a376c38e7a2a35d1a5e85bc8cf6086"

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(c,m):
    if not c:raise ValueError(m)
def rank(rows,u,judge,opponent):
    if not rows or any(r[judge]["kind"]!="CP" for r in rows):return None
    v=next(r[judge]["cp"] for r in rows if r["uci"]==u)
    return 1+sum(r[judge]["cp"]<v if opponent else r[judge]["cp"]>v for r in rows)

def run(candidate,r76,sf,eth,out):
    require(sha(candidate)==LOCK and sha(r76)==R76 and sha(sf)==BINARY,"input SHA")
    src={r["game_sha256"]:r for r in json.loads(Path(candidate).read_text())["screenings"]}
    raw=json.loads(Path(r76).read_text())["rows"]
    selected=[r for r in raw if r["direction"] not in (None,0)]
    require(len(selected)==4,"fixed exposed stratum")
    results=[];calls=collections.Counter();nodes=collections.Counter()
    with chess.engine.SimpleEngine.popen_uci(str(Path(sf).resolve()),timeout=120) as a,chess.engine.SimpleEngine.popen_uci(str(Path(eth).resolve()),timeout=120) as e:
        require("stockfish" in a.id["name"].lower() and "ethereal" in e.id["name"].lower(),"engine identity")
        a.configure({"Threads":1,"Hash":16,"Use NNUE":False})
        e.configure({k:v for k,v in {"Threads":1,"Hash":16}.items() if k in e.options})
        def all_children(b,color):
            rs=[]
            for m in sorted(b.legal_moves,key=lambda x:x.uci()) if not b.is_game_over(claim_draw=False) else ():
                q=after(b,m);r={"uci":m.uci(),"san":b.san(m)}
                for name,engine in (("sf",a),("eth",e)):
                    v=evaluate(engine,q,color);r[name]=v;calls[name]+=v["kind"]!="TERMINAL";nodes[name]+=v["nodes"]
                rs.append(r)
            return rs
        for r in selected:
            b=board_from(src[r["case"]]);color=b.turn;roots=[]
            for i,u in enumerate(r["pair"]):
                m=chess.Move.from_uci(u);p=after(b,m);liab=liability(b,m)
                require(liab["loss_cp"]==r["values"][i],"liability drift")
                replies=all_children(p,color);witnesses=[]
                for x in liab["rows"]:
                    if not liab["loss_cp"] or x["residual_loss_cp"]!=liab["loss_cp"]:continue
                    v=x["reply"]["uci"];q=after(p,chess.Move.from_uci(v));own=all_children(q,color)
                    material=[m["uci"] for m in x["own_moves"] if m["balance_cp"]==x["best_balance_cp"]]
                    require(set(m["uci"] for m in own)==set(m["uci"] for m in x["own_moves"]),"own support")
                    facts={"reply":x["reply"],"loss_cp":x["residual_loss_cp"],"reply_rank":{n:rank(replies,v,n,True) for n in ("sf","eth")},
                           "material_best":material,"own_rows":own,"judges":{}}
                    for n in ("sf","eth"):
                        if not own or any(y[n]["kind"]!="CP" for y in own):facts["judges"][n]=None;continue
                        best=max(y[n]["cp"] for y in own)
                        constrained=max(y[n]["cp"] for y in own if y["uci"] in material)
                        facts["judges"][n]={"value_best":[y["uci"] for y in own if y[n]["cp"]==best],
                                           "cost_of_material_maximizing":best-constrained}
                    witnesses.append(facts)
                roots.append({"uci":u,"reply_rows":replies,"witnesses":witnesses})
            record={"case":r["case"],"stable":r["stable"],"san":r["san"],"roots":roots}
            results.append(record)
            print("R77_CASE",r["case"][:12],r["san"],json.dumps([{"reply":w["reply"],"rank":w["reply_rank"],"judges":w["judges"]} for t in roots for w in t["witnesses"]]),flush=True)
    ws=[w for r in results for t in r["roots"] for w in t["witnesses"]]
    report={"scope":"four exposed non-tie R76 cases, full legal opponent responses and own actions after all maximizing material-loss witnesses; no fresh validation",
            "candidate_sha":LOCK,"r76_sha":R76,"engine_sha":{"sf":sha(sf),"eth":sha(eth)},"cases":len(results),
            "witnesses":len(ws),"queries":dict(calls),"nodes":dict(nodes),
            "top3":{n:sum(w["reply_rank"][n] is not None and w["reply_rank"][n]<=3 for w in ws) for n in ("sf","eth")},
            "undefined":{n:sum(w["reply_rank"][n] is None for w in ws) for n in ("sf","eth")},"records":results}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print("R77_FINAL",json.dumps({k:v for k,v in report.items() if k!="records"},sort_keys=True),sha(p),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("candidate","r76","sf","eth","out"):p.add_argument(k)
    x=p.parse_args();run(x.candidate,x.r76,x.sf,x.eth,x.out)
