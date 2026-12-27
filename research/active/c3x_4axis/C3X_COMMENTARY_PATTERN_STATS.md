---
title: "C3X_COMMENTARY_SEEDS 75편 — 4축 언급·인간 직관 단서 경량 발화 태거 통계"
project: C3X / XAI 2027
date: 2026-12-27 (Asia/Seoul)
input: C3X_COMMENTARY_SEEDS.md (75편: FULL_SNIPPET 4편 · PARTIAL_SNIPPET 69편 · METADATA_ONLY 2편)
script: c3x_rt_and_4axis.py commentary (deterministic regex, 0 tokens)
---

# C3X_COMMENTARY_PATTERN_STATS

## 0. 먼저 읽을 다섯 줄

- 모집단은 `C3X_COMMENTARY_SEEDS.md` 75편과 대표 발화 191건이다. 자막 수준별 분모는 FULL_SNIPPET 4편 · PARTIAL_SNIPPET 69편 · METADATA_ONLY 2편이고, 세 분모를 합쳐 한 비율로 부르지 않는다.
- 태거는 정규식 키워드만 쓴다. 사람이 뜻을 해석하지 않았고, 외부 모델도 부르지 않았다.
- 대표 발화에서 네 축 언급은 `objective_strength` 11편(191건 중 12건), `human_difficulty` 11편(191건 중 11건), `counterfactual_uniqueness` 4편(191건 중 4건), `semantic_grounding` 33편(191건 중 36건)이다(전체 75편 기준, 편당 중복 허용).
- 인간 직관 단서 네 가지("왜 안 되는가", "사람 눈에는", "유일수", "역전")는 대표 발화 191건에서 0건이고, 수집자가 적은 제목·연결 가설에서도 0건이다.
- 대표 발화는 영상당 1–3문장으로 잘라 모은 것이지 전체 전사가 아니다. 0건은 "수집한 발췌에 없다"는 뜻이고 전체 자막에 없다는 뜻이 아니다.

## 1. 분모와 표기

| 자막 수준 | 편수 | 대표 발화 | 발화 글자 수 | 비율 계산에 쓰나 |
| --- | ---: | ---: | ---: | --- |
| `FULL_SNIPPET` | 4 | 11 | 513 | 씀(분모 고정) |
| `PARTIAL_SNIPPET` | 69 | 177 | 15,480 | 씀(분모 고정) |
| `METADATA_ONLY` | 2 | 3 | 352 | 쓰지 않음(문장 인용이 아니라 설명문 인용) |
| 합계 | 75 | 191 | 16,345 | — |

| 채널군 | ID 접두 | 편수 | FULL | PARTIAL | METADATA_ONLY |
| --- | --- | ---: | ---: | ---: | ---: |
| KR | CI·CKR·CJ | 38 | 4 | 34 | 0 |
| EN | GM·IM·ST | 32 | 0 | 30 | 2 |
| BONUS | BP | 5 | 0 | 5 | 0 |

- `KR` = 체스인사이드(CI) · Chesscom Korea(CKR) · 체진사(CJ). `EN` = 영미권 GM/IM/스트리머(GM·IM·ST). `BONUS` = 오프닝 역사 보너스(BP, 한국어 채널 1편 포함).

## 2. 방법 — 정규식 패턴 사전

| 축·단서 | 패턴 수 | 대표 패턴(정규식, 대소문자 무시) |
| --- | ---: | --- |
| `objective_strength` | 20 | `평가치`, `컴퓨터 평가`, `엔진 평가`, `정확도`, `승률`, `센티폰` … |
| `human_difficulty` | 18 | `사람(?!\s*이름)`, `인간`, `어렵`, `놓치`, `초보`, `레이팅` … |
| `counterfactual_uniqueness` | 13 | `유일`, `밖에`, `한 수뿐`, `강제수`, `반드시`, `대안` … |
| `semantic_grounding` | 26 | `왜`, `이유`, `목적`, `의도`, `아이디어`, `원리` … |
| cue `why_not` | 2 | `왜\s*(?:안\|못)\s*(?:되\|두\|쓰)`, `\bwhy not\b` |
| cue `human_eye` | 2 | `사람\s*(?:의\s*)?눈에`, `\bhuman eye\b` |
| cue `only_move` | 2 | `유일(?:한)?\s*수`, `\bonly move\b` |
| cue `reversal` | 3 | `역전`, `\breversal\b`, `\bturns? the tables\b` |

- 편 단위 적중: 그 편의 대표 발화 가운데 하나라도 패턴이 걸리면 1편으로 센다(편당 최대 1). 발화 단위 적중: 패턴이 걸린 대표 발화의 수(발화당 최대 1).
- 패턴은 발화 원문만 본다. 발화 뒤의 수집자 해설(— 뒤)과 제목·연결 가설은 `수집자 메모` 칸에서 따로 셌다.

## 3. 4축 언급 빈도 — 자막 수준별

| 자막 수준 | 편수(분모) | 발화 | `objective_strength` 편 | `human_difficulty` 편 | `counterfactual_uniqueness` 편 | `semantic_grounding` 편 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `FULL_SNIPPET` | 4 | 11 | 0/4 (0) | 3/4 (0.75) | 0/4 (0) | 1/4 (0.25) |
| `PARTIAL_SNIPPET` | 69 | 177 | 10/69 (0.145) | 8/69 (0.116) | 4/69 (0.058) | 31/69 (0.449) |
| `METADATA_ONLY` | 2 | 3 | 1/2 (비율 없음) | 0/2 (비율 없음) | 0/2 (비율 없음) | 1/2 (비율 없음) |

- 칸의 `a/N`은 그 분모의 편수 N 가운데 a편의 대표 발화에서 해당 축 패턴이 걸렸다는 뜻이다. 채널군별 분해는 §5에 있다.

## 4. 인간 직관 단서 네 가지

| 단서 | 뜻 | 대표 발화 적중(발화 191건) | 대표 발화 적중 편수(75편) | 수집자 메모 적중 편수 |
| --- | --- | ---: | ---: | ---: |
| `why_not` | 왜 안 되는가 | 0 | 0 | 0 |
| `human_eye` | 사람 눈에는 | 0 | 0 | 0 |
| `only_move` | 유일수 | 0 | 0 | 0 |
| `reversal` | 역전 | 0 | 0 | 0 |

- 단서 패턴은 네 가지 표면형(한국어 변형 + 영어 대응)만 센다. 동의어 확장은 하지 않았다.
- `cue_quote_hits` 0은 수집한 대표 발화에 그 표현이 한 번도 나오지 않았다는 뜻이다. 전체 자막에서의 빈도는 확인하지 못했다.

## 5. 채널군 비교 (자막 수준 분모 안에서)

| 채널군 | 자막 수준 | 편수 | 발화 | `objective_strength` | `human_difficulty` | `counterfactual_uniqueness` | `semantic_grounding` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| KR | FULL_SNIPPET | 4 | 11 | 0/4 | 3/4 | 0/4 | 1/4 |
| KR | PARTIAL_SNIPPET | 34 | 84 | 6/34 | 5/34 | 2/34 | 19/34 |
| EN | PARTIAL_SNIPPET | 30 | 78 | 2/30 | 3/30 | 2/30 | 11/30 |
| EN | METADATA_ONLY | 2 | 3 | 1/2 | 0/2 | 0/2 | 1/2 |
| BONUS | PARTIAL_SNIPPET | 5 | 15 | 2/5 | 0/5 | 0/5 | 1/5 |

- KR과 EN의 FULL_SNIPPET은 KR 4편(체진사)뿐이고 EN 0편이다. 자막 수준을 통제하지 않은 KR 대 EN 비교는 하지 않는다.
- 같은 자막 수준(PARTIAL_SNIPPET) 안에서 KR 34편 대 EN 30편을 나란히 두었다.

## 6. 한계

- 대표 발화는 원문 저작물 인용을 영상당 1–3문장으로 제한한 것이다. 이 통계는 191건 발화의 표면 어휘 빈도이며, 해설 전체의 축 분포가 아니다.
- 키워드 적중은 뜻 해석과 다르다. 예를 들어 "사람 이름" 안의 "사람"은 `(?!\s*이름)`으로 제외했으나, 다른 중의성은 걸러내지 않았다.
- METADATA_ONLY 2편의 인용은 영상 설명문 요약이지 자막이 아니다. 비율 계산에서는 빼고 편수만 적었다.
- 자동 자막 오인식(CI-C04·CI-C05·CI-C08)과 번역 캐시(CI-C03·CKR-01·BP-01)가 섞여 있어 원 발화와 표기가 다를 수 있다.

