"""R73 exposed development benchmark: deadline-limited reply probes.

Archive is an adjudication reference only, never a method input. All methods
pay for their own rank query. Native calls are atomic: late results discarded,
overshoot recorded. No hard realtime claim.
"""
import argparse,hashlib,json,random,statistics
from pathlib import Path
from time import perf_counter
import chess,chess.engine
from c3x_034_r72_candidate_admission import BINARY,board_from
from c3x_034_r72_b1_pilot import LOCK,after
from c3x_goal_certificate import GOALS,construct,verify,measures,observed_goals
from c3x_recursive_strategy import opponent_ranked,player_best
from r71_shared_portfolio import require,certified

REF="81f506090fedec334a119226129e155b823cb76656a3ec45a283e80af86c396c"
METHODS=("engine","proof","hybrid")
BUDGETS=(0.025,0.1,0.25)
REPEATS=3

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def trial(e,root,trace,budget,method):
    t0=perf_counter();deadline=t0+budget
    seen=set();proven=set();checks=[];certs=[];calls=0;nodes=0;examined=0;verified=0
    p=root.copy(stack=True)
    for u in trace:p=after(p,u)
    base=measures(after(after(root,trace[0]),trace[1]),root.turn)
    keys=sorted(m.uci() for m in p.legal_moves)
    rank=opponent_ranked(p,e,min(8,len(keys)),8);calls+=1;nodes+=max(x["nodes"] for x in rank)
    order=[x["action_uci"] for x in rank];order+=sorted(set(keys)-set(order))
    def probe(u):
        nonlocal calls,nodes
        q=after(p,u);info=player_best(q,e,8);goals=None
        if info is not None:
            calls+=1;nodes+=info["nodes"]
            end=after(q,info["action_uci"])
            if not end.is_game_over(claim_draw=False):goals=observed_goals(base,measures(end,root.turn))
        if perf_counter()<=deadline:
            checks.append({"reply":u,"own":info["action_uci"] if info else None,"goals":goals})
            if goals is not None:seen.update(set(GOALS)-set(goals))
    def proof(u):
        nonlocal examined,verified
        r=construct(root,trace+[u]);examined+=r["examined"]
        c=r["certificate"]
        if c is not None:
            verify(root,c);verified+=c["legal_count"]
            if perf_counter()<=deadline:
                certs.append({"reply":u,"goals":c["goals"],"legal_count":c["legal_count"]})
                proven.update(c["goals"])
    for i,u in enumerate(order):
        if perf_counter()>=deadline or len(seen|proven)==len(GOALS):break
        if method=="engine" or method=="hybrid" and i<2:probe(u)
        else:
            proof(u)
            if method=="hybrid" and perf_counter()<deadline and len(seen|proven)<len(GOALS):probe(u)
    elapsed=perf_counter()-t0
    return {"method":method,"budget_seconds":budget,"elapsed_seconds":elapsed,"overshoot_seconds":max(0,elapsed-budget),
            "queries":calls,"nodes":nodes,"geometry_moves":examined,"verification_moves":verified,
            "checks":checks,"certificates":certs,"observed":sorted(seen),"proven":sorted(proven),"detected":sorted(seen|proven)}

def evaluate(p,r):
    rows=p["rows"];caps=p["capacities"]
    for q in r["checks"]:
        a=rows[q["reply"]]
        require(q["own"]==a["own"] and q["goals"]==a["goals"],"reference policy drift")
    for c in r["certificates"]:
        require(all(certified(caps[c["reply"]],g) for g in c["goals"]),"proof/reference mismatch")
    targets={g for g in GOALS if any(x["goals"] is not None and g not in x["goals"] for x in rows.values())}
    cert_targets={g for g in targets if any(certified(c,g) for c in caps.values())}
    require(set(r["detected"])<=targets,"false refutation")
    return {**r,"certificate_n":len(cert_targets),"noncertificate_n":len(targets-cert_targets),
            "certificate_hits":len(set(r["detected"])&cert_targets),"noncertificate_hits":len(set(r["detected"])&(targets-cert_targets)),
            "observed_hits":len(r["observed"]),"proof_hits":len(r["proven"])}

def summarize(records):
    out={}
    for budget in BUDGETS:
        out[str(budget)]={}
        for method in METHODS:
            xs=[r for r in records if r["budget_seconds"]==budget and r["method"]==method]
            require(len(xs)==28*REPEATS,"trial count")
            d={k:sum(r[k] for r in xs) for k in ("certificate_n","noncertificate_n","certificate_hits","noncertificate_hits","observed_hits","proof_hits","queries","nodes","geometry_moves","verification_moves")}
            d.update(trials=len(xs),median_elapsed_ms=1000*statistics.median(r["elapsed_seconds"] for r in xs),
                     total_elapsed_seconds=sum(r["elapsed_seconds"] for r in xs),
                     overshoot_trials=sum(r["overshoot_seconds"]>0 for r in xs),max_overshoot_ms=1000*max(r["overshoot_seconds"] for r in xs))
            out[str(budget)][method]=d
    return out

def run(candidate,ref,binary,out):
    require(sha(candidate)==LOCK and sha(ref)==REF and sha(binary)==BINARY,"input SHA mismatch")
    cases={r["game_sha256"]:r for r in json.loads(Path(candidate).read_text())["screenings"] if r["admitted"]}
    ps=json.loads(Path(ref).read_text())["raw_prefixes"];require(len(ps)==28 and len(cases)==7,"frozen support")
    records=[]
    with chess.engine.SimpleEngine.popen_uci(str(Path(binary).resolve()),timeout=120) as e:
        e.configure({"Threads":1,"Hash":16,"Use NNUE":False})
        for p in ps:
            root=board_from(cases[p["case"]]);trace=[p["root"],p["first"],p["first_own"]]
            b=root.copy(stack=True)
            for u in trace:b=after(b,u)
            require(sorted(m.uci() for m in b.legal_moves)==p["legal"] and measures(after(after(root,trace[0]),trace[1]),root.turn)==p["baseline"],"prefix support")
            for repeat in range(REPEATS):
                jobs=[(m,t) for m in METHODS for t in BUDGETS]
                random.Random(p["case"]+"|"+str(trace)+"|"+str(repeat)).shuffle(jobs)
                # No archive capacities or outcomes are passed into trial.
                for method,t in jobs:
                    r=trial(e,root,trace,t,method)
                    records.append({"case":p["case"],"trace":trace,"repeat":repeat,**evaluate(p,r)})
            print("R73_PREFIX",p["case"][:12],trace,len(records),flush=True)
    result={"scope":"exposed R72 development timing; repeated trials not independent games; reference d8 policy, not value truth","reference_sha":REF,"budgets":BUDGETS,"repeats":REPEATS,"summary":summarize(records),"records":records}
    path=Path(out);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print("R73_FINAL",json.dumps(result["summary"],sort_keys=True),sha(path),flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser()
    for k in ("candidate","ref","binary","out"):a.add_argument(k)
    x=a.parse_args();run(x.candidate,x.ref,x.binary,x.out)
