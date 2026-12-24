# WORKFLOW_README — 5역할 컨텍스트 격리 에이전틱 글쓰기 (Research OS WRITING 4.0 부속)

> **한 장 요약.** GitHub 마일스톤/CI green → `00_PITCH_CARD` → **사용자 1클릭** → 5역할(Evidence Packager → Steelman Critic → Cold Drafter → Cut-25 → Blind Cold Reader) + `slop_lint.py` → `DRAFT_v1` + `HANDOFF_NOTE.md`.
> 각 역할은 **다른 역할의 출력·규칙문이 섞이지 않는 별도 호출/새 대화**로 돈다. 사람이 손대는 곳은 **① 피치 카드 클릭**과 **② 반론 절 확인** 두 군데뿐이다.

## 1. 한 장 다이어그램

```mermaid
flowchart TD
    G["GitHub 마일스톤/CI green<br/>(base commit, 근거 보고서·표·커밋)"] --> P0["00 · PITCH CARD<br/>3각도 · 전/후 믿음 · 가장 센 반론 · 앵커 · [저자] 빈칸"]
    P0 --> U1{"사용자 1클릭<br/>승인"}
    U1 -- "보류" --> STOP["멈춤<br/>(빈칸·반론 보완)"]
    U1 -- "승인" --> R01["01 · Evidence Packager<br/>문장 금지 · JSON만"]
    R01 --> V1{"evidence_pack.schema.json<br/>검증 PASS?"}
    V1 -- "FAIL" --> R01
    V1 -- "PASS" --> R02["02 · Steelman Critic<br/>가장 센 반론 1쪽 변호<br/>→ Steelman-First 3단"]
    R02 --> V2{"반론 절 확인<br/>(저자/오케스트레이터)"}
    V2 -- "수정 요청" --> R02
    V2 -- "OK" --> R03["03 · Cold Drafter<br/>근거+앵커만 · 1~2문단씩<br/>(WRITING 4.0 규칙문 미투입)"]
    R03 --> R04["04 · Cut-25 Pass<br/>추가 금지 · 사실 손실 0 · 25% 감량"]
    R04 --> L{"slop_lint.py --strict<br/>error 0?"}
    L -- "error" --> R04B["해당 문단만 04로 반송<br/>(역할 03 재호출 금지)"]
    R04B --> R04
    L -- "PASS" --> R05["05 · Blind Cold Reader<br/>초고만 본 제3 모델<br/>요약 · 걸림돌 · 허풍 채점"]
    R05 --> D["DRAFT_v1.md + HANDOFF_NOTE.md<br/>([저자]/[확인] 목록, 고민 3개 이하)"]
    D --> U2{"저자 최종"}
    U2 -- "수정" --> R03
```

### 텍스트 버전 (다이어그램을 못 볼 때)

```
GitHub 마일스톤/CI green
   └─▶ 00 PITCH_CARD ──▶ [사용자 1클릭 승인] ──▶ 01 Evidence Packager ──(schema PASS)
          ──▶ 02 Steelman Critic ──(반론 절 확인) ──▶ 03 Cold Drafter (1~2문단씩)
          ──▶ 04 Cut-25 Pass ──▶ slop_lint.py --strict (error 0) ──▶ 05 Blind Cold Reader
          ──▶ DRAFT_v1 + HANDOFF_NOTE ──▶ 저자
```

## 2. 역할별 입출력과 컨텍스트 격리

| # | 역할 | 파일 | 받는 것 | 받지 않는 것 | 내보내는 것 | 게이트 |
| --- | --- | --- | --- | --- | --- | --- |
| 00 | Pitch Card | `00_PITCH_CARD_TEMPLATE.md` | GitHub 마일스톤·근거 커밋·보고서 표지 | 초고 | `00_PITCH_CARD.md` | **사용자 1클릭** |
| 01 | Evidence Packager | `01_evidence_packager_prompt.md` + `evidence_pack.schema.json` | 카드, 저장소/보고서(읽기 전용) | 초고, 규칙문, 타 역할 출력 | `evidence_pack.json` | 스키마 검증 PASS · 문장 0 |
| 02 | Steelman Critic | `02_steelman_critic_prompt.md` | `evidence_pack.json`, 카드 | 초고, 스타일 앵커 | `steelman.md` | 1쪽 변호 + 3단 구조 · "틀렸다" 선언 금지 |
| 03 | Cold Drafter | `03_cold_drafter_prompt.md` | `evidence_pack.json`(해당 claims), `steelman.md`(해당 절), `style_anchor/` 원문 800~1,500단어, 레지스터, 1~2문단 사양, 직전 문단 | **`WRITING 4.0` 규칙문**, 이전 초고, lint 결과 | `draft_section.json` | 1~2문단 · 새 숫자 0 · 앵커 문장 베끼기 0 |
| 04 | Cut-25 Pass | `04_cut_25_pass_prompt.md` | 초고 1~2문단, `evidence_pack.json`(사실 기준선) | 규칙문, 앵커 | JSON: `text` + `fact_check` | 20~30% 감량 · 숫자/인용/부정/한자리표시 동일 |
| — | slop_lint | `../slop_lint.py` | 04의 `text`(또는 `DRAFT`) | — | 터미널 요약 + `--json` | `--strict` error 0 |
| 05 | Blind Cold Reader | `05_blind_cold_reader_prompt.md` | **초고만** | 카드, 근거, 작성자 설명 | `reader_report.md` | 7항목 · 인용 그대로 |
| out | Handoff | — | 산출물 전부 | — | `DRAFT_v1.md` + `HANDOFF_NOTE.md` | `[저자]`/`[확인]` 목록 · 고민 3개 이하 |

## 3. 실행 순서 (오케스트레이터용 체크리스트)

1. **트리거 확인.** GitHub 마일스톤이 닫혔고 CI가 green인지, `base commit` SHA를 기록.
2. **카드 채우기.** `00_PITCH_CARD_TEMPLATE.md`를 복사해 `paper_runs/<paper_id>/00_PITCH_CARD.md`로. 모르는 칸은 `[저자]`.
3. **사용자 1클릭.** 승인 전에는 아래 어느 단계도 실행하지 않는다.
4. **01 실행 → 스키마 검증.** `python3 tests/validate_evidence_pack.py evidence_pack.json` → `OK`.
5. **02 실행 → 슬롭 점검.** `python3 slop_lint.py steelman.md --strict --allow-terms <허용>`.
6. **03 실행 (문단당 1회 호출).** 절마다 1~2문단; 호출 사이에 다른 역할 출력을 끼워 넣지 않는다. 직전 문단만 연결용으로 넘긴다.
7. **04 실행 → slop_lint.** 문단마다 `slop_lint.py --strict --allow-terms <허용>` → error가 나온 문단만 04로 반송(03을 다시 부르지 않는다).
8. **05 실행.** 새 대화에 초고만 붙인다. 결과를 `reader_report.md`로.
9. **합치기 → `HANDOFF_NOTE.md`.** `[저자]`/`[확인]` 목록, 아직 고민인 곳 3개 이하, 두 갈래 문장이 있으면 둘 다.
10. **기록.** 어떤 모델/역할이 어느 문단을 썼는지 원고 사본 머리에 남긴다(Research OS WRITING 4.0 4절 "AI 사용").

## 4. `slop_lint.py` 사용법

```bash
python3 slop_lint.py DRAFT.md --outline                      # 요약 + 문단 마지막 문장 + Reverse Outline
python3 slop_lint.py DRAFT.md --json report.json --strict    # 기계용 JSON + 위반 시 exit 1
python3 slop_lint.py DRAFT.md --allow-terms 판정             # 논문 전문어 예외
python3 slop_lint.py DRAFT.md --outline-file OUTLINE.md      # Reverse Outline을 파일로
```

| 탐지 | 기준(기본값은 `slop_lint.THRESHOLDS`) |
| --- | --- |
| 금지어·관용구 | `delve, tapestry, pivotal, notably, underscore, multifaceted, it is important to note, in summary, shed light on …` (hard) / `crucial, comprehensive, landscape, robust, overall` (밀도 상한) / KO `~에 대한 분석을 수행, 결론적으로, 요약하자면, 살펴보았다, ~적 남발, ~할 수 있다 3연속` |
| A가 아니라 B다 / not X but Y | 문단당 >1 → error · 전체 문단당 >0.75 또는 1000어당 >5 → error (0.40/3.0 → warn) |
| 헤지 밀도 | (may/might/could/possibly/suggests/likely + 가능성이 있다/일 수 있다/보인다) / 문장 수 >20% warn, >30% error |
| 문단 온도·평탄화 | 문장 길이 CV <0.35 warn, <0.25 error · 연속 비슷 길이 문단 3+ warn, 4+ error |
| Cut-Last-Sentence | 문단 마지막 문장의 요약·격언·의의·단서 패턴 → 플래그 + 마지막 문장 전부 출력 · 비율 >15% warn, >35% error |
| 작업장 용어 | `gate, receipt, ledger, HOLD, PASS, FAIL, canonical, 원장, 게이트, 영수증, 판정` → **0건 강제**(error) |
| 마스킹 | `$…$`, `$$…$$`, 코드펜스, 표, 인용(`>`), HTML 태그, 링크 URL, LaTeX 수식 환경 → 공백 처리(위치 보존) |

## 5. 이 폴더 구성

```
writing_agentic_v1_20261224/
├── slop_lint.py
├── tests/
│   ├── test_slop_lint.py
│   ├── test_evidence_pack.py
│   ├── validate_evidence_pack.py
│   └── fixtures/ (good/slop EN·KO, masking, tex, txt)
├── templates/
│   ├── 00_PITCH_CARD_TEMPLATE.md
│   ├── 01_evidence_packager_prompt.md
│   ├── evidence_pack.schema.json
│   ├── 02_steelman_critic_prompt.md
│   ├── 03_cold_drafter_prompt.md
│   ├── 04_cut_25_pass_prompt.md
│   ├── 05_blind_cold_reader_prompt.md
│   ├── WORKFLOW_README.md            ← 이 문서
│   └── style_anchor/_README.md
└── (별도 위치) docs/research/paper_agentic_pilot_20261224/  ← C3X 실제 초고 첫 파일럿
    ├── DIAGNOSIS.md
    ├── 00_PITCH_CARD_C3X.md
    ├── evidence_pack.json
    ├── STEELMAN_FIRST_sample.md
    ├── REVERSE_OUTLINE_draft2.md
    └── slop_report_draft2_living.txt
```

## 6. 배치 추천 (실행은 사용자 승인 후)

| 무엇 | 어디에 | 이유 |
| --- | --- | --- |
| `slop_lint.py` + `tests/` + `templates/` | `WhoSia/C3X` → `research/active/writing_agentic/` | 논문 파이프라인이 도는 저장소 안에서 커밋·CI로 검증 가능. 다른 랩(COLLATZ-X 등)은 파일만 복사. |
| 5역할 프롬프트 + WORKFLOW | Notion `Research OS WRITING` 아래 하위 페이지 `에이전틱 5역할 파이프라인 (v1)` | 사람이 읽고 승인하는 곳. 프롬프트 본문은 저장소가 정본, Notion은 안내·링크. |
| 파일럿 산출물(`docs/research/paper_agentic_pilot_20261224/`) | C3X 저장소 `docs/research/paper_agentic_pilot_20261224/` (초고 진단은 내부 문서) | 수치·줄 번호 인용이 저장소 기준이라 재현 가능. |
| 결과 보고 | Notion C3X 원장(읽기 전용 원칙 — 쓰기는 승인 후) | 기존 C3X 보고 규약. |
