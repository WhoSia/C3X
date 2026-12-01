"""R70: rank counterexamples to explanation goals, not just high engine scores.

R64/R68 frozen exposed games only. Five-ply, fixed finite-depth own policy.
Terminal paths are undefined for the geometric endpoint.
"""
import argparse
import json
from fractions import Fraction
from math import comb
from pathlib import Path
import chess
import chess.engine
from c3x_034_r68_response_policy_portfolio import SOURCE, BINARY, after, require, sha
from c3x_plan_coach import measures, observed_goals, GOALS
from c3x_recursive_strategy import opponent_ranked
from c3x_explain_two_moves import engine_score

R68_SHA = "31d7a36b97d3e6e36337dcce27c4f97d42c71762a6ac3c0426c1392069fde47d"
METHODS = ("engine", "lexical", "geometry", "hybrid")
DEPTH = 8


def geometry_capacity(q, baseline, color):
    counts = {g: 0 for g in GOALS}
    eligible = 0
    legal = sorted(m.uci() for m in q.legal_moves) if not q.is_game_over(claim_draw=False) else []
    for w in legal:
        end = after(q, w)
        if end.is_game_over(claim_draw=False):
            continue
        eligible += 1
        for g in observed_goals(baseline, measures(end, color)):
            counts[g] += 1
    return {"enumerated": len(legal), "eligible": eligible, "hits": counts}


def selectors(keys, ranked, capacities, goal):
    k = min(2, len(keys))
    require(len(ranked) == k and len(set(ranked)) == k and set(ranked) <= set(keys), "ranked support")
    def rank(v):
        c = capacities[v]
        n = c["eligible"]
        return (not n, Fraction(c["hits"][goal], n) if n else Fraction(0), v)
    geom = sorted(keys, key=rank)
    hybrid = ranked[:1] + [v for v in geom if v not in ranked[:1]][:max(0, k-1)]
    return {"engine": list(ranked), "lexical": sorted(keys)[:k], "geometry": geom[:k], "hybrid": hybrid}


def summarize_goal(keys, rows, selected, goal):
    eligible = [v for v in keys if rows[v]["goals"] is not None]
    failing = [v for v in eligible if goal not in rows[v]["goals"]]
    failset = set(failing)
    n = len(keys)
    k = min(2, n)
    random_detection = 1-Fraction(comb(n-len(failing), k) if n-len(failing)>=k else 0, comb(n, k))
    stats = {}
    for method, replies in selected.items():
        require(len(replies)==k and len(set(replies))==k and set(replies)<=set(keys), "selection identity")
        valid = [v for v in replies if rows[v]["goals"] is not None]
        detection = bool(set(replies)&failset)
        stats[method] = {
            "selected": replies, "eligible": len(valid), "detected": detection,
            "missed_refutation": bool(failing) and not detection,
            "false_unanimity": bool(failing) and len(valid)==k and k>0 and not detection,
            "final_nodes": sum(rows[v]["nodes"] for v in replies),
        }
    return {"eligible":len(eligible), "failing":failing,
            "uniform_detection":str(random_detection), "methods":stats}


def aggregate(prefixes):
    out = {}
    for goal in (*GOALS, "all"):
        records = [g for p in prefixes for label,g in p.get("goals",{}).items() if goal=="all" or goal==label]
        refutable = [r for r in records if r["failing"]]
        out[goal] = {
            "prefix_goals":len(records), "refutable":len(refutable),
            "expected_uniform_detections":str(sum((Fraction(r["uniform_detection"]) for r in refutable),Fraction(0))),
            "methods":{m:{
                "detected":sum(r["methods"][m]["detected"] for r in refutable),
                "missed_refutation":sum(r["methods"][m]["missed_refutation"] for r in refutable),
                "false_unanimity":sum(r["methods"][m]["false_unanimity"] for r in refutable),
                "selected_final_nodes":sum(r["methods"][m]["final_nodes"] for r in records),
            } for m in METHODS},
        }
    return out


def run(r64_path,r68_path,binary,out):
    require(sha(r64_path)==SOURCE and sha(r68_path)==R68_SHA and sha(binary)==BINARY,"source or binary SHA")
    r64=json.loads(Path(r64_path).read_text())["cases"]
    r68=json.loads(Path(r68_path).read_text())["cases"]
    require(len(r64)==len(r68)==6,"cohort size")
    index={c["id"]:c for c in r68}
    require(len(index)==6 and set(index)=={c["id"] for c in r64},"cohort identity")
    prefixes=[]
    counts={"rank_queries":0,"rank_nodes":0,"final_queries":0,"final_nodes":0,
            "geometry_enumerated":0,"legal_second_replies":0,"eligible_final_paths":0,"terminal_paths":0}
    with chess.engine.SimpleEngine.popen_uci(str(Path(binary).resolve()),timeout=120) as engine:
        engine.configure({"Threads":1,"Hash":16,"Use NNUE":False})
        for case in r64:
            prior=index[case["id"]]
            require(case["pair"]==prior["pair"],"pair identity")
            b=chess.Board(case["initial_fen"])
            for u in case["moves_before_uci"]:
                b=after(b,u)
            require(b.fen()==case["root_fen"],"history mismatch")
            for u in case["pair"]:
                p=after(b,u)
                root=prior["roots"][u]
                first=sorted(m.uci() for m in p.legal_moves)
                require(first==root["legal"] and set(first)==set(case["roots"][u]["legal_replies"]),"first support")
                d=root["depths"]["8"]
                chosen=d["selected"]
                require(len(chosen)==min(2,len(first)) and len(set(chosen))==len(chosen) and set(chosen)<=set(first),"first selection")
                for v in chosen:
                    q=after(p,v)
                    archived=d["rows"][v]
                    rec={"case":case["id"],"root":u,"root_san":root["san"],"first":v,"first_own":archived["own"]}
                    if archived["goals"] is None or archived["own"] is None:
                        rec["status"]="ARCHIVED_TERMINAL_OR_INELIGIBLE"
                        prefixes.append(rec)
                        continue
                    baseline=measures(q,b.turn)
                    s=after(q,archived["own"])
                    require(not s.is_game_over(claim_draw=False),"archived endpoint disagreement")
                    require(observed_goals(baseline,measures(s,b.turn))==archived["goals"],"archived goal disagreement")
                    keys=sorted(m.uci() for m in s.legal_moves)
                    require(keys,"missing second replies")
                    sampled=opponent_ranked(s,engine,2,DEPTH)
                    ranked=[x["action_uci"] for x in sampled]
                    rank_nodes=max(x["nodes"] for x in sampled)
                    counts["rank_queries"]+=1
                    counts["rank_nodes"]+=rank_nodes
                    counts["legal_second_replies"]+=len(keys)
                    # All selectors fixed before obtaining any final own search result.
                    capacities={v2:geometry_capacity(after(s,v2),baseline,b.turn) for v2 in keys}
                    selections={g:selectors(keys,ranked,capacities,g) for g in GOALS}
                    counts["geometry_enumerated"]+=sum(c["enumerated"] for c in capacities.values())
                    rows={}
                    for v2 in keys:
                        t=after(s,v2)
                        r={"reply":v2,"own":None,"goals":None,"terminal":None,"nodes":0,"score":None}
                        if not t.is_game_over(claim_draw=False):
                            info=engine.analyse(t,chess.engine.Limit(depth=DEPTH),game=object(),info=chess.engine.INFO_ALL)
                            score=engine_score(info,t,b.turn,DEPTH)
                            require(score["pv_uci"],"missing final PV")
                            w=score["pv_uci"][0]
                            end=after(t,w)
                            r.update(own=w,nodes=score["nodes"],score=score)
                            counts["final_queries"]+=1
                            counts["final_nodes"]+=score["nodes"]
                            if end.is_game_over(claim_draw=False):
                                r["terminal"]=end.result(claim_draw=False)
                            else:
                                goals=observed_goals(baseline,measures(end,b.turn))
                                require(capacities[v2]["eligible"]>0 and all(capacities[v2]["hits"][g]>0 for g in goals),"capacity contradiction")
                                r["goals"]=goals
                        else:
                            r["terminal"]=t.result(claim_draw=False)
                        counts["eligible_final_paths"]+=r["goals"] is not None
                        counts["terminal_paths"]+=r["goals"] is None
                        rows[v2]=r
                    rec.update(status="OBSERVED",baseline=baseline,legal=keys,ranked=ranked,rank_nodes=rank_nodes,capacities=capacities,rows=rows,
                               goals={g:summarize_goal(keys,rows,selections[g],g) for g in GOALS})
                    prefixes.append(rec)
                    print("R70_PREFIX",rec["case"],u,v,len(keys),json.dumps({g:{m:r["methods"][m]["detected"] for m in METHODS} for g,r in rec["goals"].items()}),flush=True)
    totals=aggregate(prefixes)
    result={"scope":"exposed R64/R68 prefixes; five-ply fixed own policy; equal selected reply count only; no independent or human validation",
            "sources":{"r64":SOURCE,"r68":R68_SHA,"engine":BINARY},"counts":counts,"summary":totals,"prefixes":prefixes}
    p=Path(out)
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print("R70_FINAL",json.dumps({"counts":counts,"summary":totals},sort_keys=True),sha(p),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("r64","r68","binary","out"):
        p.add_argument(key)
    a=p.parse_args()
    run(a.r64,a.r68,a.binary,a.out)
