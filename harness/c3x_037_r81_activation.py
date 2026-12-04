"""R81 exact native transformed/hidden features, read-only, exposed development."""
import argparse,collections,hashlib,json
from pathlib import Path
import chess
from c3x_034_r72_candidate_admission import board_from,require
from c3x_029_p34_r3_direct_nnue_classical_eval_trace import trace
from c3x_candidate_hypotheses import after
LOCK="2b57ce63b742c0bc30ebee455a93cc4427fb334f6fbcfa8de2fee04affccf0c9"
R80="0a978f11c86b31d591e96f3bceb47932f64ba62f8b64dd77dff1a6c45f3df135"
DIMS={"meta":3,"transform":1536,"fc0":16,"mixed0":30,"fc1":32,"ac1":32,"scalar":3}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def parse(raw):
    rows={}
    for line in raw.splitlines():
        if not line.startswith("C3X_ACT "):continue
        _,name,n,*xs=line.split()
        require(name in DIMS and name not in rows and int(n)==DIMS[name] and len(xs)==int(n),"activation schema")
        rows[name]=[int(x) for x in xs]
    require(set(rows)==set(DIMS),"activation missing")
    require(all(0<=x<=126 for x in rows["transform"]) and all(0<=x<=127 for x in rows["ac1"]),"activation range")
    require(rows["scalar"][0]+rows["scalar"][1]==rows["scalar"][2],"output identity")
    return rows
def run(candidate,r80,binary,out):
    require(sha(candidate)==LOCK and sha(r80)==R80,"input hash")
    rows=json.loads(Path(candidate).read_text())["rows"]
    old={r["case"]:r for r in json.loads(Path(r80).read_text())["records"]}
    require(len(rows)==len(old)==64,"source scope")
    result=[];checks=0;repeat=0;missing=0
    for r in rows:
        b=board_from(r);prior=old[r["game_sha256"]];children=[]
        for i,u in enumerate(r["pair"]):
            p=after(b,chess.Move.from_uci(u));hist=r["moves_before_uci"]+[u]
            t,raw=trace(binary,hist)
            require(t==prior["children"][i]["trace"],"passive static parity")
            checks+=1
            if t["status"]=="IN_CHECK_EVAL_NOT_AVAILABLE":
                require("C3X_ACT " not in raw,"unexpected in-check activation");a=None;missing+=1
            else:
                require(t["status"]=="DIRECT_STATIC_TRACE_OK","static status")
                a=parse(raw)
                require(a["meta"][0]==(len(p.piece_map())-1)//4 and a["meta"][2]==(0 if p.turn else 1),"bucket/turn identity")
                if repeat<8:
                    t2,raw2=trace(binary,hist);require(t2==t and parse(raw2)==a,"activation repeat");repeat+=1
            children.append({"uci":u,"trace":t,"activation":a,"raw_sha":hashlib.sha256(raw.encode()).hexdigest()})
        result.append({"case":r["game_sha256"],"family":r["family"],"pair":r["pair"],"stable":r["stable"],"children":children})
    eligible=[r for r in result if all(x["activation"] is not None for x in r["children"])]
    # Bucket-specific units are NOT interchangeable; only compare like bucket for hidden layers.
    same_bucket=[r for r in eligible if r["children"][0]["activation"]["meta"][0]==r["children"][1]["activation"]["meta"][0]]
    changes={}
    for name in ("transform","fc0","mixed0","fc1","ac1"):
        subset=eligible if name=="transform" else same_bucket
        counts=collections.Counter()
        for r in subset:
            a,b=[v["activation"][name] for v in r["children"]]
            for i,(x,y) in enumerate(zip(a,b,strict=True)):
                if x!=y:counts[i]+=1
        changes[name]={"pairs":len(subset),"changed_channels":len(counts),"changed_in_at_least_two":sum(v>=2 for v in counts.values()),
                       "median_changed_per_pair":sorted(sum(x!=y for x,y in zip(*[v["activation"][name] for v in r["children"]],strict=True)) for r in subset)[len(subset)//2] if subset else None}
    report={"scope":"actual SF16 trace-only activation readout; exposed R79/R80; no discovered concept or causal attribution",
      "source_sha":LOCK,"prior_r80_sha":R80,"patched_binary_sha":sha(binary),"static_parity":checks,"repeat_parity":repeat,
      "in_check_missing":missing,"eligible_pairs":len(eligible),"same_bucket_pairs":len(same_bucket),"layer_census":changes,"records":result}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print("R81_FINAL",json.dumps({k:v for k,v in report.items() if k!="records"},sort_keys=True),sha(p),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("candidate","r80","binary","out"):p.add_argument(k)
    a=p.parse_args();run(a.candidate,a.r80,a.binary,a.out)
