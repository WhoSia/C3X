# C3X 메인라인 논문 워크플로우 — Stage 0~5 실행 지침

**작성** Pickle 비서 (김우준 님의 AI 비서) · 2026-12-24 10:10 KST (UTC 01:10)
**성격** 사용자 지시(2026-12-24, "#2375")에 따른 지침 초안. 이 문서는 `AGENTS.md`·`CLAUDE.md`·`RESEARCH_INTENT.md`를 **대체하지 않는다** — 충돌 시 그 문서들, 그 다음 최신 사용자 지시가 우선한다.
**위치** `WhoSia/C3X` → `docs/reference/PAPER_MAINLINE_WORKFLOW.md` (main). `AGENTS.md`·`CLAUDE.md`가 이 문서로 가는 짧은 절을 갖는다.
**전제** 이 문서는 **단 하나의 메인라인 원고**를 만드는 길이다. 파생 페이퍼는 Stage 1에서 최대 3편 스케치까지만 열고, 정식 작성은 메인라인 제출 후다.

---

## 매 Stage 공통 규칙 (매번 다시 적용)

1. **세션 시작 의식** (`CLAUDE.md` §3 그대로): `git fetch origin && git checkout main && git pull --ff-only` → HEAD SHA 기록 → `AGENTS.md`·`CLAUDE.md`·`CURRENT_STATE.md`·`PROGRAM_TARGETS.md` 읽기(새 컨텍스트면 `RESEARCH_INTENT.md`) → Notion Knowledge Inbox 「미처리 목록」의 C3X 항목 처리 → Notion 원장의 **마지막 Claude 섹션 이후만** 읽기 → `git log <마지막 기록 SHA>..origin/main`.
2. **한 단위 = 사전등록 → 실행 → 검증 → 커밋 → 상태 갱신.** 새 스크립트·게이트는 규칙을 **검색·실행 전에 커밋**(docstring에 가설·데이터·지표·결정 규칙·HOLD 조건 고정). 사후 분석은 `exploratory` 라벨.
3. **커밋 규칙**: author=committer `WhoSia <71053804+WhoSia@users.noreply.github.com>`; AI attribution trailer 금지; Title Case 영어 제목; 한 커밋=한 완결 결과; `main` 직접 push(fast-forward), force-push 금지; push 전 `python scripts/check_commit_identity.py origin/main..HEAD`=`IDENTITY_PASS`, `git rebase origin/main`, 영향 받는 테스트 + `python scripts/verify_local.py --mode full` 재실행. skip은 **PASS가 아니라 HOLD**.
4. **문헌**: 인용·사용한 논문이 Drive `RESEARCH_OS_LITERATURE`에 없으면 Google Doc `00_MISSING_LITERATURE`에만 기록(재읽기→끝에 연속번호 append→`writeControl.requiredRevisionId`→readback; Docs 커넥터 없으면 보고에 "Ledger pending"). 병렬 원장 금지. 읽기 전 Study Library 기존 노트 확인·확장.
5. **CURRENT_STATE.md는 갱신하되 늘리지 않는다.** 14,000 B 상한(`scripts/check_breadth.py`), 현재 13,309 B. 자세한 내용은 보고서로, 상태 파일은 "in place 교체"만.
6. **보고**: 세션 끝에 Notion 원장 맨 끝에 `## Claude — <topic> (<YYYY-MM-DD HH:MM> KST, main ..<short SHA>)` 1개 append(한국어, 정확 수치·커밋 링크·Drive 링크·HOLD·다음 행동). 4줄 핸드오프: completed / next / hold / user action.
7. **수치 인용 규칙**: 이 워크플로우의 모든 표·문장의 수치는 **그 수치가 나온 보고서 파일 경로**를 붙인다. 기억 인용 금지. 새 수치를 만들면 runner·receipt에 먼저 넣는다.
8. **비용 상한**: 한 세션에 몇 CPU-시간을 넘는 계산은 설계·러너 커밋만 하고 실행은 next action으로 남김(`CLAUDE.md` §5).

---

# Stage 0 — 49편 인벤토리: 중복·모순·철회 정리

**목표** 흩어진 47편 dated 보고서 + 과거 `docs/C3X_0XX_*` 문서 + 309 영수증을 **한 장의 claim 원장**으로 압축해, 원고에 쓸 수 있는 주장만 남긴다.

**입력**
- `docs/research/*.md` 49개(dated 47편 + `CURRENT_STATE.md`·`PROGRAM_TARGETS.md`)
- `CURRENT_STATE.md`의 `Breadth map`, `Unit log`, `Closed or parked`, `Evidence boundaries`
- `docs/RESEARCH_INDEX.md`(증거 지수), `c3x/receipts/` 309파일, `research/active/*` 스크립트
- Notion 원장의 과거 Claude/GPT 섹션(자기정정·철회 이력), `docs/research/` 안의 `HOLD`·`INCONCLUSIVE`·`withdrawn` 문자열
- (선택) 과거 `docs/C3X_030_*`·`C3X_031_*` 등 구세대 보고서 — **현재 `CURRENT_STATE.md`가 살아 있는 것으로 표시한 것만** 포함하고 나머지는 "historical"로 묶는다

**행동**
1. `claim_ledger` 표를 만든다. 컬럼(필수): `claim_id` · `주장 1문장` · `target`(7 target 중) · `출처 보고서(경로)` · `핵심 수치` · `n` · `CI` · `통제군` · `상태 라벨(원문 그대로: TRUSTED/TRANSFERS/COMPLETE/ADD/HOLD/INCONCLUSIVE/negative)` · `사전등록 커밋` · `receipt 경로` · `중복/대체 관계` · `철회 여부`.
2. 각 행을 4분류로 태그: ① **핵심(core)** — 메인라인 주장에 직접 쓰이는 것 ② **지지(support)** — 통제군·메커니즘·맥락 ③ **중복(duplicate)** — 같은 주장을 다른 날짜·다른 자료로 재보고(대표 1개만 남기고 나머지 관계 표기) ④ **철회·보류(withdrawn/HOLD)** — 원고의 "실패 사례" 절 후보.
3. **모순 목록**을 별도 표로: 같은 지표에 다른 수치·다른 표본·다른 라벨이 나오는 쌍. 각각 "어느 쪽이 최신·유효한지(근거 파일)" 또는 "미해결"로 판정.
4. 자동 대조 스크립트(사전등록 후 커밋): ledger의 `핵심 수치` 문자열을 원 보고서에서 grep·정규식으로 찾아 "보고서에 그 수치가 실제로 있는지" 검사. 하나라도 불일치면 fail.
5. 산출 요약을 `CURRENT_STATE.md`의 어느 행에 매핑할지 적는다(새 target 행을 만들지 말 것 — `check_breadth.py`가 PROGRAM_TARGETS와 1:1을 요구).

**Exit Gate**
- [ ] `docs/research/` dated 47편 **전부**가 ledger에 ≥1행으로 매핑(빈 보고서는 "측정 없음"으로 명시).
- [ ] 모든 `core` 행의 수치·n·CI·통제군이 원 보고서와 **기계 대조 통과**(스크립트 출력 첨부).
- [ ] 중복·모순·철회 각각 목록화, 모순은 "판정 완료" 또는 "미해결 + 이유".
- [ ] `core` claim 후보 **5개 이하**로 압축(그 이상이면 원고가 아니라 리뷰가 된다).
- [ ] `python scripts/verify_local.py --mode full` 결과 기록(실패·skip 개수 그대로).

**금지/반증 조건(하나라도 해당하면 Stage 0 미완료)**
- 보고서 제목만 보고 내용을 추정해 ledger를 채움.
- 상태 라벨을 새로 만들거나 상향 조정(`HOLD`를 `TRUSTED`로 바꾸는 등) — 원문 라벨만 쓴다.
- 모순을 "아마 오타"로 넘김(근거 파일·커밋을 찾거나 미해결로 남긴다).
- `CURRENT_STATE.md`에 장문 표를 붙여 14,000 B를 넘김.
- 과거 보고서 본문을 고쳐 수치를 맞춤(원문 보존; 정정은 새 보고서로).

**산출 파일**
- `docs/research/PAPER_STAGE0_EVIDENCE_LEDGER_2026122x.md` (ledger·중복·모순·철회 표)
- `research/paper_mainline/claim_ledger.json` + `scripts/paper_mainline/check_claim_ledger.py` (대조 스크립트, 테스트 1개 이상)
- (보고서 1편 + receipt 1개 = 커밋 1~2개로 쪼개도 됨; 사전등록 docstring 선커밋)

---

# Stage 1 — 메인라인 1편 + 파생 스케치 2~3편 (탐색 → 유망성 스코어링 → 게재 타깃 선별 트랙)

**목표** Stage 0의 `core` 후보 중 **하나**를 메인라인으로 고르고, 파생 아이디어 2~3편을 1쪽씩 스케치한다. 동시에 어떤 트랙(학회/저널/arXiv)에 맞는 원고 형태인지 미리 정한다.

**입력** Stage 0 산출, `PROGRAM_TARGETS.md`, `RESEARCH_INTENT.md`(founding question·사용자 원문 앵커), Study Library의 관련 선행연구 노트(체스 XAI·자동 주석·explanation faithfulness·교육), `Closed or parked`(다시 꺼내지 않을 주제).

**행동**
1. 메인라인 후보 **3~5개**를 각 1쪽 스켈레톤으로: ① 질문 1문장 ② 주장 1문장 ③ 근거 `core` claim(최대 5개, ID로 참조) ④ 가장 강한 반대증거/대안 설명 ⑤ 필요한 추가 분석(있으면) ⑥ 독창성 리스크(체스 XAI 선행연구 밀집) ⑦ 비용(세션 수).
2. 우선순위를 **0..1 LIRA/JEV-style 점수**로 매기고 "**추정**이며 측정된 성공확률이 아님"을 명시(`PROGRAM_TARGETS.md` 규칙). 최소 기준: (a) 핵심 증거가 이미 `TRUSTED`/`TRANSFERS`/`COMPLETE`로 검증됨, (b) 최소 2개 증거축(KPK 해답 + 제2엔진 등)을 한 주장으로 묶음, (c) 추가 실험 의존도 낮음.
3. **메인라인 1개 확정.** 권장 기본값(제안): "반사실적 금지 기반 이유 검증 — KPK 해답 137/138 + SF17.1 84% 전이 + 후속 수 47% 확장"을 한 주장으로 묶는 원고(제목 예: *Counterfactual Ban Verification of Chess Engine Reasons* — 가제).
4. 파생 **2~3편** 스케치(한 편 = 반쪽~1쪽): 다른 질문·다른 증거 조합(예: ① why_strong의 "무엇을 하는 수인가" 어휘 연구, ② Human ideas/Fresh silences의 인간 오류-대조 연구, ③ Product `story`의 장면 선택과 annotator 합치 연구). **메인라인과 증거를 공유해도 숫자 재사용 금지**(각자 Stage 0 ID 참조).
5. 게재 타깃 선별 트랙: 트랙 유형(ML conf / 교육 / 저널 / arXiv preprint)마다 "요구 형식(쪽수·익명성·재현 부속물)"을 적고 Stage 2로 넘긴 표를 만든다.

**Exit Gate**
- [ ] 후보 3~5개의 스코어 표(추정 표기) + 선택 사유 1문단.
- [ ] 메인라인 1 + 파생 2~3 확정. **총 개수 1+3 초과 금지.**
- [ ] 각 스켈레톤에 "학습자가 읽을 수 있는 문장" 1개(breadth rule 1: 발표할 문장 또는 "없음").
- [ ] 메인라인 스켈레톤이 `core` claim ID 3개 이상을 참조하고, 반대증거·limitations 후보를 각 1개 이상 적음.
- [ ] 트랙 유형 3개 후보 표(이유 포함).

**금지/반증 조건**
- 새 실험을 원고 성립 조건으로 요구(그래서 Stage 1이 막히면 Stage 3로 먼저 가게 설계).
- 파생을 4편 이상 열거나, 메인라인 미확정 상태로 Stage 2로 감.
- "novelty 최초" 같은 표현을 선행연구 원문 확인 없이 씀.
- 파생 페이퍼가 메인라인과 같은 표·같은 수치를 재사용(중복 게재).

**산출 파일**
- `docs/research/PAPER_MAINLINE_SKETCH_2026122x.md` (스켈레톤·스코어·선택)
- `research/paper_mainline/mainline_claims.md` (메인라인 주장·증거 ID 링크)
- `docs/research/PAPER_DERIVATIVE_SKETCHES_2026122x.md`

---

# Stage 2 — 타깃 학회/저널/arXiv 매칭

**목표** 메인라인 원고를 **어디에** 낼지 1순위 + 대안 2개로 확정하고, 그 트랙의 **실제 요건**을 공식 출처로 확인한다.

**입력** Stage 1 산출, 공개 웹의 각 학회/저널 공식 페이지(이 단계에서만 외부 조회 사용).

**행동**
1. 후보 트랙 표(예시 목록은 **후보 제안일 뿐**, 적합성은 공식 CFP·저널 페이지 원문으로 판단):

| 유형 | 후보(검증 필요) | 왜 후보인가 | 반드시 확인할 것 |
|---|---|---|---|
| ML/XAI 학회 | NeurIPS · ICML · ICLR · AAAI | method 검증·사전등록·통제군이 주 기여면 적합 | 트랙 이름(각 학회의 XAI/Interp/교육 관련 트랙 실제 이름), 리뷰 방식, 쪽수, dual submission, 데이터/코드 정책 |
| 교육/AIED | AIED · EDM · L@S | "학습자에게 읽히는 설명" 프레이밍이면 | human subjects 없이 제출 가능한지, 교육적 영향(impact) 요구 수준 |
| 저널 | JMLR 등 | 원고 길이·재현 부속물을 넉넉히 담을 때 | rolling 여부, 템플릿, 페이지·심사 기간 |
| 프리프린트 | arXiv (후보 분류: cs.AI / 논리·증명 성격이면 cs.LO / 교육·사회 성격이면 cs.CY — 분류는 투고 시 공식 목록으로 확인) | 우선권 고정·공개 피드백 | 분류·endorsement 요건, 후속 제출 정책 |

2. 각 후보에 대해 **확인한 것만** 적는다: 공식 페이지 URL · 조회일 · 마감/리뷰 일정(있으면 "YYYY-MM-DD (공식 페이지, 조회일)" 형태) · 논문 형식(템플릿·쪽수·익명) · 부속물 정책 · 발표 조건. **조회하지 못한 마감일은 `UNVERIFIED`로 남긴다.**
3. 1순위 1 + 대안 2 선정, 선택 이유 1문단(심사 난이도·일정·적합성).
4. 원고 골격(절 구성)을 트랙 템플릿에 맞춰 미리 정한다: Intro → Related work(선행연구 대조표 자리) → Method(반사실 금지 정의·사전등록) → Evidence(해답 종반·제2엔진·침묵 메우기) → Controls & failure cases(HOLD 포함) → Limitations(학습자 미평가 등) → Reproducibility statement.

**Exit Gate**
- [ ] 1순위 1 + 대안 2, 각각 공식 URL·조회일·형식 요건·UNVERIFIED 표시.
- [ ] 마감일을 적은 항목은 전부 공식 페이지 조회일이 붙음.
- [ ] 부속물 정책(코드·데이터 공개·익명 저장소 허용 여부) 확인.
- [ ] 절 구성 초안이 트랙 쪽수·형식에 맞음.

**금지/반증 조건**
- 기억·블로그 요약으로 마감일·트랙 이름을 적음.
- workshop과 main track, 저널과 proceedings를 섞어 씀.
- 마감일을 맞추려고 증거 기준을 낮춤.
- 이 단계에서 arXiv에 먼저 올려 우선권을 고정하는 결정을 에이전트가 단독으로 함(사용자 결정).

**산출 파일**
- `docs/research/PAPER_TARGET_VENUES_2026122x.md`

---

# Stage 3 — 통합 실험 재현 번들 + 통계·신뢰구간·ablation·실패 사례 재검증

**목표** 원고의 **모든 표·수치**를 한 명령으로 재생성하고, 통계량·신뢰구간·통제군·ablation·실패 사례를 다시 검증한다.

**입력** `c3x/receipts/` 309, `docs/research/` 핵심 보고서, `research/active/*` 스크립트, `scripts/lab_run.py`, `scripts/verify_local.py`, Stockfish 16(`sf_16` 68e1e9b3, net `nn-5af11540bbfe`)·Stockfish 17.1, python-chess 1.11.2.

**행동**
1. `research/paper_mainline/` 아래에 재현 번들:
   - `manifest.json`: 모든 외부 입력의 해시·버전(엔진 바이너리·네트워크 파일 SHA·python-chess 버전·깊이·MultiPV 폭·Hash·Threads·`ucinewgame`).
   - `reproduce.py`: 표·수치를 한 번에 생성(또는 기존 스크립트를 호출). **CPU-시간 상한**: 한 세션에서 끝나지 않으면 `--stage`로 쪼개고 실행은 next action.
   - `tables/`: 원고 Table 1..N의 원천 JSON/CSV.
2. 통계 재검증 표: 지표 | n | 점추정 | 95% CI(구간 방식 명시: Wilson/부트스트랩 등) | 대조군 결과 | 원 보고서와 일치 여부. CI 재계산 코드에 테스트(경계값·0/0·n=0·포화 케이스 포함).
3. **ablation 표**: 각 주장에서 무엇을 빼면 지지가 사라지는지(예: 제2엔진 제거, 해답 종반 제거, 반사실 금지 대신 순위 비교만, 좁은 금지 vs 같은 폭의 무작위 금지 대조).
4. **실패 사례 표(원고 필수 절)**: `HOLD`(STORY_REASONS 30장면·40미달·12/30·무작위 3/17), `INCONCLUSIVE`(응수+후속 동시 금지 48/225 vs 대조 36), `withdrawn` losing move, 캐슬링 설명원 1/80, `eliminated` 조용한 오류 등.
5. **Freshness 표기**: 각 수치가 어느 표본(코호트)에서 나왔는지 적는다 — "B/C, July, September 노출 코호트 vs fresh source". `CURRENT_STATE.md` "Evidence boundaries"의 규칙(노이즈 바닥 17–21%/7%, 같은 깊이·폭 CP 비교, 노출 코호트 재사용 금지)을 표 각주로 옮긴다.
6. 실패 시: 원 수치 보존 + 원인 분석 + 재실행. **도구 오류는 공시**(첫 결과·수정·재실행 모두 기록).

**Exit Gate**
- [ ] `python research/paper_mainline/reproduce.py --all`(또는 문서화된 명령)으로 Tables 1..N 재생성 성공 + 로그 첨부.
- [ ] 모든 원고 수치가 bundle 출력과 **byte-equal**(표 자동 비교 스크립트 통과).
- [ ] 신뢰구간·통계 테스트 통과(0/0·포화·n=0 포함).
- [ ] ablation 표 + 실패 사례 표 존재, HOLD·철회가 하나도 빠지지 않음.
- [ ] `python scripts/verify_local.py --mode full` 결과(통과/실패/skip 개수)와 노이즈 바닥 재측정값 기록.
- [ ] 재현 불가로 남은 수치가 있으면 목록 + 이유(0개면 "0"이라 쓰지 말고 "전체 재생성됨" 확인).

**금지/반증 조건**
- 원고에만 있고 runner·receipt에 없는 수치.
- `HOLD`·실패 사례를 원고에서 삭제하거나 부록으로 숨김.
- 다른 깊이·다른 MultiPV 폭의 CP 비교(같은 보고 깊이·같은 폭만).
- 노출 코호트(B/C, July, September)를 "fresh confirmation"으로 재라벨.
- 노이즈 바닥을 언급하지 않고 best-move 차이를 주장.
- 한 세션 예산을 넘겨 실행 중단한 채 결과를 완료로 보고.

**산출 파일**
- `research/paper_mainline/{manifest.json, reproduce.py, tables/, tests/}`
- `docs/research/PAPER_EVIDENCE_BUNDLE_2026122x.md`
- `c3x/receipts/` 새 receipt(또는 `research/paper_mainline/receipts/`)

---

# Stage 4 — 사람 학습자 평가 (또는 정직한 scope 축소 + 대안 벤치마크 설계)

**앞서 읽을 결정** `CURRENT_STATE.md`: **"No learner is being recruited (user, 2026-12-23): human games are the human side."** → **기본값은 옵션 B(모집 없음)**. 옵션 A를 꺼내려면 사용자 명시 승인이 있어야 한다.

**입력** Stage 3 번들, `CURRENT_STATE.md`의 `Human transfer` 행, `ANNOTATOR_MATCH_20261223.md`, `HUMAN_IDEAS_20261223.md`, `KPK_TRUTH_20261223.md`, `SECOND_ENGINE_20261223.md`, `FRESH_SILENCES_20261224.md`.

**행동 — 옵션 B (기본, 모집 없음): scope를 "engine-verifiable explanation quality"로 축소**
1. 대안 벤치마크 4종을 원고 증거표에 배치: ① **해답 종반 절대 정확도**(KPK 137/138), ② **제2엔진 교차 검증**(SF17.1 51/61·반대 0), ③ **annotator 합치**(2명 주석가 대조 — "학습자 평가"가 아니라 *주석가 일치*로 부른다), ④ **전향적 fresh 표본**(새 포지션 1,000개 사전 고정 표집 — 새 외부 자료원·비용 승인 범위 확인; 한 세션 예산 초과 시 설계·러너 커밋만).
2. 원고 Limitations에 "사람 학습자 실험 없음(human learners not recruited by explicit user direction, 2026-12-23); 설명의 학습 전이는 검증되지 않음" 문장을 **그대로 넣을 문안**으로 작성.
3. 원고의 claim 문장에서 "teaching/learning/improves understanding" 류 동사를 전부 찾아 금지 목록에 넣고, 대신 "checked reason", "engine-verifiable", "transfer to a second engine", "human-game consistency"로 바꾼다.

**행동 — 옵션 A (사용자 명시 승인 시에만): 사전등록 소규모 학습자 파일럿 프로토콜**
- 사전등록 문서 1개: 가설, arms(why 설명 / PV-only / no explanation), 블라인드, 참가자 수·자격, 사전/사후 unseen transfer 과제, 제외 기준, 분석법(사전 고정), 동의·연령·윤리, 데이터 최소 수집. **모집·연락·보상은 사용자 몫**; 에이전트는 프로토콜·도구·분석 코드만 준비.

**Exit Gate**
- [ ] 옵션 선택(기본 B)이 기록되고, 원고의 모든 claim 문장이 그 선택과 일치(학습 관련 동사 0개 또는 옵션 A 프로토콜 첨부).
- [ ] 옵션 B: 4종 대안 벤치마크 중 최소 3종이 Stage 3 번들에서 재생성됨. annotator 합치는 "학습자 평가"로 표기하지 않음.
- [ ] Limitations 문단 초안 완성(사람 평가 부재 명시).
- [ ] 옵션 A를 고른 경우: 사전등록 커밋 + 사용자 승인 기록 + 윤리 체크리스트.

**금지/반증 조건**
- 사람을 모집·접촉·링크 배포한 것처럼 쓰기(에이전트는 모집하지 않는다).
- annotator 2명을 "learners"로 부르기.
- 모집 없이 "teaching improves learners" 주장.
- 옵션 A를 사용자 승인 없이 시작.

**산출 파일**
- `docs/research/PAPER_HUMAN_EVIDENCE_SCOPE_2026122x.md` (옵션·limitations 문안·동사 금지 목록)
- (옵션 A 시) `docs/research/LEARNER_PILOT_PREREG_YYYYMMDD.md`

---

# Stage 5 — Draft → 독립 Red-team 심사(반박 가능한 질문 10개) → Revision → 제출 체크리스트

**목표** 원고 초안을 쓰고, **작성자와 다른 에이전트/새 컨텍스트**(가능하면 다른 모델)가 고정 양식의 반박 10문항으로 공격하게 한 뒤, 수정·축소·방어를 추적표로 남기고 제출 체크리스트를 채운다. **투고는 사용자만 한다.**

**입력** Stages 0~4 산출 전부, 타깃 트랙 템플릿(Stage 2).

**행동**
1. **Draft v0.1**: 트랙 템플릿(익명성 포함)으로 작성. 모든 수치·표는 Stage 3 `tables/`에서만 복사. Related work는 "선행연구 대조표"로 정리(각 선행의 원문 확인 위치 표기; 미보유는 `00_MISSING_LITERATURE` 경유).
2. **독립 Red-team**: 작성 세션과 **별도 세션/다른 모델**에게만 원고(증거 번들 링크 포함)를 넘겨 아래 **10문항 고정 양식**으로 심사 보고서 1편을 받는다. 같은 세션 자기검토는 불허.
   1. 가장 가까운 선행연구 3편과의 차이가 1문장으로 말해지는가? 그 선행을 원문에서 확인했는가?
   2. 표본 선택 편향(포지션·게임·시즌 선택)이 결과를 만들 수 있는가?
   3. 다중 비교·선택 보고(여러 단위 중 TRUSTED만 남김)의 크기는?
   4. 엔진 버전·네트워크·깊이·MultiPV·Hash 설정에 결과가 얼마나 민감한가?
   5. 노이즈 바닥(+1 unit으로 17–21% flip)을 고려한가?
   6. 각 주장의 통제군이 같은 폭·같은 비용의 대조인가? placebo가 있는가?
   7. 신뢰구간 방식이 적절하고 0/0·포화 같은 퇴화 경우를 처리했는가?
   8. 재현 번들로 모든 표가 재생성되는가? 외부인이 한 명령으로 돌릴 수 있는가?
   9. 사람 학습자 평가가 없다는 사실이 claim 범위에 반영됐는가?
   10. 제목·초록·결론의 문장이 증거보다 강한 곳이 있는가?
3. **Revision 추적표**: 문항 | 심사 의견 | 원고 수정 위치 | 수정 내용 | 또는 기각 사유. 10/10 문항에 대응.
4. **제출 체크리스트**: 저자(실제 GitHub 기여자 `WhoSia` 1명 — Claude/GPT는 저자 아님; 저자명·순서는 사용자 결정) · 소속·연락처 기재 여부(익명 심사면 제외) · 코드/데이터 공개 정책(익명 저장소·부록) · 라이선스 · arXiv endorsement/분류 · 그림·표 번호 · supplement · 참고문헌 형식 · "AI tool use disclosure" 정책 확인(저널 정책 `UNVERIFIED`면 그대로 표기) · 이중 제출 금지 확인 · **제출 버튼은 사용자가 누른다**.

**Exit Gate**
- [ ] Draft v0.1 + Red-team 보고서(10문항 전부 응답) + Revision 추적표(10/10) + 제출 체크리스트(모든 항목 체크 또는 사유).
- [ ] 원고의 모든 수치가 Stage 3 bundle 출력과 일치(최종 자동 대조 통과).
- [ ] 모든 claim 문장이 증거 범위 안(Stage 4 옵션과 일치).
- [ ] 사용자에게 "제출 승인 요청" 카드(무엇을 어디에 언제) 작성 — 에이전트는 제출하지 않음.
- [ ] Notion 원장·CURRENT_STATE 갱신, 상태는 "제출 준비 완료(user action 대기)"로 표기.

**금지/반증 조건**
- 에이전트가 투고·저자 이메일 발송·계정 생성.
- 같은 모델·같은 세션 리뷰를 "independent review"로 표기.
- Red-team 문항을 "이미 대응됨"으로 건너뜀(증거를 원고에 적는다).
- 심사 지적을 반영하되 수치를 원고에만 조용히 바꿈.
- 마감 직전이라는 이유로 Stage 3·4 gate를 건너뜀.

**산출 파일**
- `paper/PAPER_MAINLINE_DRAFT_v0.1.md` (또는 트랙명 폴더)
- `docs/research/PAPER_REDTEAM_ROUND1_2026122x.md`
- `docs/research/PAPER_SUBMISSION_CHECKLIST_2026122x.md`

### Stage 5.1 — Paper loop (bounded pass)

**입력** Stage 3 재현 번들, Stage 4 범위 결정, 직전 초고·심사 문서.
**순서** ① `draft` (`paper_v1.md`) → ② `verify_numbers.py --paper` 종료 코드 0 → ③ `review_round1.md`
(M37 3역할: 통계·증거 검사관 A / 반증 회의론자 B / 편집자·재현성 심사관 C, 서로 다른 입력) →
④ `paper_v2.md` + `response_to_reviewers.md`(지적 ID 전건 대응) → ⑤ `paper_gate.py --stage submission --strict`
와 `slop_gate.py --mode paper --strict` 0오류 → ⑥ `review_round2.md`(GAP_LIST와 `SUBMIT_READY` 또는
`NEEDS_EXPERIMENT`) → ⑦ 사용자 승인. 각 단계 상태는 `paper_loop_state.json`에 남긴다.

**중단 규칙** `max_rounds`(기본 3) 초과 또는 같은 지적 서명의 2라운드 재등장 → 루프 중단,
`NEEDS_EXPERIMENT`로 올리고 GAP_LIST에 실험을 적는다. 같은 표본 재사용 결과는 확인이 아니다.

**금지** 대리 투고·메일·태그, 탐색적 수치를 제품 문장·학습자 주장으로 승격, 지적을 지우고 수치만 바꾸는 수정.

### Stage 5.2 — Follow-up experiment (dual track, 2026-12-27)

**원칙** "실험이 곧 우리 지식이다." 집필 라운드 중에도 실험 트랙을 동결하지 않는다.
**순서** ① 리뷰 태클을 `EXP-NEXT` 실험표 또는 명시적 범위 축소로 닫는다 →
② 사전등록 문서를 봉인한다(SHA-256을 `*_SEAL.txt`에 먼저 기록) → ③ 실측·원시 결과 파일 →
④ 논문 개정 vN→vN+1에 결과·한계·반증 조건을 반영한다.
**실행 불가** 엔진·컴파일러·새 표본이 없으면 없는 자원을 기록하고, 저장 증거로 가능한 비엔진 후속 실험(정의 ablation, 정확구간, 멈춤규칙 표, 임계값 격자, Fisher 검정, 순열검정)을 설계·실행한다. 엔진 출력을 흉내 내지 않는다.
**인용 검사** `citation_recency_gate.py`(또는 `paper_gate.py --citation-gate`)로 참고문헌 수·연식·저자 집중·자기인용·게재처 다양성·반증 추적표를 확인한다. 미공개 원고를 외부 AI 탐지기·유료 서비스에 올리지 않는다.
**금지** 봉인 문서 사후 수정, 결과를 보고 임계값 변경, 같은 표본 재사용을 확인으로 승격, 반증 결과 삭제.

---

## 부록 A — Stage 의존성과 세션 운영

| Stage | 선행 조건 | 예상 단위(세션) | 병렬 가능 |
|---|---|---|---|
| 0 인벤토리 | 없음 | 1~2 | 불가(기준점) |
| 1 스케치 | Stage 0 Exit | 1 | 파생 스케치는 서로 병렬 가능 |
| 2 타깃 매칭 | Stage 1 확정 | 0.5~1 | Stage 3과 일부 병렬 가능 |
| 3 재현 번들 | Stage 0·1 | 2~4 | 표·ablation 분할 병렬 |
| 4 인간/스코프 | Stage 3 | 0.5(옵션 B)/ 2+(A, 승인 후) | 불가 |
| 5 Draft·Red-team | 0~4 | 2~4 | 심사는 독립 세션 |

- **세션당 원칙**: 한 세션에서 다음 Stage의 **Exit gate 한 줄**을 실제로 통과시킨다. "이번엔 조사만"은 Stage 0 안에서만 허용.
- **첫 3세션 로드맵**: S1 = Stage 0 대조 스크립트 + ledger 초안 → S2 = Stage 0 마감 + Stage 1 선택 → S3 = Stage 2 + Stage 3 manifest·reproduce 뼈대.
- **Stage 5 후**: 파생 페이퍼는 이 워크플로우를 다시 Stage 1부터 돈다(최대 3편, 순차).

## 부록 B — 이 워크플로우의 수치 출처 빠른 지도

| 수치 | 보고서 |
|---|---|
| 137/138, 137/148, 기저율 76/138 | `docs/research/KPK_TRUTH_20261223.md` |
| 51/61 84% [74,92], 101/153·반대 0, 0/61 | `docs/research/SECOND_ENGINE_20261223.md` |
| 106/225 47%, 대조 29; 67·65 | `docs/research/FRESH_SILENCES_20261224.md` |
| 133/252 53%, SF17.1 83%/82% | `docs/research/WHY_STRONG_20261224.md` |
| 30장면/40미달, 12/30, 3/17 → HOLD | `docs/research/STORY_REASONS_20261224.md` |
| 47/832 vs placebo 0/416 | `docs/research/CASTLING_DECISION_LADDER_20261223.md` |
| 45% 노이즈 이내, 50/80·50/73·331/556 | `docs/research/CURRENT_STATE.md`·원 보고서 |
| 노이즈 바닥 17–21%/7%, `PROGRAM_TARGETS.md` 7 target | `docs/research/CURRENT_STATE.md`, `docs/research/PROGRAM_TARGETS.md` |
| 49 md / dated 47, 309 receipts, 705 workflows, 4,072 files, 5,679 commits | 저장소 실측(2026-12-24) |
