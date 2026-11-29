#!/usr/bin/env python3
"""R61: held-response prediction of finite-depth plan cost, one exposed board."""
import argparse,hashlib,json
from pathlib import Path
import chess,chess.engine
from c3x_030_r37_third_move_referee import FEN,CANDIDATES,BERSERK_NET_SHA,BERSERK_SOURCE_SHA,prepare

SF="78cae269c73eb080c8a508e839dcde15ce48888b3fc4317fa3311de49e5ee7bb"
NET="5af11540bbfefcb54e38c5dd000cab4b469dfa7599a1d55be5d2722c20a8929b"
FEATURES=("geometry","pv_nonmembership","shallow_gap")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def write(path,data):
    path.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    return sha(path)
def plan(board):
    legal=sorted(m.uci() for m in board.legal_moves);admit=[]
    for u in legal:
        child=board.copy(stack=True);child.push_uci(u)
        if child.piece_at(chess.E5)==chess.Piece(chess.PAWN,chess.WHITE) and len(child.attackers(chess.WHITE,chess.E5))>=2:
            admit.append(u)
    return legal,admit
def leaf(row):
    b=chess.Board(FEN);b.push_uci(row["root"]);b.push_uci(row["reply"]);return b
def freeze():
    original=prepare();common=set(original[0]["legal_replies"])
    require(len(common)==45 and all(set(c["legal_replies"])==common for c in original),"common reply support")
    ranked=sorted(common,key=lambda u:(hashlib.sha256(("C3X-R61-v1|"+u).encode()).hexdigest(),u))
    rows=[]
    for i,reply in enumerate(ranked[:12]):
        for root in CANDIDATES:
            row={"root":root,"reply":reply,"split":"calibration" if i<6 else "held"}
            b=leaf(row);legal,admit=plan(b)
            row.update(legal=legal,admit=admit,status="terminal" if b.is_game_over(claim_draw=False) else "empty" if not admit else "universal" if admit==legal else "selective")
            rows.append(row)
    return rows
def score(engine,row,depth,restricted):
    b=leaf(row);moves=[b.parse_uci(u) for u in row["admit"]] if restricted else None
    info=engine.analyse(b,chess.engine.Limit(depth=depth),game=object(),root_moves=moves,info=chess.engine.INFO_ALL)
    pv=[m.uci() for m in info.get("pv",[])]
    for m in pv:
        require(chess.Move.from_uci(m) in b.legal_moves,"illegal native PV");b.push_uci(m)
    require(pv and pv[0] in (row["admit"] if restricted else row["legal"]),"root membership mismatch")
    sc=info.get("score")
    cp=sc.pov(chess.WHITE).score(mate_score=None) if sc else None
    nodes=info.get("nodes")
    require(type(nodes) is int and nodes>0,"nodes missing")
    return {"depth":info.get("depth"),"nodes":nodes,"pv":pv,"cp":cp,"bound":bool(info.get("lowerbound") or info.get("upperbound")),
            "valid":type(cp) is int and info.get("depth",-1)>=depth and not(info.get("lowerbound") or info.get("upperbound"))}
def gap(o,p):return o["cp"]-p["cp"] if o["valid"] and p["valid"] else None
def label(g):
    if all(v is not None and v>20 for v in g):return 1
    if all(v is not None and 0<=v<=20 for v in g):return 0
    return None
def configure(engine,stock,net):
    opts={"Threads":1,"Hash":16}
    if stock:opts.update({"Use NNUE":False,"EvalFile":str(net.resolve())})
    engine.configure(opts)
def predict_features(engine,row):
    if row["status"]!="selective":return
    o=score(engine,row,6,False);p=score(engine,row,6,True)
    row["shallow"]={"open":o,"restricted":p}
    row["features"]={"geometry":1-len(row["admit"])/len(row["legal"]),
                     "pv_nonmembership":int(o["pv"][0] not in row["admit"]) if o["valid"] else None,
                     "shallow_gap":gap(o,p)}
def adjudicate(engine,row):
    if row["status"]!="selective":return
    row["judge"]={}
    for d in (10,12):
        o=score(engine,row,d,False);p=score(engine,row,d,True)
        row["judge"][str(d)]={"open":o,"restricted":p,"gap":gap(o,p)}
    row["label"]=label([r["gap"] for r in row["judge"].values()])
def fit(rows,feature):
    pairs=[(r["features"][feature],r["label"]) for r in rows if r.get("label") is not None and r.get("features",{}).get(feature) is not None]
    if {y for _,y in pairs}!={0,1}:return None
    vals=sorted({x for x,_ in pairs})
    thresholds=[vals[0]-1]+[(a+b)/2 for a,b in zip(vals,vals[1:])]+[vals[-1]+1]
    return min(thresholds,key=lambda t:(-sum(int(x>=t)==y for x,y in pairs),t))
def predict(row,thresholds,majority):
    if row["status"]!="selective":return {}
    result={"majority":majority}
    for feature,t in thresholds.items():
        x=row["features"][feature]
        result[feature]=None if x is None or t is None else int(x>=t)
    return result
def metrics(rows):
    result={}
    for k in ("majority",)+FEATURES:
        evaluated=[(r["predictions"].get(k),r.get("label")) for r in rows if r["status"]=="selective"]
        valid=[(p,y) for p,y in evaluated if p is not None and y is not None]
        result[k]={"selective_rows":len(evaluated),"resolved":sum(y is not None for _,y in evaluated),
                   "compared":len(valid),"correct":sum(p==y for p,y in valid),
                   "confusion":{str(y)+str(p):sum(a==p and b==y for a,b in valid) for y in (0,1) for p in (0,1)}}
    return result
def main():
    p=argparse.ArgumentParser()
    for k in ("stock","net","judge","judge_net","out"):p.add_argument(k,type=Path)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    for f,h in ((a.stock,SF),(a.net,NET),(a.judge_net,BERSERK_NET_SHA)):require(sha(f)==h,"identity drift "+f.name)
    rows=freeze();freeze_sha=write(a.out/"R61_SUPPORT.json",rows)
    print("R61_SUPPORT",freeze_sha,flush=True)
    cal=[r for r in rows if r["split"]=="calibration"];held=[r for r in rows if r["split"]=="held"]
    with chess.engine.SimpleEngine.popen_uci(str(a.stock.resolve()),cwd=a.net.parent,timeout=180) as eng:
        configure(eng,True,a.net)
        for r in rows:predict_features(eng,r)
    with chess.engine.SimpleEngine.popen_uci(str(a.judge.resolve()),cwd=a.judge_net.parent,timeout=180) as eng:
        require("berserk" in eng.id.get("name","").lower(),"judge identity")
        configure(eng,False,a.judge_net)
        for r in cal:adjudicate(eng,r)
        thresholds={k:fit(cal,k) for k in FEATURES}
        labels=[r["label"] for r in cal if r.get("label") is not None]
        majority=int(sum(labels)*2>len(labels)) if labels else None
        for r in rows:r["predictions"]=predict(r,thresholds,majority)
        lock={"support_sha256":freeze_sha,"thresholds":thresholds,"majority":majority,
              "calibration":cal,"held":held}
        lock_sha=write(a.out/"R61_PREDICTIONS_LOCK.json",lock)
        print("R61_PREDICTIONS_LOCK",lock_sha,flush=True)
        require(all("judge" not in r and "label" not in r for r in held),"held outcome leak")
        for r in held:adjudicate(eng,r)
    require(sha(a.out/"R61_PREDICTIONS_LOCK.json")==lock_sha,"prediction lock changed")
    statuses={split:{s:sum(r["split"]==split and r["status"]==s for r in rows) for s in ("empty","universal","terminal","selective")} for split in ("calibration","held")}
    costs={split:{"shallow_open":sum(r["shallow"]["open"]["nodes"] for r in rows if r["split"]==split and "shallow" in r),
                  "shallow_restricted":sum(r["shallow"]["restricted"]["nodes"] for r in rows if r["split"]==split and "shallow" in r),
                  "judge":sum(v[m]["nodes"] for r in rows if r["split"]==split for v in r.get("judge",{}).values() for m in ("open","restricted"))} for split in ("calibration","held")}
    eligible=sum(r["status"]=="selective" for r in rows)
    result={"scope":"one exposed FEN-only board; held response groups, not independent games; constrained root estimates, not exact all-entry maxima",
            "support_sha256":freeze_sha,"prediction_lock_sha256":lock_sha,"thresholds":thresholds,"majority":majority,
            "statuses":statuses,"calibration_metrics":metrics(cal),"held_metrics":metrics(held),"costs":costs,
            "shallow_searches":2*eligible,"judge_searches":4*eligible,"stock_sha256":SF,"stock_net_sha256":NET,
            "judge_sha256":sha(a.judge),"judge_source_sha":BERSERK_SOURCE_SHA,"judge_net_sha256":BERSERK_NET_SHA,"rows":rows}
    print("R61_RESULT",json.dumps({k:v for k,v in result.items() if k!="rows"},sort_keys=True),flush=True)
    print("R61_RECEIPT",write(a.out/"R61_RESULTS.json",result),flush=True)
if __name__=="__main__":main()
