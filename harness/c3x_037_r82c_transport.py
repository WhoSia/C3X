"""External evaluation only: use saved R82B dictionaries and predictors, no fitting."""
import argparse,collections,math
from pathlib import Path
import numpy as np
from c3x_037_r83_readout import load,require,MODEL
from c3x_037_r82c_native import SOURCE,sha,write
from c3x_037_r82a_dictionary import extract,omp,assess
from c3x_037_r82b_model import behavior,prediction_metrics

def interval(j):
    if j["kind"]=="CP":return float(j["cp"]),float(j["cp"])
    if j["kind"]!="BOUND" or j.get("reported_cp") is None:return None
    v=float(j["reported_cp"])
    if j["bound"]=="lower":return v,math.inf
    if j["bound"]=="upper":return -math.inf,v
    return None
def delta_interval(a,b):
    a,b=interval(a),interval(b)
    return (a[0]-b[1],a[1]-b[0]) if a is not None and b is not None else None
def distance(x,bounds):
    lo,hi=bounds
    return max(lo-x,x-hi,0.)
def encode(v):
    return [float(x) if math.isfinite(x) else None for x in v]
def static_gap(r,key):
    a,b=r["children"]
    if any(c["trace"]["status"]!="DIRECT_STATIC_TRACE_OK" for c in (a,b)):return None
    return 100*(1 if r["mover_white"] else -1)*(a["trace"][key]-b["trace"][key])
def base_features(r,s):
    a,b=r["children"]
    d8=s["d8"]
    if any(v["cp"] is None or v["bound"]!="none" for v in d8):return None
    classic=static_gap(r,"classical_white_pawns")
    if classic is None:return None
    return np.r_[np.asarray(a["rule_features"])-b["rule_features"],classic,d8[0]["cp"]-d8[1]["cp"]]
def predict(group,base,codes):
    features={"RULE_CLASSICAL_SCREEN":base}
    for name,c in codes.items():
        features[name]=c
        features[name+"_PLUS_BASE"]=np.r_[base,c]
    pred={"ZERO":0.,"SCREEN_GAP":float(base[-1])}
    for name,v in group.get("prediction",{}).get("models",{}).items():
        x=features[name];rms=np.asarray(v["rms"]);coef=np.asarray(v["coef"])
        require(x.shape==rms.shape==coef.shape and np.all(rms>0),"frozen predictor shape")
        pred[name]=float(x/rms@coef)
    return pred
def summarize(rows):
    names=sorted(set.intersection(*(set(r["predictions"]) for r in rows))) if rows else []
    exact=[r for r in rows if r["target_cp"] is not None]
    censored=[r for r in rows if r["target_cp"] is None and r["interval"] is not None and r["interval"]!=[None,None]]
    vacuous=sum(r["target_cp"] is None and r["interval"]==[None,None] for r in rows)
    out={}
    for name in names:
        if exact:
            y=np.asarray([r["target_cp"] for r in exact]);p=np.asarray([r["predictions"][name] for r in exact])
            err=collections.defaultdict(list)
            for r,e in zip(exact,abs(y-p),strict=True):err[r["group"]].append(float(e))
            met=prediction_metrics(y,p);met["groups"]=len(err);met["group_equal_mae_cp"]=float(np.mean([np.mean(e) for e in err.values()]))
        else:met=None
        ds=[distance(r["predictions"][name],tuple(-math.inf if i==0 and v is None else math.inf if v is None else v for i,v in enumerate(r["interval"]))) for r in censored]
        out[name]={"exact":met,"censored_n":len(ds),"censored_mean_min_distance_cp":float(np.mean(ds)) if ds else None,
                   "censored_outside_count":sum(d>0 for d in ds)}
    return {"n":len(rows),"exact_n":len(exact),"censored_n":len(censored),"vacuous_interval_n":vacuous,"unusable_n":len(rows)-len(exact)-len(censored)-vacuous,"methods":out}
READOUT_SHA="43582b845acedc5aa0b316433464e1bb610b5ff1f4e8c3f0a9fd940998f4e887"
def run(source,candidate,native,model,readout,expected_native,out):
    s=load(source,SOURCE);c=load(candidate,sha(candidate));n=load(native,expected_native);m=load(model,MODEL);native_readout=load(readout,READOUT_SHA)
    require(native_readout["model_sha"]==MODEL,"readout model lineage")
    require(s["status"]=="FROZEN" and s["engine_queries"]==0 and n["source_sha"]==c["source_sha"]==SOURCE and n["candidate_sha"]==sha(candidate),"lineage")
    require(n.get("judge_measurement","").startswith("last score message"),"stale bound protocol")
    require(n["schema"]=="c3x-r82c-native-activation-v1" and len(s["positions"])==len(c["rows"])==len(n["records"])==192,"external scope")
    old_cases={k for g in m["groups"].values() for field in ("train_cases","test_cases") for k in g[field]}
    records={};screens={}
    for a,b,r in zip(s["positions"],c["rows"],n["records"],strict=True):
        require(a["game_sha256"]==b["game_sha256"]==r["case"] and r["case"] not in records and r["case"] not in old_cases,"external identity")
        require(a["group"]==b["group"]==r["family"] and a["split"]==b["split"]==r["split"]=="external_test" and not r["mover_white"] and b["pair"]==r["pair"],"scope")
        records[r["case"]]=r;screens[r["case"]]=b
    groups,missing,cross=extract(n["records"]);reports={};behavior_rows=[]
    for key,g in sorted(m["groups"].items()):
        rows=groups.get(key,[])
        if not rows:reports[key]={"status":"HOLD_NO_EXTERNAL_SUPPORT"};continue
        x=np.stack([r[2] for r in rows]);ids=[r[0] for r in rows];families=[r[1] for r in rows]
        codes={};methods={}
        for name,method in g["methods"].items():
            atoms=np.asarray(method["atoms"]);require(atoms.shape[1]==x.shape[1] and np.allclose(np.linalg.norm(atoms,axis=1),1),"frozen atoms")
            z=omp(x,atoms,g["budget"]);codes[name]=z
            met=assess(x,ids,atoms,g["budget"])
            met["distinct_group_support"]=[len({f for f,k in zip(families,z[:,j],strict=True) if abs(k)>1e-10}) for j in range(z.shape[1])]
            methods[name]=met
        reports[key]={"status":"EXTERNAL_DIAGNOSTIC","n":len(rows),"groups":len(set(families)),"methods":methods}
        if key.startswith("ac1:bucket"):
            bucket=key.split("bucket")[1];w=np.asarray(native_readout["groups"][bucket]["weights"])
            y=np.asarray([records[case]["children"][0]["activation"]["scalar"][0]-records[case]["children"][1]["activation"]["scalar"][0] for case in ids])
            require(np.array_equal(x@w,y),"external raw output parity")
            projection={"zero_mae_raw":float(np.mean(abs(y))),"methods":{}}
            for name,z in codes.items():
                pred=z@np.asarray(g["methods"][name]["atoms"])@w
                projection["methods"][name]={"mae_raw":float(np.mean(abs(y-pred))),"direction_agreement":float(np.mean(np.sign(y)==np.sign(pred)))}
            reports[key]["raw_output_projection"]=projection
        if key!="transform":continue
        require("prediction" in g,"frozen prediction missing")
        for i,(case,family,_) in enumerate(rows):
            r=records[case];base=base_features(r,screens[case])
            if base is None:continue
            a,b=[v["judge"] for v in r["children"]];bounds=delta_interval(a,b)
            target=a["cp"]-b["cp"] if a["kind"]==b["kind"]=="CP" else None
            old=behavior(r,screens[case])
            require((old is None)==(target is None) and (old is None or (np.array_equal(base,old[0]) and target==old[1])),"R82B behavior contract")
            pred=predict(g,base,{name:z[i] for name,z in codes.items()})
            pred["RAW_NNUE_STATIC"]=static_gap(r,"nnue_white_pawns");pred["FINAL_STATIC"]=static_gap(r,"final_white_pawns")
            require(all(v is not None and math.isfinite(v) for v in pred.values()),"prediction finite")
            behavior_rows.append({"case":case,"group":family,"stable":r["stable"],"target_cp":target,"legacy_exact":a.get("legacy_kind")==b.get("legacy_kind")=="CP","interval":encode(bounds) if bounds is not None else None,"predictions":pred})
    result={"schema":"c3x-r82c-external-transport-v1","source_sha":SOURCE,"native_sha":expected_native,"model_sha":MODEL,"readout_sha":READOUT_SHA,"fit_calls":0,
            "root_pairs":192,"missing_activation_pairs":missing,"cross_bucket_pairs":cross,
            "judge_kind":dict(collections.Counter(v["judge"]["kind"] for r in records.values() for v in r["children"])),
            "judge_legacy_kind":dict(collections.Counter(v["judge"].get("legacy_kind",v["judge"]["kind"]) for r in records.values() for v in r["children"])),
            "judge_kind_changes":sum(v["judge"].get("legacy_kind",v["judge"]["kind"])!=v["judge"]["kind"] for r in records.values() for v in r["children"]),
            "groups":reports,"behavior":summarize(behavior_rows),"legacy_exact_behavior":summarize([r for r in behavior_rows if r["legacy_exact"] and r["target_cp"] is not None]),"stable_behavior":summarize([r for r in behavior_rows if r["stable"]]),"behavior_rows":behavior_rows}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True);digest=write(p,result)
    print("R82C_TRANSPORT",digest,__import__("json").dumps({k:v for k,v in result.items() if k!="behavior_rows"},sort_keys=True),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("source","candidate","native","model","readout","expected_native","out"):p.add_argument(k)
    a=p.parse_args();run(a.source,a.candidate,a.native,a.model,a.readout,a.expected_native,a.out)
