"""Frozen re-evaluation of early affordances and temporal hypotheses.

Use the exact archived 16-root policy receipt and reacquired cohort, with
no new engine calls. Distinguish legal opportunity, realized action and
future observation. The fixed-prefix forecasting diagnostic is not a
measure of explanation quality or causal move preference.
"""
import argparse
import hashlib
import json
from pathlib import Path
from collections import Counter
import chess
from c3x_explain_two_moves import board_from_history
from c3x_legal_affordances import reply_affordances,event_profile,EVENTS,move_events
from c3x_board_qa import examples,verify,reconstruct
from c3x_effect_trajectory import trajectory,direction

RECEIPT_SHA="8b50f0f252c20d083f6acce1fba9dee2ff2f8e085c1f72e82b8878b781086ea6"
COHORT_SHA="8b18adcb7f3cd0d83972fef0f900bfb167caf31184d536d7359332569f142d16"

def load(path,digest):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("ORIGIN_AUDIT_HASH")
    return json.loads(raw)

def forecast(t):
    """Predict sign-specific persistent event at plies 6/8, using only 0/2/4.
    Both baselines have same acquired prefix; no fitted thresholds.
    """
    if not t["complete"]:return []
    v={c["ply"]:c["values"] for c in t["checkpoints"]}
    rows=[]
    for m in sorted(v[0]):
        x,y=v[2][m]-v[0][m],v[4][m]-v[0][m]
        d6,d8=[direction(v[p][m]-v[0][m],m) for p in (6,8)]
        # Endpoint and conservative persistence filter, same 4-ply prefix.
        last=direction(y,m)
        trend=last if last==direction(x,m) else 0
        for sign in (-1,1):
            rows.append({"metric":m,"direction":sign,"truth":d6==d8==sign,
                         "static":last==sign,"persistent_prefix":trend==sign})
    return rows

def confusion(rows,key):
    n=Counter()
    for r in rows:
        y,p=r["truth"],r[key]
        n["tp" if y and p else "fn" if y else "fp" if p else "tn"]+=1
    tp,fn,fp,tn=[n[k] for k in ("tp","fn","fp","tn")]
    return {**n,"n":len(rows),"precision":tp/(tp+fp) if tp+fp else None,
            "recall":tp/(tp+fn) if tp+fn else None,
            "balanced_accuracy":.5*(tp/(tp+fn)+tn/(tn+fp)) if tp+fn and tn+fp else None}

def audit(data,cohort):
    if data["cohort_sha256"]!=COHORT_SHA:raise ValueError("ORIGIN_AUDIT_COHORT")
    records={r["game_hash"]:r for r in cohort["positions"]}
    if len(records)!=len(cohort["positions"]) or set(records)!={r["game_hash"] for r in data["cases"]}:
        raise ValueError("ORIGIN_AUDIT_CASES")
    counts=Counter();event_counts={e:Counter() for e in EVENTS}
    forecasts=[];cases=[];qa_rows=[]
    for case in data["cases"]:
        if len(case["branches"])!=2:continue
        key=case["game_hash"];row=records[key]
        b=board_from_history(row["fen"],row["history"])
        c={"game_hash":key,"branches":[]}
        for z in case["branches"]:
            a=chess.Move.from_uci(z["uci"])
            exact=reply_affordances(b,a)
            policy=z["policies"]["maia_1800"]
            profiles={e:event_profile(exact,e,policy) for e in EVENTS}
            counts["legal_replies"]+=len(exact["replies"])
            counts["legal_own_actions"]+=sum(x["legal_own"] for x in exact["replies"].values())
            counts["branches"]+=1
            branch={"candidate":a.uci(),"affordances":exact,"profiles":profiles,"observations":[]}
            for e,p in profiles.items():
                event_counts[e]["universal_branches"]+=p["universal_nonterminal"]
                event_counts[e]["sum_witness_mass"]+=p["mass"]["witness"]
            for p in z["paths"]:
                u=p["reply"];r=chess.Move.from_uci(u)
                path=p["adaptive"]["receipt"]["line"]["uci"]
                if path[:2]!=[a.uci(),u]:raise ValueError("ORIGIN_AUDIT_PATH")
                t=trajectory(b,path,8)
                if t!=z["observations"][u]:raise ValueError("ORIGIN_AUDIT_TRAJECTORY")
                counts["sampled_paths"]+=1
                if len(path)>=3:
                    after=reconstruct(b,path[:2])
                    actual=move_events(after,chess.Move.from_uci(path[2]),r.to_square)
                    counts["observed_own_action"]+=1
                    for e in EVENTS:
                        has=bool(exact["replies"][u]["witnesses"][e])
                        hit=e in actual
                        if hit and not has:raise ValueError("ORIGIN_AUDIT_WITNESS")
                        event_counts[e]["available_sampled"]+=has
                        event_counts[e]["realized_sampled"]+=hit
                        event_counts[e]["available_not_realized"]+=has and not hit
                else:actual=None
                branch["observations"].append({"reply":u,"actual_events":actual})
                fs=forecast(t);forecasts.extend(fs)
                counts["full_paths"]+=bool(fs)
            # One fixed first archived line per candidate, no outcome-based choice.
            seq=z["paths"][0]["adaptive"]["receipt"]["line"]["uci"]
            for q in examples(b,seq):
                if not verify(b,q,q["answer"])["correct"]:raise ValueError("ORIGIN_QA_SELF")
                qa_rows.append({"game_hash":key,"candidate":a.uci(),"fen":row["fen"],
                                "history":row["history"],**q})
            c["branches"].append(branch)
        for e in EVENTS:
            pa,pb=[z["profiles"][e] for z in c["branches"]]
            event_counts[e]["universal_disagreement"]+=pa["universal_nonterminal"]!=pb["universal_nonterminal"]
            event_counts[e]["mass_difference_ge_25pp"]+=abs(pa["mass"]["witness"]-pb["mass"]["witness"])>=.25
        cases.append(c)
    stages=Counter(q["stage"] for q in qa_rows)
    return {"summary":{"roots":len(cases),"counts":dict(counts),
                        "events":{e:dict(x) for e,x in event_counts.items()},
                        "forecast":{k:confusion(forecasts,k) for k in ("static","persistent_prefix")},
                        "qa_stages":dict(stages)},
            "cases":cases,"qa":qa_rows,
            "scope":"exposed 16-root diagnostic; legal one-step affordances versus observed selected PV actions; finite prefix forecast; no value, causal or human learning claim"}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--receipt",required=True);p.add_argument("--cohort",required=True)
    p.add_argument("--output",default="origin-recovery-audit.json")
    a=p.parse_args();result=audit(load(a.receipt,RECEIPT_SHA),load(a.cohort,COHORT_SHA))
    Path(a.output).write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("ORIGIN_RECOVERY_SUMMARY",json.dumps(result["summary"]),flush=True)
