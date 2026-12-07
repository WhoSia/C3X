"""Conservative deterministic answers to explicit common study questions.

Unsupported or ambiguous questions remain unanswered, rather than silently
returning a generic report as if it answered the question.
"""
import re
from c3x_strategic_digest import immediate_text,recurrence_text,observed_comparison,comparison_text,concrete_plan_text,microstructure_text,concept_comparison_text

def find_candidate(report, token):
    rows=[c for c in report['candidates'] if token in (c.get('uci'),c['san'])]
    return rows[0] if len(rows)==1 else None

def candidate_answer(c):
    d=c.get('strategic_digest')
    if d is None:return {'status':'EVIDENCE_UNAVAILABLE','text':'후보의 전략적 관측 자료가 없습니다.'}
    parts=[c['san']+' 직후: '+immediate_text(d),*recurrence_text(d)]
    parts.extend(microstructure_text(d))
    plan=concrete_plan_text(c)
    if plan:parts.append(plan)
    parts.append('대표 수순: '+' '.join(c['main']['san'])+'.')
    parts.append(f"합법 응수 {d['legal_replies']}개 중 {d['sampled_replies']}개를 조사했습니다. 엔진이 이 수를 선택한 내부 원인이나 모든 응수에서의 강제 결과는 확정하지 않습니다.")
    return {'status':'EVIDENCE_ANSWER','text':'\n'.join(parts)}

def answer_question(report, question):
    q = question.strip()
    if not q:
        return {"status": "NO_QUESTION", "text": ""}
    best = report["candidates"][0]
    if re.fullmatch(r"(?:조사한 |전체 )?(?:상대 )?응수(?:는|가)? (?:몇 개|몇개|얼마나)(?:인가요|입니까|야| 조사했나요| 조사했어)?[?？.]?", q):
        return {"status": "EVIDENCE_ANSWER",
                "text": f"{best['san']} 직후 합법 응수 {best['legal_replies']}개 중 {len(best['replies'])}개를 별도로 조사했습니다. 그 밖의 응수에 대한 결론은 내리지 않습니다."}
    if re.fullmatch(r"(?:Maia|마이아)(?:는|가)? (?:어떤 수를|무슨 수를) (?:추천하나요|선택하나요|고르나요|추천해|선택해)[?？.]?", q, re.IGNORECASE):
        if not report["policy_available"]:
            return {"status": "EVIDENCE_UNAVAILABLE", "text": "이번 분석에서는 Maia 추론을 사용하지 않았습니다."}
        candidates = [c for c in report["candidates"] if "Maia 후보" in c["labels"]]
        if not candidates:
            return {"status": "EVIDENCE_UNAVAILABLE", "text": "Maia 후보 자료가 없습니다."}
        c = max(candidates, key=lambda x: x["human_probability"])
        return {"status": "EVIDENCE_ANSWER", "text": f"Maia의 최상위 착수는 {c['san']} ({100*c['human_probability']:.1f}%)입니다. 인간 착수 확률의 모델 추정치이며 최선수 평가가 아닙니다."}
    m=re.fullmatch(r"왜 (\S+?)(?:인가요|입니까|인가|야)?[?？.]?",q)
    if m:
        c=find_candidate(report,m.group(1))
        if c is not None:return candidate_answer(c)
    if q in ("추천수의 계획은?","추천수의 계획은 무엇인가요?","왜 이 수인가요?"):
        return candidate_answer(best)
    m=re.fullmatch(r"(\S+?)(?:와|과| vs) (\S+?)(?:의 차이| 비교)?[?？.]?",q)
    if m:
        a,b=(find_candidate(report,x) for x in m.groups())
        if a is not None and b is not None and a is not b and a.get("strategic_digest") and b.get("strategic_digest"):
            d=observed_comparison(a,b)
            parts=[a["san"]+": "+immediate_text(a["strategic_digest"]),b["san"]+": "+immediate_text(b["strategic_digest"])]
            parts.extend(concept_comparison_text(a,b))
            parts.append(comparison_text(d))
            parts.append("관측한 차이는 수의 우열을 증명하지 않습니다.")
            return {"status":"EVIDENCE_ANSWER","text":"\n".join(parts)}
    m=re.fullmatch(r"(?:상대 )?(\S+?)(?:에는|에 어떻게 대응하나요)[?？.]?",q)
    if m and best.get("strategic_digest"):
        rows=[r for r in best["strategic_digest"]["reply_plans"] if m.group(1) in (r["reply"],r["reply_uci"])]
        if len(rows)==1:
            r=rows[0]
            return {"status":"EVIDENCE_ANSWER","text":f"{best['san']} 뒤 상대 {r['reply']}에 "+(" ".join(r["continuation"])+"의 수순을 관측했습니다." if r["continuation"] else "후속 수가 관측되지 않았습니다.")+" 조사한 한 변형이며 강제 수순이라는 뜻은 아닙니다."}
    return {"status": "UNSUPPORTED_QUESTION",
            "text": "기본 해설기는 이 질문에 대한 맞춤 답변을 생성하지 못합니다. 아래 일반 분석 근거를 확인하거나 선택적 언어 모델을 사용하세요."}
