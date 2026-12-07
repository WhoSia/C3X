"""Game-level lesson index, not a classifier of player weakness.

Summarize only selected observed contrasts, expose detail adjudication
separately from scout triage, and provide valid next study tool arguments.
"""
from collections import Counter
from c3x_strategic_digest import metric_text

def coaching(lessons):
    themes={};items=[];statuses=Counter()
    for lesson in lessons:
        d=lesson["detail"];a,b=d["candidates"];gap=lesson["detail_alternative_minus_played_cp"]
        status="UNRESOLVED" if gap is None else "ALTERNATIVE_AHEAD" if gap>0 else "PLAYED_AHEAD" if gap<0 else "EQUAL_REPORTED_CP"
        statuses[status]+=1
        cmp=d["comparison"]
        for v in cmp["differences"]:
            metric=v["metric"]
            themes.setdefault(metric,[]).append({"ply":lesson["ply"],"played":v["a"],"alternative":v["b"],"source":cmp["source"]})
        args={"fen":lesson["fen"],"history":lesson["history"]}
        steps=[{"tool":"study_plan","arguments":{**args,"candidate":b["uci"]},
                "question":f"{b['san']} 뒤 상대 응수에 따라 어떤 후속수가 등장하는가?"}]
        if a["replies"]:
            r=a["replies"][0]
            steps.append({"tool":"probe_reply","arguments":{**args,"candidate":a["uci"],"reply":r["reply_uci"]},
                          "question":f"{a['san']} 뒤 {r['reply']}에는 어떤 변형이 관측되는가?"})
        items.append({"ply":lesson["ply"],"label":lesson["label"],"played":a["san"],"alternative":b["san"],
                      "scan_gap_cp":lesson["scan_gap_cp"],"detail_gap_cp":gap,"detail_status":status,
                      "observed_comparison_source":cmp["source"],"next_study":steps})
    ordered=sorted(themes.items(),key=lambda x:(-len(x[1]),x[0]))
    return {"schema":"c3x-coaching-index-v1","lesson_count":len(items),"detail_status_counts":dict(statuses),
            "themes":[{"metric":m,"label":metric_text(m),"supporting_lessons":len(v),"observations":v} for m,v in ordered],
            "lesson_index":items,
            "scope":"selected finite PV contrasts only; repeated themes are study topics, not diagnoses of player weakness; next tools not yet executed"}
