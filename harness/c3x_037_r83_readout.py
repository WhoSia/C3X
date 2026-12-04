"""R83B actual final-affine isolated basis probes; exposed R82B readout replay."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from c3x_037_r81_activation import parse
from c3x_029_p34_r3_direct_nnue_classical_eval_trace import trace

NATIVE="edaccdc8e2fe132a5a5c1e8890f2383d3f7c72db0df8530c3cd59734851cc51b"
CANDIDATE="e4349e3a9bcc43ff87d64869fc50839086d14399eb621cf746e4248cf69d8685"
MODEL="bbcd1c680d66ca7f871c52594b18f081c0b6aa614ae6ff8be8994268b6b42b7f"

def require(cond,msg):
    if not cond:raise ValueError(msg)
def load(path,expected):
    raw=Path(path).read_bytes()
    require(hashlib.sha256(raw).hexdigest()==expected,"input SHA")
    return json.loads(raw)
def parse_readout(raw):
    rows=[s.split() for s in raw.splitlines() if s.startswith("C3X_READOUT ")]
    require(len(rows)==1 and len(rows[0])==35 and rows[0][1]=="33","basis schema")
    bias,*w=map(int,rows[0][2:])
    require(len(w)==32 and all(-128<=v<=127 for v in w),"weight range")
    return bias,w
def project(group,records,bucket,w):
    x=[];y=[]
    for case in group["test_cases"]:
        r=records[case]
        a,b=[c["activation"] for c in r["children"]]
        require(r["split"]=="test" and a["meta"][0]==b["meta"][0]==bucket,"dictionary identity")
        x.append(np.asarray(a["ac1"],dtype=np.int64)-b["ac1"])
        y.append(a["scalar"][0]-b["scalar"][0])
    x=np.stack(x);y=np.asarray(y);w=np.asarray(w)
    require(np.array_equal(x@w,y),"pair projection exact")
    result={"n":len(y),"zero_mae_raw":float(np.mean(abs(y))),"methods":{}}
    for name,m in group["methods"].items():
        d=np.asarray(m["atoms"]);c=np.asarray(m["test_coefficients"])
        require(d.shape[1]==32 and c.shape==(len(x),len(d)),"dictionary shape")
        require(np.all(np.count_nonzero(abs(c)>1e-10,axis=1)<=group["budget"]),"sparsity")
        est=c@d;pred=est@w
        result["methods"][name]={"activation_relative_squared_error":float(np.sum((x-est)**2)/np.sum(x*x)),
              "fc2_mae_raw":float(np.mean(abs(pred-y))),
              "fc2_relative_squared_error":float(np.sum((pred-y)**2)/np.sum(y*y)) if np.any(y) else None,
              "fc2_direction_agreement":float(np.mean(np.sign(pred)==np.sign(y)))}
    return result
def run(native,candidate,model,binary,out):
    data=load(native,NATIVE);cand=load(candidate,CANDIDATE);m=load(model,MODEL)
    require(data["candidate_sha"]==CANDIDATE and m["native_sha"]==NATIVE,"lineage")
    records={r["case"]:r for r in data["records"]};sources={r["game_sha256"]:r for r in cand["rows"]}
    require(len(records)==len(sources)==384 and set(records)==set(sources),"source identity")
    by_bucket={k:[] for k in range(8)}
    for case,r in records.items():
        source=sources[case]
        require(source["pair"]==r["pair"],"pair identity")
        for c in r["children"]:
            if c["activation"] is not None:
                by_bucket[c["activation"]["meta"][0]].append((case,c))
    results={}
    for bucket,rows in by_bucket.items():
        require(len(rows)>=2,"bucket missing")
        observed=[]
        for case,c in rows[:2]:
            t,raw=trace(binary,sources[case]["moves_before_uci"]+[c["uci"]])
            require(t==c["trace"] and parse(raw)==c["activation"],"passive parity")
            observed.append(parse_readout(raw))
        require(observed[0]==observed[1],"basis repeat")
        bias,w=observed[0]
        for _,c in rows:
            a=c["activation"]
            require(bias+sum(x*v for x,v in zip(a["ac1"],w,strict=True))==a["scalar"][0],"fc2 parity")
            require(a["scalar"][0]+a["scalar"][1]==a["scalar"][2],"skip parity")
        g={"bias":bias,"weights":w,"native_probe_count":2,"archived_children_exact":len(rows)}
        key=f"ac1:bucket{bucket}"
        if key in m["groups"]:g["dictionary_projection"]=project(m["groups"][key],records,bucket,w)
        results[str(bucket)]=g
    require(sum(g["archived_children_exact"] for g in results.values())==706,"coverage")
    report={"schema":"c3x-r83b-native-affine-probe-v1","native_sha":NATIVE,"candidate_sha":CANDIDATE,
            "model_sha":MODEL,"probe_binary_sha":hashlib.sha256(Path(binary).read_bytes()).hexdigest(),
            "scope":"isolated native affine layer function, not an intervention on actual search or semantic discovery",
            "groups":results}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n")
    print("R83B_RESULT",hashlib.sha256(p.read_bytes()).hexdigest(),json.dumps({k:{x:v for x,v in g.items() if x!="weights"} for k,g in results.items()}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("native","candidate","model","binary","out"):p.add_argument(k)
    a=p.parse_args();run(a.native,a.candidate,a.model,a.binary,a.out)
