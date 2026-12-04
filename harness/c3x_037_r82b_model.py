"""R82B persisted contrast dictionaries and frozen held-out search prediction.

Separate reconstruction, behavioral prediction and causal interpretation.
Native activation/candidate/source bytes must be explicitly locked.
"""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
from sklearn.decomposition import PCA, DictionaryLearning
from sklearn.linear_model import Ridge
from c3x_037_r82a_dictionary import extract, normalize_atoms, omp, assess, require
from c3x_037_r82b_native import SOURCE

SEED=82038
WIDTH=16
BUDGET=4
ALPHA=.1
ITERATIONS=300

def sha(raw):return hashlib.sha256(raw).hexdigest()
def write(path,obj):
    path.write_text(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n")
    return sha(path.read_bytes())

def fit_atoms(x):
    a=np.concatenate((x,-x))
    rank=int(np.linalg.matrix_rank(a))
    width=min(WIDTH,rank)
    if width<2:return None
    scale=float(np.sqrt(np.mean(a*a)))
    model=DictionaryLearning(n_components=width,alpha=ALPHA,max_iter=ITERATIONS,
                             fit_algorithm="cd",random_state=SEED,n_jobs=1)
    learned=model.fit(a/scale).components_
    pca=PCA(n_components=width,svd_solver="full").fit(a).components_
    random=np.linalg.qr(np.random.default_rng(SEED).normal(size=(x.shape[1],width)))[0].T
    methods={}
    for name,atoms in (("PCA",pca),("RANDOM_ORTHOGONAL",random),("LEARNED",learned)):
        if np.all(np.linalg.norm(atoms,axis=1)>1e-12):methods[name]=normalize_atoms(atoms)
    return {"rank":rank,"width":width,"budget":min(BUDGET,width),"scale":scale,
            "iterations":int(model.n_iter_),"methods":methods}

def prediction_fit(x,y):
    """Train-only RMS and sign-symmetric ridge; no test-based hyperparameters."""
    scale=np.sqrt(np.mean(x*x,axis=0));scale[scale<1e-12]=1
    model=Ridge(alpha=10.0,fit_intercept=False).fit(np.concatenate((x,-x))/scale,np.concatenate((y,-y)))
    return scale,model.coef_

def prediction_metrics(actual,pred):
    error=actual-pred
    return {"n":len(actual),"mae_cp":float(np.mean(np.abs(error))),
            "rmse_cp":float(np.sqrt(np.mean(error*error))),
            "direction_agreement":float(np.mean(np.sign(actual)==np.sign(pred))),
            "actual_ties":int(np.sum(actual==0)),"predicted_ties":int(np.sum(pred==0))}

def behavior(r,screen):
    a,b=r["children"]
    if a["judge"]["kind"]!="CP" or b["judge"]["kind"]!="CP":return None
    if any(v["trace"]["status"]!="DIRECT_STATIC_TRACE_OK" for v in (a,b)):return None
    d8=screen["d8"]
    if any(v["cp"] is None or v["bound"]!="none" for v in d8):return None
    sign=1 if r["mover_white"] else -1
    classic=100*sign*(a["trace"]["classical_white_pawns"]-b["trace"]["classical_white_pawns"])
    rules=np.asarray(a["rule_features"],dtype=float)-np.asarray(b["rule_features"],dtype=float)
    base=np.r_[rules,classic,d8[0]["cp"]-d8[1]["cp"]]
    target=a["judge"]["cp"]-b["judge"]["cp"]
    return base,float(target)

def fit_group(rows,split,labels):
    tr=[r for r in rows if split[r[0]]=="train"];te=[r for r in rows if split[r[0]]=="test"]
    base={"train_pairs":len(tr),"test_pairs":len(te),"train_groups":len({r[1] for r in tr}),"test_groups":len({r[1] for r in te})}
    if len(tr)<32 or len(te)<8 or base["train_groups"]<6 or base["test_groups"]<3:return {**base,"status":"HOLD_SUPPORT"},None
    x=np.stack([r[2] for r in tr]);y=np.stack([r[2] for r in te])
    fitted=fit_atoms(x)
    if fitted is None:return {**base,"status":"HOLD_RANK"},None
    budget=fitted["budget"];atoms=fitted.pop("methods")
    model={**fitted,"train_cases":[r[0] for r in tr],"test_cases":[r[0] for r in te],"methods":{}}
    report={**base,"status":"FITTED","rank":fitted["rank"],"width":fitted["width"],"budget":budget,
            "iterations":fitted["iterations"],"methods":{},"behavior":{}}
    codes={}
    for name in ("PCA","RANDOM_ORTHOGONAL","LEARNED"):
        if name not in atoms:report["methods"][name]={"status":"HOLD_ZERO_ATOM"};continue
        d=atoms[name];cx=omp(x,d,budget);cy=omp(y,d,budget)
        model["methods"][name]={"atoms":d.tolist(),"train_coefficients":cx.tolist(),"test_coefficients":cy.tolist()}
        codes[name]=(cx,cy)
        report["methods"][name]=assess(y,[r[0] for r in te],d,budget)
    tr_i=[i for i,r in enumerate(tr) if labels.get(r[0]) is not None]
    te_i=[i for i,r in enumerate(te) if labels.get(r[0]) is not None]
    report["behavior_support"]={"train":len(tr_i),"test":len(te_i)}
    if len(tr_i)<24 or len(te_i)<6:return report,model
    bx=np.stack([labels[tr[i][0]][0] for i in tr_i]);by=np.stack([labels[te[i][0]][0] for i in te_i])
    tx=np.asarray([labels[tr[i][0]][1] for i in tr_i]);ty=np.asarray([labels[te[i][0]][1] for i in te_i])
    features={"RULE_CLASSICAL_SCREEN":(bx,by)}
    for name,(cx,cy) in codes.items():
        features[name]=(cx[tr_i],cy[te_i])
        features[name+"_PLUS_BASE"]=(np.c_[bx,cx[tr_i]],np.c_[by,cy[te_i]])
    report["behavior"]["ZERO"]=prediction_metrics(ty,np.zeros_like(ty))
    report["behavior"]["SCREEN_GAP"]=prediction_metrics(ty,by[:,-1])
    model["prediction"]={"train_cases":[tr[i][0] for i in tr_i],"test_cases":[te[i][0] for i in te_i],
                         "test_actual_cp":ty.tolist(),"models":{}}
    for name,(fx,fy) in features.items():
        scale,coef=prediction_fit(fx,tx);pred=fy/scale@coef
        report["behavior"][name]=prediction_metrics(ty,pred)
        model["prediction"]["models"][name]={"rms":scale.tolist(),"coef":coef.tolist(),"test_predicted_cp":pred.tolist()}
    return report,model

def run(source,candidate,native,expected_native,out):
    sb,cb,nb=[Path(p).read_bytes() for p in (source,candidate,native)]
    require(sha(sb)==SOURCE and sha(nb)==expected_native,"source/native SHA")
    s,c,n=map(json.loads,(sb,cb,nb))
    require(c["source_sha"]==SOURCE and n["source_sha"]==SOURCE and n["candidate_sha"]==sha(cb),"lineage")
    require(n["schema"]=="c3x-r82b-native-activation-v1" and len(s["positions"])==len(c["rows"])==len(n["records"])==384,"scope")
    split={};labels={}
    for a,b,r in zip(s["positions"],c["rows"],n["records"],strict=True):
        require(a["game_sha256"]==b["game_sha256"]==r["case"] and r["case"] not in split,"identity")
        require(a["split"]==b["split"]==r["split"] and a["group"]==b["group"]==r["family"] and b["pair"]==r["pair"],"partition/pair")
        require(a["group"] in s["groups"][a["split"]],"source group")
        split[r["case"]]=r["split"];labels[r["case"]]=behavior(r,b)
    require(not set(s["groups"]["train"])&set(s["groups"]["test"]),"split leakage")
    groups,missing,cross=extract(n["records"])
    reports={};models={}
    for k,rows in sorted(groups.items()):
        reports[k],m=fit_group(rows,split,labels)
        if m is not None:models[k]=m
    p=Path(out);p.mkdir(parents=True,exist_ok=True)
    model_sha=write(p/"R82B_DICTIONARIES.json",{"schema":"c3x-r82b-dictionaries-v1","native_sha":expected_native,
        "source_sha":SOURCE,"candidate_sha":sha(cb),"seed":SEED,"groups":models})
    result={"schema":"c3x-r82b-analysis-v1","scope":"source-locked proxy groups; prediction of same-engine finite search not causal",
            "source_sha":SOURCE,"native_sha":expected_native,"dictionary_sha":model_sha,
            "missing_pairs":missing,"cross_bucket_pairs":cross,"groups":reports}
    digest=write(p/"R82B_ANALYSIS.json",result)
    print("R82B_ANALYSIS",digest,"model",model_sha,"groups",len(groups),"fitted",len(models),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("source","candidate","native","expected_native","out"):p.add_argument(k)
    a=p.parse_args();run(a.source,a.candidate,a.native,a.expected_native,a.out)
