"""Post-disclosure refinement: factor shape, test reverse neural projection.

R82B/C remain exposed diagnostic archives, not a new confirmation. The
readout-null component is a linear-algebraic decomposition, not a physical
NNUE intervention. Fit all vocabularies and coefficients on train only.
"""
import argparse,collections,json,statistics
from pathlib import Path
import chess
import numpy as np
from c3x_nnue_readout_sanity import NATIVE_ZIP,READOUT_ZIP,load
from c3x_c40_ray_fiber_audit import extract,features,evaluate,EXTERNAL,MIN_TRAIN,MIN_SUPPORT,MIN_FAMILIES,ALPHA

def factored(ray,turn):
    out=features(ray,turn)
    # Replace the original hash-only shape tokens with compositional terms.
    out=collections.Counter({k:v for k,v in out.items() if not k.startswith("G|")})
    for x in ray:
        g=x["geometry"]
        role="opponent_attacks" if chess.Piece.from_symbol(x["pieces"][0]).color==turn else "mover_attacks"
        a,f,r=g["types"]
        for h in g["labels"]:
            prefix="G|"+role+"|"+h+"|"
            for k,v in (("attacker",a),("front",f),("rear",r),("axis",g["axis"]),
                        ("front_distance",g["distances"][0]),("rear_distance",g["distances"][1]),
                        ("type_triple",str(g["types"])),("axis_front",str((g["axis"],f)))):
                out[prefix+k+"|"+str(v)]+=1
    return out

def readout_null(d,w,raw):
    d=np.asarray(d,dtype=float);w=np.asarray(w,dtype=float)
    if d.shape!=(32,) or w.shape!=(32,) or float(w@d)!=raw:raise ValueError("NULL_READOUT_ID")
    norm=float(w@w)
    if norm<=0:raise ValueError("NULL_ZERO_WEIGHTS")
    residual=d-w*(raw/norm)
    if abs(float(w@residual))>1e-8:raise ValueError("NULL_PARITY")
    return residual.tolist()

def reverse_matrix(rows,method,weights):
    out=[]
    for r in rows:
        x=list(r["base"]);raw=r["target"]["fc2"]
        if method!="rule":x.append(raw)
        if method=="rule_raw_null":x.extend(readout_null(r["activation_delta"],weights,raw))
        out.append(x)
    return np.asarray(out,dtype=float)

def reverse_fit(x,y):
    scale=np.sqrt(np.mean(x*x,axis=0));scale=np.where(scale>0,scale,1.)
    z=x/scale
    return np.linalg.solve(z.T@z+ALPHA*np.eye(z.shape[1]),z.T@y)/scale[:,None]

def reverse(rows,groups):
    output=[];support={};methods=("rule","rule_raw","rule_raw_null")
    for bucket in range(8):
        tr=[r for r in rows if r["bucket"]==bucket and r["split"]=="train"]
        te=[r for r in rows if r["bucket"]==bucket and r["split"]!="train"]
        if len(tr)<MIN_TRAIN:continue
        counts=collections.Counter(k for r in tr for k in r["features"] if k.startswith(("H|","G|")))
        fam=collections.defaultdict(set)
        for r in tr:
            for k in r["features"]:fam[k].add(r["family"])
        keys=sorted(k for k,v in counts.items() if v>=MIN_SUPPORT and len(fam[k])>=MIN_FAMILIES)
        if not keys:continue
        support[str(bucket)]={"targets":len(keys),"train":len(tr),"test":len(te)}
        y=np.asarray([[r["features"].get(k,0) for k in keys] for r in tr],dtype=float)
        w=groups[str(bucket)]["weights"]
        preds={m:reverse_matrix(te,m,w)@reverse_fit(reverse_matrix(tr,m,w),y) for m in methods}
        for i,r in enumerate(te):
            for j,k in enumerate(keys):
                output.append({"case":r["case"],"family":r["family"],"split":r["split"],"bucket":bucket,
                               "feature":k,"actual":r["features"].get(k,0),
                               "pred":{"zero":0.,**{m:float(preds[m][i,j]) for m in methods}}})
    summary={}
    for split in ("test","external_test"):
        summary[split]={}
        for prefix in ("H|","G|"):
            rs=[r for r in output if r["split"]==split and r["feature"].startswith(prefix)]
            active=[r for r in rs if r["actual"]!=0]
            if not rs:continue
            summary[split][prefix]={"rows":len(rs),"nonzero":len(active),"roots":len({r["case"] for r in rs}),
                "methods":{m:{"mae":statistics.mean(abs(r["pred"][m]-r["actual"]) for r in rs),
                              "nonzero_mae":statistics.mean(abs(r["pred"][m]-r["actual"]) for r in active) if active else None,
                              "nonzero_sign_correct":sum(int(np.sign(r["pred"][m])==np.sign(r["actual"])) for r in active)}
                           for m in ("zero",*methods)}}
    return {"summary":summary,"support":support,"records":output}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("native","external","readout","output"):p.add_argument("--"+k,required=True)
    a=p.parse_args()
    weights=load(a.readout,READOUT_ZIP,"R83B_READOUT.json")["groups"]
    b,bc=extract(a.native,NATIVE_ZIP,"R82B",weights,feature_fn=factored,include_vectors=True)
    c,cc=extract(a.external,EXTERNAL,"R82C",weights,feature_fn=factored,include_vectors=True)
    rows=b+c
    f=evaluate(rows);rev=reverse(rows,weights)
    result={"forward":f,"reverse":rev,"census":{"internal":bc,"external":cc},
            "scope":"post-disclosure factorized shape and readout-null decoding; exposed archives, no native intervention or semantic causal claim"}
    Path(a.output).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print("RAY_BIDIRECTIONAL",json.dumps({"forward":{k:v for k,v in f.items() if k!="records"},
           "reverse":{k:v for k,v in rev.items() if k!="records"}}),flush=True)
