"""Conservative deterministic answers to explicit common study questions.

Unsupported or ambiguous questions remain unanswered, rather than silently
returning a generic report as if it answered the question.
"""
import re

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
    return {"status": "UNSUPPORTED_QUESTION",
            "text": "기본 해설기는 이 질문에 대한 맞춤 답변을 생성하지 못합니다. 아래 일반 분석 근거를 확인하거나 선택적 언어 모델을 사용하세요."}
