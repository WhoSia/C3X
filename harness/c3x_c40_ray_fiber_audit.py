"""Frozen diagnostic: does a more detailed ray representation explain raw NNUE contrasts?

Historical R82B/C candidate locks are bound byte-for-byte to actual native
activation receipts. Train on R82B train families only, use the existing test
and external families unchanged. No learned concept or causal claim.
"""
import argparse,collections,hashlib,json,statistics,zipfile
from pathlib import Path
import chess
import numpy as np
from c3x_nnue_readout_sanity import NATIVE_ZIP,READOUT_ZIP,load
from c3x_ray_fibers import ray_fibers

EXTERNAL="bdeaa14c37b9a1ea5f825843c2f1f18890ceebe4d8b26c22d1cd24005bd024a8"
MIN_TRAIN=16
MIN_SUPPORT=4
MIN_FAMILIES=3
ALPHA=10.

def extract(path,sha,tag,weights,*,feature_fn=None,include_vectors=False):
    feature_fn=features if feature_fn is None else feature_fn
    native=load(path,sha,tag+"_ACTIVATIONS.json")
    with zipfile.ZipFile(path) as z:
        raw=z.read(tag+"_CANDIDATE_LOCK.json")
    if hashlib.sha256(raw).hexdigest()!=native["candidate_sha"]:raise ValueError("RAY_LOCK_ID")
    lock=json.loads(raw)
    if len(lock["rows"])!=len(native["records"]):raise ValueError("RAY_LOCK_COUNT")
    rows=[];counts=collections.Counter();fibers=collections.defaultdict(set);contexts=collections.defaultdict(set)
    for r,n in zip(lock["rows"],native["records"],strict=True):
        if r["game_sha256"]!=n["case"] or r["group"]!=n["family"] or r["split"]!=n["split"] or r["pair"]!=n["pair"] or [c["uci"] for c in n["children"]]!=r["pair"]:
            raise ValueError("RAY_JOIN")
        board=chess.Board(r["initial_fen"])
        for u in r["moves_before_uci"]:
            m=chess.Move.from_uci(u)
            if board.is_game_over(claim_draw=False) or m not in board.legal_moves:raise ValueError("RAY_ILLEGAL_PREFIX")
            board.push(m)
        if board.fen()!=r["root_fen"] or board.turn!=n["mover_white"] or board.legal_moves.count()!=r["legal_count"]:raise ValueError("RAY_HISTORY")
        data=[]
        for c in n["children"]:
            b=board.copy(stack=True)
            m=chess.Move.from_uci(c["uci"])
            if m not in b.legal_moves:raise ValueError("RAY_ILLEGAL_CANDIDATE")
            b.push(m)
            ray=ray_fibers(b);feat=feature_fn(ray,b.turn)
            counts["children"]+=1;counts["rays"]+=len(ray)
            for x in ray:
                for h in x["geometry"]["labels"]:
                    fibers[h].add(x["shape_id"]);contexts[h].add(x["context_id"])
                    counts[h]+=1
            a=c.get("activation")
            if a is None:counts["missing_children"]+=1;continue
            bucket=a["meta"][0];w=weights[str(bucket)]
            if sum(x*y for x,y in zip(w["weights"],a["ac1"],strict=True))+w["bias"]!=a["scalar"][0]:raise ValueError("RAY_AFFINE")
            if a["meta"][2]!=int(not b.turn) or bucket!=(len(b.piece_map())-1)//4:raise ValueError("RAY_ACT_SCOPE")
            counts["readout_children"]+=1
            data.append((bucket,feat,c["rule_features"],a["scalar"][0],a["scalar"][2],a["ac1"]))
        if len(data)!=2:counts["missing_pairs"]+=1;continue
        a,b=data
        if a[0]!=b[0]:counts["cross_bucket"]+=1;continue
        fs={k:a[1].get(k,0)-b[1].get(k,0) for k in a[1].keys()|b[1].keys()}
        row={"case":n["case"],"family":n["family"],"split":n["split"],"bucket":a[0],
                     "features":{k:v for k,v in fs.items() if v},"base":[x-y for x,y in zip(a[2],b[2],strict=True)],
                     "target":{"fc2":b[3]-a[3],"positional":b[4]-a[4]}}
        if include_vectors:row["activation_delta"]=[y-x for x,y in zip(a[5],b[5],strict=True)]
        rows.append(row)
        counts["pairs"]+=1
    return rows,{"counts":dict(counts),"shapes":{k:len(v) for k,v in sorted(fibers.items())},
                 "contexts":{k:len(v) for k,v in sorted(contexts.items())}}

def features(ray,turn):
    out=collections.Counter()
    for x in ray:
        g=x["geometry"];p=x["legal"]
        # Side-to-move in child is the opponent of the root player.
        role="opponent_attacks" if chess.Piece.from_symbol(x["pieces"][0]).color==turn else "mover_attacks"
        for h in g["labels"]:
            key=role+"|"+h
            out["H|"+key]+=1
            out["G|"+key+"|"+x["shape_id"]]+=1
            # Factorized context, not a combinatorial ID memorizer.
            for k,v in (("pinner_pinned",g["pinner_pinned"]),("front_pinned",g["front_pinned"]),("rear_pinned",g["rear_pinned"]),
                        ("front_defenders",min(g["attack_defense"][1][1],2)),("rear_defenders",min(g["attack_defense"][2][1],2)),
                        ("front_legal",None if p is None else min(len(p["front_legal"]),2)),
                        ("front_pseudo",None if p is None else min(len(p["front_pseudo"]),2)),
                        ("rear_legal_capture",None if p is None else bool(p["counts"].get("REAR_CAPTURE_LEGAL"))),
                        ("attacker_removable",None if p is None else bool(p["counts"].get("ATTACKER_REMOVED")))):
                out["C|"+key+"|"+k+"|"+str(v)]+=1
    return out

def matrix(rows,keys,base=True):
    return np.asarray([(r["base"] if base else [])+[r["features"].get(k,0) for k in keys] for r in rows],dtype=float)

def fit(train,keys,target):
    x=matrix(train,keys);y=np.asarray([r["target"][target] for r in train],dtype=float)
    scale=np.sqrt(np.mean(x*x,axis=0));scale=np.where(scale>0,scale,1.)
    z=x/scale
    return np.linalg.solve(z.T@z+ALPHA*np.eye(z.shape[1]),z.T@y)/scale

def metrics(rows,model,target):
    if not rows:return None
    by=collections.defaultdict(list);sign=0
    for r in rows:
        p=r["pred"][target][model];y=r["target"][target];by[r["family"]].append(abs(p-y))
        sign+=int(np.sign(p)==np.sign(y))
    return {"n":len(rows),"families":len(by),"mae":statistics.mean(e for v in by.values() for e in v),
            "family_equal_mae":statistics.mean(statistics.mean(v) for v in by.values()),"sign_agreement":sign}

def evaluate(rows):
    train=[r for r in rows if r["split"]=="train"]
    test=[r for r in rows if r["split"]!="train"]
    if {r["family"] for r in train}&{r["family"] for r in test}:raise ValueError("RAY_FAMILY_OVERLAP")
    fits={};results=[];holds=[]
    for bucket in range(8):
        tr=[r for r in train if r["bucket"]==bucket];te=[r for r in test if r["bucket"]==bucket]
        if len(tr)<MIN_TRAIN:holds.append({"bucket":bucket,"train":len(tr),"test":len(te)});continue
        counts=collections.Counter(k for r in tr for k in r["features"])
        fam=collections.defaultdict(set)
        for r in tr:
            for k in r["features"]:fam[k].add(r["family"])
        keys=sorted(k for k,v in counts.items() if v>=MIN_SUPPORT and len(fam[k])>=MIN_FAMILIES)
        models={"base6":[],"base6_H":[k for k in keys if k.startswith("H|")],
                "base6_HG":[k for k in keys if k.startswith(("H|","G|"))],
                "base6_HGC":keys}
        fitted={target:{m:fit(tr,ks,target) for m,ks in models.items()} for target in ("fc2","positional")}
        fits[str(bucket)]={"train":len(tr),"test":len(te),"features":{m:len(ks) for m,ks in models.items()}}
        for r in te:
            pred={target:{"zero":0.,**{m:float(matrix([r],ks)[0]@fitted[target][m]) for m,ks in models.items()}} for target in fitted}
            results.append({**r,"pred":pred})
    summary={}
    for split in ("test","external_test"):
        rs=[r for r in results if r["split"]==split]
        summary[split]={target:{m:metrics(rs,m,target) for m in ("zero","base6","base6_H","base6_HG","base6_HGC")} for target in ("fc2","positional")}
    return {"summary":summary,"fits":fits,"holds":holds,"records":results}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("native","external","readout","output"):p.add_argument("--"+k,required=True)
    a=p.parse_args()
    weights=load(a.readout,READOUT_ZIP,"R83B_READOUT.json")["groups"]
    b,bc=extract(a.native,NATIVE_ZIP,"R82B",weights);c,cc=extract(a.external,EXTERNAL,"R82C",weights)
    if {r["case"] for r in b}&{r["case"] for r in c}:raise ValueError("RAY_CASE_OVERLAP")
    result=evaluate(b+c);result["census"]={"internal":bc,"external":cc}
    result["scope"]="exposed historical archives; raw fc2/positional contrast prediction; no causal semantics, new corpus or engine search"
    Path(a.output).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print("RAY_FIBER_AUDIT",json.dumps({k:v for k,v in result.items() if k!="records"}),flush=True)
