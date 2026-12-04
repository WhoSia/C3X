"""R85 finite full-reply value comparison for R84 reconvergent/asymmetric roots."""
import argparse,collections,math
from pathlib import Path
import chess,chess.engine
from c3x_037_r83_readout import load,require
from c3x_037_r82c_native import SOURCE,sha,write,score_receipt
from c3x_037_r82c_transport import interval,encode
from c3x_034_r72_candidate_admission import board_from
from c3x_037_r84_move_order import contrast
CANDIDATE="d2d934d0dacdfe221e5cbf6b972bfa25b24f7145fbb45520bd7a75aeef67ee97"
R84="717c9b665f1831f6c7550623b82c626119fef58068ebd6575b6196879d6a5190"
NODES=5000
def probe(e,b,color):
    if b.is_game_over(claim_draw=False):return {"kind":"TERMINAL","cp":None,"nodes":0,"result":b.result(claim_draw=False)}
    last=None
    with e.analysis(b,chess.engine.Limit(nodes=NODES),game=object(),info=chess.engine.INFO_ALL) as stream:
        for info in stream:
            if "score" in info:last=dict(info)
        stream.wait();total=stream.info.get("nodes",0)
    require(last is not None and last.get("pv") and last["pv"][0] in b.legal_moves,"last score")
    return {**score_receipt(last,color),"actual_nodes":total}
def minima(rows):
    bounds=[interval(r["score"]) for r in rows]
    if not bounds or any(b is None for b in bounds):return None
    return min(b[0] for b in bounds),min(b[1] for b in bounds)
def sub(a,b):
    if a is None or b is None:return None
    return a[0]-b[1],a[1]-b[0]
def exact(a):return a is not None and math.isfinite(a[0]) and a[0]==a[1]
def show(a):return encode(a) if a is not None else None
def metrics(branches,common):
    c=[minima([r for r in b if r["reply"] in common]) for b in branches]
    f=[minima(b) for b in branches]
    penalty=[sub(x,y) for x,y in zip(c,f,strict=True)]
    penalty=[(max(0.,p[0]),max(0.,p[1])) if p is not None else None for p in penalty]
    cg,fg=sub(*c),sub(*f)
    return {"common_min":[show(x) for x in c],"full_min":[show(x) for x in f],
            "penalty":[show(x) for x in penalty],"common_gap":show(cg),"full_gap":show(fg),
            "exact_common_gap":cg[0] if exact(cg) else None,"exact_full_gap":fg[0] if exact(fg) else None,
            "exact_penalties":[p[0] if exact(p) else None for p in penalty]}
def run(source,candidate,r84,engine,out):
    s=load(source,SOURCE);c=load(candidate,CANDIDATE);d=load(r84,R84)
    require(d["candidate_sha"]==CANDIDATE and d["source_sha"]==SOURCE and c["source_sha"]==SOURCE,"lineage")
    require(sha(engine)=="6458324545ef0f43b5a74de75c980e08413251247bba500d9befac113a43f325","exact engine")
    cases=[r for r in d["records"] if r["stable"] and r["contrast"]["reconvergence_count"] and (r["contrast"]["only_a"] or r["contrast"]["only_b"])]
    require(len(cases)==13,"fixed subset")
    src={r["game_sha256"]:r for r in s["positions"]};cand={r["game_sha256"]:r for r in c["rows"]};records=[]
    with chess.engine.SimpleEngine.popen_uci(str(Path(engine).resolve()),timeout=120) as e:
        e.configure({"Threads":1,"Hash":16,"Use NNUE":True})
        for r in cases:
            case=r["case"];b=board_from(src[case]);pair=cand[case]["pair"];g=contrast(b,pair)
            require(g==r["contrast"],"legal census replay")
            common={x["reply"] for x in g["common"]};branches=[]
            for u in pair:
                p=b.copy(stack=True);p.push_uci(u);rows=[]
                for v in sorted(m.uci() for m in p.legal_moves):
                    q=p.copy(stack=True);q.push_uci(v)
                    rows.append({"reply":v,"score":probe(e,q,b.turn)})
                branches.append(rows)
            require([len(x) for x in branches]==g["reply_counts"],"full reply coverage")
            records.append({"case":case,"pair":pair,"branches":branches,"metrics":metrics(branches,common)})
            print("R85_CASE",case[:12],records[-1]["metrics"],flush=True)
    scores=[r["score"] for case in records for branch in case["branches"] for r in branch]
    counts=collections.Counter(v["kind"] for v in scores)
    result={"schema":"c3x-r85-reply-cost-v1","source_sha":SOURCE,"candidate_sha":CANDIDATE,"r84_sha":R84,"requested_nodes":NODES,
            "pairs":len(records),"replies":len(scores),"queries":sum(v["kind"]!="TERMINAL" for v in scores),
            "nodes":sum(v.get("actual_nodes",v["nodes"]) for v in scores),"score_kinds":dict(counts),
            "exact_both_gaps":sum(r["metrics"]["exact_common_gap"] is not None and r["metrics"]["exact_full_gap"] is not None for r in records),
            "exact_penalties":sum(p is not None for r in records for p in r["metrics"]["exact_penalties"]),
            "positive_exact_penalties":sum(p is not None and p>0 for r in records for p in r["metrics"]["exact_penalties"]),"records":records}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True);digest=write(p,result)
    print("R85_RESULT",digest,__import__("json").dumps({k:v for k,v in result.items() if k!="records"}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("source","candidate","r84","engine","out"):p.add_argument(k)
    a=p.parse_args();run(a.source,a.candidate,a.r84,a.engine,a.out)
