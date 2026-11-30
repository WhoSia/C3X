#!/usr/bin/env python3
"""R66 complete candidate-specific replies and bounded offline opportunity witnesses."""
import argparse, json, hashlib, statistics
from pathlib import Path
import chess, chess.engine
from c3x_033_r64_macro_plan_contrast import after, board, measure, metrics, hits, require, write, sha, NET
RESULT="03116f7b0bb3bd18148852cd16149e3ee3568be0b47f87a83b3eada333be7208"
SUPPORT="680073b3b30495786bca95a5ec0ad0c2e7f113b13e688a12039c6cc6b5b3f1ec"
TARGETS={"148f5baa5de582c98c021cb1","67ef033234153f1c09db1b72"}
GOALS=("central_influence","minor_mobility","king_zone_pressure","material_preserved","material_gain")
def material(b,c):
    return sum(v*(len(b.pieces(k,c))-len(b.pieces(k,not c))) for k,v in ((1,100),(2,300),(3,300),(4,500),(5,900)))
def gap(a,b):
    return a-b if a is not None and b is not None else None
def pref(g):
    return "A" if all(x is not None and x>20 for x in g) else "B" if all(x is not None and x< -20 for x in g) else "HOLD"
def subset(s,keys):
    keys=sorted(keys);finite=[(s[k]["cp"],k) for k in keys if s[k]["status"]=="finite"]
    complete=bool(keys) and len(finite)==len(keys)
    return {"total":len(keys),"finite":len(finite),"minimum":min(finite)[0] if complete else None,
            "worst":min(finite)[1] if complete else None,"median":statistics.median(x[0] for x in finite) if complete else None}
def compare(c):
    a,b=c["pair"];gaps={}
    for kind in ("root","full","common","sample"):
        vals=[]
        for depth in ("10","12"):
            x,y=(c["roots"][u]["summary"][depth][kind] for u in (a,b))
            vals.append(gap(x,y))
        gaps[kind]={"gaps":vals,"direction":pref(vals),"near_equal":all(x is not None and abs(x)<=50 for x in vals)}
    return gaps
def freeze_entries(c,b,u,v):
    lb=after(after(b,u),v);color=b.turn;base=metrics(b,color);mat=material(b,color)
    legal=sorted(m.uci() for m in lb.legal_moves);masks={g:[] for g in GOALS}
    for w in legal:
        ch=after(lb,w);delta=material(ch,color)-mat
        flags=hits(metrics(ch,color),base)+[delta>=0,delta>=100]
        for g,yes in zip(GOALS,flags,strict=True):
            if yes:masks[g].append(w)
    return {"reply":v,"reply_san":after(b,u).san(chess.Move.from_uci(v)),"fen":lb.fen(),"legal":legal,"goals":masks,
            "entry_san":{w:lb.san(chess.Move.from_uci(w)) for w in legal}}
def portfolio(leaf):
    legal=leaf["legal"];scores=leaf["scores"]
    if not legal or not all(s[w]["status"]=="finite" for s in scores.values() for w in legal):return {"status":"HOLD_NONFINITE"}
    mx={d:max(s[w]["cp"] for w in legal) for d,s in scores.items()}
    cheap=[w for w in legal if all(mx[d]-s[w]["cp"]<=20 for d,s in scores.items())]
    masks={w:sum(1<<i for i,g in enumerate(GOALS) if w in leaf["goals"][g]) for w in cheap}
    att=[m for m in range(32) if any(m&x==m for x in masks.values())]
    front=[m for m in att if not any(m!=n and m&n==m for n in att)]
    return {"status":"OK" if cheap else "HOLD_NO_COMMON_NEAR_BEST","cheap":cheap,"maxima":mx,"attainable":att,
            "frontier":[[g for i,g in enumerate(GOALS) if m&(1<<i)] for m in front],
            "witnesses":{str(m):[w for w,x in masks.items() if m&x==m] for m in front}}
def main():
    p=argparse.ArgumentParser()
    for k in ("result","support","engine","net","out"):p.add_argument(k,type=Path)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    require(sha(a.result.read_bytes())==RESULT and sha(a.support.read_bytes())==SUPPORT and sha(a.net.read_bytes())==NET,"identity")
    prev=json.loads(a.result.read_text())["cases"];frozen=json.loads(a.support.read_text())
    require(len(prev)==len(frozen)==6 and len({x["game_id"] for x in prev})==6,"case count")
    cases=[];calls=nodes=0
    def search(e,b,d,color):
        nonlocal calls,nodes
        m=measure(e,b,d,color);calls+=m["nodes"]>0;nodes+=m["nodes"];return m
    with chess.engine.SimpleEngine.popen_uci(str(a.engine.resolve()),cwd=a.net.parent,timeout=120) as e:
        require("berserk" in e.id.get("name","").lower(),"judge identity");e.configure({"Threads":1,"Hash":16})
        for old,f in zip(prev,frozen,strict=True):
            require(old["id"]==f["id"] and old["pair"]==f["pair"],"case drift")
            b=board({"initial_fen":old["initial_fen"],"moves_before_uci":old["moves_before_uci"],"position_fen":old["root_fen"]})
            c={k:old[k] for k in ("id","phase","game_id","pair","root_fen","initial_fen","moves_before_uci","sampled_replies")}
            c["roots"]={};pools={u:set(old["roots"][u]["legal_replies"]) for u in c["pair"]}
            common=set.intersection(*pools.values());c["common_count"]=len(common)
            for u in c["pair"]:
                ch=after(b,u);legal=sorted(m.uci() for m in ch.legal_moves)
                require(set(legal)==pools[u]==set(f["roots"][u]["legal_replies"]),"reply support drift")
                r={"san":old["roots"][u]["san"],"legal":legal,"unmatched":sorted(set(legal)-common),"depths":{},"summary":{}}
                for d in (10,12):
                    rt=search(e,ch,d+1,b.turn);s={v:search(e,after(ch,v),d,b.turn) for v in legal}
                    full=subset(s,legal);com=subset(s,common);sample=subset(s,c["sampled_replies"])
                    root=rt["cp"] if rt["status"]=="finite" else None
                    r["depths"][str(d)]={"root":rt,"replies":s}
                    r["summary"][str(d)]={"root":root,"full":full["minimum"],"common":com["minimum"],"sample":sample["minimum"],
                        "full_detail":full,"common_detail":com,"sample_detail":sample,"sample_optimism":gap(sample["minimum"],full["minimum"]),
                        "common_optimism":gap(com["minimum"],full["minimum"]),"root_minus_full":gap(root,full["minimum"])}
                c["roots"][u]=r
            c["comparisons"]=compare(c);cases.append(c)
            print("R66_CASE",json.dumps({"id":c["id"],"comparisons":c["comparisons"],"support":{u:len(r["legal"]) for u,r in c["roots"].items()},"common":len(common)}),flush=True)
        # Select after response scoring, before opening any new entry scores.
        locks=[]
        for c in cases:
            if c["id"] not in TARGETS:continue
            b=board({"initial_fen":c["initial_fen"],"moves_before_uci":c["moves_before_uci"],"position_fen":c["root_fen"]})
            for u,r in c["roots"].items():
                finite=sorted((x["cp"],v) for v,x in r["depths"]["10"]["replies"].items() if x["status"]=="finite")
                chosen=[]
                if finite:
                    chosen.append(("worst",finite[0][1]))
                    distinct=[x for x in finite if x[1]!=finite[0][1]]
                    if distinct:
                        top=max(x[0] for x in distinct);chosen.append(("best",min(v for val,v in distinct if val==top)))
                locks.append({"case":c["id"],"root":u,"leaves":[{"role":role,**freeze_entries(c,b,u,v)} for role,v in chosen]})
        lock=write(a.out/"R66_ENTRY_SUPPORT.json",locks);print("R66_LOCK",lock,flush=True)
        byid={c["id"]:c for c in cases}
        for rec in locks:
            c=byid[rec["case"]];b=board({"initial_fen":c["initial_fen"],"moves_before_uci":c["moves_before_uci"],"position_fen":c["root_fen"]})
            for l in rec["leaves"]:
                lb=after(after(b,rec["root"]),l["reply"]);require(lb.fen()==l["fen"],"leaf mismatch")
                l["scores"]={str(d):{w:search(e,after(lb,w),d,b.turn) for w in l["legal"]} for d in (9,11)}
                l["portfolio"]=portfolio(l)
            print("R66_WITNESS",json.dumps({"case":rec["case"],"root":rec["root"],"leaves":[{"role":l["role"],"reply":l["reply"],"reply_san":l["reply_san"],"portfolio":l["portfolio"]} for l in rec["leaves"]]}),flush=True)
    require(sha((a.out/"R66_ENTRY_SUPPORT.json").read_bytes())==lock,"entry lock drift")
    result={"scope":"exposed completed games; full reply enumeration finite-depth value, response-conditioned entry witnesses; not chess truth, causal or learner evidence","source":RESULT,"entry_support_sha256":lock,"judge_binary_sha256":sha(a.engine.read_bytes()),"new_searches":calls,"nodes":nodes,"cases":cases,"witnesses":locks}
    print("R66_FINAL",calls,nodes,write(a.out/"R66_RESULTS.json",result),flush=True)
if __name__=="__main__":main()
