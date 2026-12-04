"""R83A: exposed diagnostic at the actual native NNUE final affine layer."""
import argparse,hashlib,json,os,subprocess
from pathlib import Path
import numpy as np
from c3x_037_r81_activation import parse
from c3x_029_p34_r3_direct_nnue_classical_eval_trace import parse_trace
from c3x_037_r82a_dictionary import require

LOCKS=("e4349e3a9bcc43ff87d64869fc50839086d14399eb621cf746e4248cf69d8685",
       "edaccdc8e2fe132a5a5c1e8890f2383d3f7c72db0df8530c3cd59734851cc51b",
       "bbcd1c680d66ca7f871c52594b18f081c0b6aa614ae6ff8be8994268b6b42b7f")
def sha(raw):return hashlib.sha256(raw).hexdigest()
def frozen(path,digest):
    raw=Path(path).read_bytes();require(sha(raw)==digest,"frozen SHA");return json.loads(raw)

def native(binary,history,vector=None):
    env=os.environ.copy();env.pop("C3X_R83_AC1",None)
    if vector is not None:env["C3X_R83_AC1"]=" ".join(str(int(x)) for x in vector)
    text=("uci\nsetoption name Threads value 1\nsetoption name Hash value 16\n"
          "setoption name Use NNUE value true\nucinewgame\nisready\nposition startpos moves "
          +" ".join(history)+"\neval\nquit\n")
    r=subprocess.run([binary],input=text,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                     env=env,timeout=90,check=True)
    require("uciok" in r.stdout and "readyok" in r.stdout,"handshake")
    require(parse_trace(r.stdout)["status"]=="DIRECT_STATIC_TRACE_OK","trace missing")
    return parse(r.stdout),sha(r.stdout.encode())

def control(a,delta,case):
    rng=np.random.default_rng(int(sha(("R83A|"+case).encode())[:16],16))
    for _ in range(256):
        d=rng.permutation(delta)
        v=a+d
        if not np.array_equal(d,delta) and np.all((v>=0)&(v<=127)):
            require(np.sum(d*d)==np.sum(delta*delta) and np.sum(abs(d))==np.sum(abs(delta)),"matched norm")
            return v
    return None

def read_treatment(binary,history,baseline,v):
    result,digest=native(binary,history,v)
    for k in ("meta","transform","fc0","mixed0","fc1"):
        require(result[k]==baseline[k],"upstream changed:"+k)
    require(result["ac1"]==list(map(int,v)),"effective vector")
    require(result["scalar"][1]==baseline["scalar"][1],"skip changed")
    require(result["scalar"][0]+result["scalar"][1]==result["scalar"][2],"scalar sum")
    return {"ac1":result["ac1"],"scalar":result["scalar"],"delta":result["scalar"][2]-baseline["scalar"][2],
            "raw_sha":digest}

def run(candidate,activation,dictionary,binary,out):
    c,n,d=[frozen(p,h) for p,h in zip((candidate,activation,dictionary),LOCKS,strict=True)]
    require(n["candidate_sha"]==LOCKS[0] and d["native_sha"]==LOCKS[1],"lineage")
    candidates={r["game_sha256"]:r for r in c["rows"]};records={r["case"]:r for r in n["records"]}
    output=[]
    for bucket in (5,7):
        m=d["groups"]["ac1:bucket"+str(bucket)]
        learned=m["methods"]["LEARNED"];atoms=np.asarray(learned["atoms"]);coefs=np.asarray(learned["train_coefficients"])
        order=sorted(range(len(m["train_cases"])),key=lambda i:sha(("R83A|"+m["train_cases"][i]).encode()))[:12]
        for i in order:
            case=m["train_cases"][i];r=records[case];src=candidates[case]
            require(r["split"]=="train" and src["pair"]==r["pair"],"pair/split")
            a,b=[v["activation"] for v in r["children"]]
            require(a["meta"][0]==b["meta"][0]==bucket,"bucket")
            av,bv=np.array(a["ac1"],dtype=int),np.array(b["ac1"],dtype=int)
            history=src["moves_before_uci"]+[r["pair"][0]]
            baseline,raw_sha=native(binary,history);require(baseline==a,"baseline native parity")
            sham=read_treatment(binary,history,baseline,av);require(sham["delta"]==0,"sham parity")
            k=int(np.argmax(abs(coefs[i])));alpha=float(coefs[i,k]);unclipped=np.rint(av-alpha*atoms[k]).astype(int)
            removed=np.clip(unclipped,0,127);delta=removed-av
            row={"case":case,"bucket":bucket,"pair":r["pair"],"atom":k,"alpha":alpha,
                 "baseline_scalar":a["scalar"],"baseline_ac1":av.tolist(),"baseline_raw_sha":raw_sha,"sham":sham,
                 "clipped_coordinates":int(np.sum(removed!=unclipped)),"realized_l2_sq":int(delta@delta),
                 "realized_l1":int(np.sum(abs(delta))),"full_pair_replacement":read_treatment(binary,history,baseline,bv)}
            if not np.any(delta):
                row["status"]="HOLD_ZERO_DELTA"
            else:
                row["status"]="TREATED";row["removed"]=read_treatment(binary,history,baseline,removed)
                match=control(av,delta,case)
                row["matched_control"]=None if match is None else read_treatment(binary,history,baseline,match)
            output.append(row)
    treated=[r for r in output if r["status"]=="TREATED"];matched=[r for r in treated if r["matched_control"] is not None]
    report={"schema":"c3x-r83a-static-intervention-v1","scope":"exposed train cases, raw affine+skip output only",
            "input_shas":list(LOCKS),"binary_sha":sha(Path(binary).read_bytes()),
            "cases":len(output),"treated":len(treated),"matched":len(matched),
            "nonzero_effect":sum(r["removed"]["delta"]!=0 for r in treated),
            "larger_abs_than_control":sum(abs(r["removed"]["delta"])>abs(r["matched_control"]["delta"]) for r in matched),
            "equal_abs_to_control":sum(abs(r["removed"]["delta"])==abs(r["matched_control"]["delta"]) for r in matched),
            "records":output}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n")
    print("R83A_FINAL",json.dumps({k:v for k,v in report.items() if k!="records"},sort_keys=True),"SHA",sha(p.read_bytes()),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("candidate","activation","dictionary","binary","out"):p.add_argument(k)
    a=p.parse_args();run(a.candidate,a.activation,a.dictionary,a.binary,a.out)
