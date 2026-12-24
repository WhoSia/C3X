# writing_agentic — AI slop 제거· 연구→논문 5역할 파이프라인 (v1)

Research OS WRITING 4.0을 보완하는 로컬 도구·프롬프트 모음입니다. 표준 라이브러리만 쓰며(`slop_lint.py`), 외부 API나 설치가 필요 없습니다.

- **`slop_lint.py`** — AI slop / 평탄한 문체 / 작업장 용어 누출 검사기 (`.md`, `.tex`, `.txt`, EN·KO·혼용)
  - 7대 탐지: ① 금지어·관용구 ② `A가 아니라 B다` / `not X but Y` ③ 헤지 밀도 ④ 문단 온도·평탄화(Burstiness) ⑤ Cut-Last-Sentence ⑥ 작업장 용어 누출(0건 강제) ⑦ Reverse Outline
  - 수식(`$…$`, `$$…$$`, LaTeX 환경), 코드펜스, 표, 인용, HTML 태그, 링크 URL은 측정 전에 마스킹
- **`templates/`** — 5역할 프롬프트·템플릿
  - `00_PITCH_CARD_TEMPLATE.md` · `01_evidence_packager_prompt.md` + `evidence_pack.schema.json` · `02_steelman_critic_prompt.md` · `03_cold_drafter_prompt.md` · `04_cut_25_pass_prompt.md` · `05_blind_cold_reader_prompt.md` · `WORKFLOW_README.md` · `style_anchor/_README.md`
- **`tests/`** — 단위 테스트 42개 (`test_slop_lint.py` 31 + `test_evidence_pack.py` 11) 및 `validate_evidence_pack.py`
- **첫 파일럿 산출물** — [`docs/research/paper_agentic_pilot_20261224/`](../../../docs/research/paper_agentic_pilot_20261224/) (C3X 초고 2 읽기 전용 진단)

## 사용법

```bash
# 요약 + Reverse Outline
python3 research/active/writing_agentic/slop_lint.py DRAFT.md --outline

# 기계용 JSON + --strict (error가 있으면 exit 1)
python3 research/active/writing_agentic/slop_lint.py DRAFT.md --json report.json --strict

# 논문 전문어 예외 (작업장 용어로 오탐되는 용어)
python3 research/active/writing_agentic/slop_lint.py DRAFT.md --allow-terms 판정

# Reverse Outline 파일 출력
python3 research/active/writing_agentic/slop_lint.py DRAFT.md --outline-file OUTLINE.md

# Evidence pack 스키마 검증 (표준 라이브러리만)
python3 research/active/writing_agentic/tests/validate_evidence_pack.py \
  docs/research/paper_agentic_pilot_20261224/evidence_pack.json
```

## 단위 테스트

```bash
python3 -m unittest discover -s research/active/writing_agentic/tests -v
```

기대 결과: **42 tests OK**. (의도적 slop EN·KO FAIL 검증, 좋은 학술 문단 PASS 검증, 마스킹 안전성, `.tex`, `--strict` 종료코드, JSON 리포트, evidence pack 스키마·템플릿 존재 검증)

## 구성 파일

- `slop_lint.py` — 검사기 (버전 `1.0.0`)
- `tests/test_slop_lint.py`, `tests/test_evidence_pack.py`, `tests/validate_evidence_pack.py`, `tests/fixtures/`
- `templates/` — 5역할 프롬프트·스키마·워크플로 안내
- 파일럿 진단: `docs/research/paper_agentic_pilot_20261224/` (`DIAGNOSIS.md`가 본문)
