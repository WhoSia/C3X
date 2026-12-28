---
title: "C3X 4축 좌표계 도그푸드 — cross_engine_20261227-043253 160행 · RT-1~RT-4 결과"
project: C3X / XAI 2027
date: 2026-12-27 (Asia/Seoul)
schema: c3x-4axis-dogfood-v1 · script v1.0.0
input_jsonl: cross_engine_20261227-043253.jsonl (160행, sha256 f0e83f4162e7…)
input_meta: cross_engine_20261227-043253_meta.json (sha256 48a351880247…)
---

# C3X 4축 160행 도그푸드

## 0. 먼저 읽을 다섯 줄

- `cross_engine_20261227-043253.jsonl` 160행(16엔진 × 10포지션)에 C3X 4분리 좌표계를 적용해 포지션마다 네 축의 값과 플래그를 따로 기록했고, 같은 10포지션에 역사적 회귀 실패 테스트 RT-1~RT-4를 돌렸다.
- 네 축은 하나의 점수로 접지 않았다(`composite: null`). 축별 값을 먼저 보여 주고 가중치는 사용자가 고른다(C3X §2.3).
- Maia 10티어(1100–2200)는 `MultiPV 1`이라 수별 정책 확률이 기록되어 있지 않다. B축은 티어별 top-1 선택률(`n/10`)과 cp 곡선만 기록하며, 그 값을 확률로 부르지 않는다.
- RT-1은 160행에 기호 라벨이 0건이라 10포지션 CLEAN이고, 1857/1881년 `(!)` 반전은 회귀 테스트가 고정한다. RT-2는 3포지션에서 TRIGGERED다: `XAI2027-FIG1`, `XAI2027-SC2`, `XAI2027-TB2`.
- RT-3은 10포지션에서 라벨을 냈고 RT-4는 8포지션에서 TRIGGERED(포화·정확도 상한·난이도 분리)다. 다섯 검출 포인트(FIG1 · OR2 · SC2 · TB2 · KPK1)는 §5.1에 있다.

## 1. 입력과 재현 명령

| 입력 | 바이트 | SHA-256 | 행/포지션 |
| --- | ---: | --- | --- |
| `cross_engine_20261227-043253.jsonl` | 219,989 | `f0e83f4162e79953d6a308da4a87ddb1285ca62b00c0ccda94309ccc42352643` | 160행 · 10포지션 |
| `cross_engine_20261227-043253_meta.json` | 45,367 | `48a35188024711c0f3eea534138a88acfbd9bf801c4c5175208be3deb6438d0c` | 16엔진 · 10포지션 |

```bash
python3 c3x_rt_and_4axis.py dogfood \
  --jsonl work/xai2027_draft4_en_kr_20261227/evidence/cross_engine_20261227-043253.jsonl \
  --meta  work/xai2027_draft4_en_kr_20261227/evidence/cross_engine_20261227-043253_meta.json \
  --seeds work/c3x_commentary_seeds_20261227/C3X_COMMENTARY_SEEDS.md \
  --out-json evidence/dogfood_160row.json --out-md C3X_4AXIS_160ROW_DOGFOOD.md
```

## 2. 4분리 좌표계 스키마와 선행 연구 대조

| 축 | 묻는 질문 | 이 프로토타입의 측정 필드 | Zaidi (2024) | Kim et al. (2025) | Classification V2 |
| --- | --- | --- | --- | --- | --- |
| `objective_strength` | 엔진 기준에서 이 수는 얼마나 좋은가 | `consensus_bestmove`, `consensus_rate`, `family_unanimous`, `second_line_ep_loss_median`, `second_line_ep_bin` | lc0·Maia 승률 평가 + 'best move' 이진 특징(트리 10개) | Stockfish 8 개념 점수 21개 + Leela T78 값 표현 | Expected Points 손실: Best 0.00 · Excellent 0.02 · Good 0.05 · Inaccuracy 0.10 · Mistake 0.20 · Blunder 1.00 |
| `human_difficulty` | 사람이 이 수를 찾기 얼마나 어려운가 | `tier_curve`, `tier_support_count`, `tier_support_rate`, `maia_majority_move`, `zaidi_masking_caution` | Maia 승률 마스킹 ablation(+0.02554, p<0.001): Maia가 낮게 볼수록 사람은 탁월하다 느낌 | 사람 평가자 5명(평균 1776)의 품질 평가와는 별개 축 | Tricky(내 레이팅 상대가 못 찾을 위협): 사람 확률을 분류에 끌어들임 |
| `counterfactual_uniqueness` | 다른 합법 수와 비교해 이 수가 유일한가 | `best_second_gap_cp_by_engine`, `gap_cp_median`, `tie_engines`, `lc0_tree_dispersion`, `scale_inversion_warnings` | '최선수 여부' + 6종 서브트리 22특징(분기 형태) | 다루지 않음(해설 5개 방법의 품질 비교) | Great Move('only good move') + Brilliant의 '기물 희생' 조건(동률 최선수 중 희생한 쪽만 !!) |
| `semantic_grounding` | 왜 이 수가 좋은지 말로 설명할 때 근거가 검증되는가 | `focus_moves_legal`, `focus_reply_check`, `concept_tags`, `seed_alignment`, `kim_2025_dimensions` | 없음(라벨은 Lichess 사용자 주석, 해설 생성 없음) | GCC-Eval 4차원(relevance·completeness·clarity·fluency) + CCC 개념 벡터 | 해설 없음(수 분류만 제공) |

- 합성 금지 규칙(C3X §2.3): `composite`는 모든 포지션에서 `null`이고, B축(Maia·난이도)과 C축(유일성)을 A축(객관 강도)의 하위 항목으로 넣지 않는다. D축 문장은 A·B·C 값에서 자동으로 따라오지 않는다.
- EP 손실은 각 엔진의 1선 Win%와 2선 Win%의 차이(0–1)이며, Classification V2 구간(`best` 0.00 · `excellent` 0.02 · `good` 0.05 · `inaccuracy` 0.10 · `mistake` 0.20 · `blunder` 1.00)으로 이름을 붙였다.
- `second_line_ep_loss_median`은 강한 6엔진의 2선 EP 손실 중앙값, `gap_cp_median`은 강한 6엔진의 1선−2선 cp 격차 중앙값이다.

## 3. 10포지션 4축 요약

| 포지션 | A. 합의 수(표·계통) | A. 2선 EP 손실(구간) | B. Maia 지지 | C. 1–2선 격차 중앙(cp) | C. 동률·트리 분산·척도 경고 | D. 초점 수·응수 합법성 | D. 개념 태그 |
| --- | --- | --- | ---: | ---: | --- | --- | --- |
| `XAI2027-FIG1` | `h2h3` (6/6표 · 계통 3/3) | 0.058 (inaccuracy) | 0/10 (0) | 63.5 | 동률 0 · Lc0 분산 LOW | 초점 수 3/3 합법 · 응수 역할 reply_after_focus | figure_1, archived_ban_test |
| `XAI2027-SC1` | `c4d3` (6/6표 · 계통 3/3) | 0.035 (good) | 3/10 (0.3) | 89.5 | 동률 0 · Lc0 분산 HIGH | 초점 수 2/2 합법 · 응수 역할 reply_after_focus · 초점 수가 응수를 막음 | strong_control |
| `XAI2027-SC2` | `c6a5` (3/6표 · 계통 2/3) | 0.015 (excellent) | 6/10 (0.6) | 16 | 동률 1 · Lc0 분산 LOW · cp_sign_divergence_across_families | 초점 수 2/2 합법 · 응수 역할 root_alternative | strong_control |
| `XAI2027-OR1` | `e7e6` (6/6표 · 계통 3/3) | 0.09 (inaccuracy) | 10/10 (1) | 111.5 | 동률 0 · Lc0 분산 LOW | 초점 수 1/1 합법 · 응수 역할 reply_after_focus | single_reply_claim |
| `XAI2027-OR2` | `f6e4` (4/6표 · 계통 2/3) | 0.063 (inaccuracy) | 0/10 (0) | 79 | 동률 0 · Lc0 분산 LOW | 초점 수 1/1 합법 · 응수 역할 reply_after_focus | single_reply_claim |
| `XAI2027-OR3` | `g4g5` (6/6표 · 계통 3/3) | 0.399 (blunder) | 5/10 (0.5) | 611 | 동률 0 · Lc0 분산 LOW · cp_scale_divergence_x13.3 | 초점 수 1/1 합법 | single_reply_claim, only_winning_move_claim |
| `XAI2027-KPK1` | `c2c4` (6/6표 · 계통 3/3) | 0 (best) | 10/10 (1) | -4179 (cp만) | 동률 0 · Lc0 분산 HIGH · negative_gap:Lc0-v0.33.0-rc0-dnnl · negative_gap:Lc0-onnx-dml | 초점 수 2/2 합법 · 응수 역할 reply_after_focus · 초점 수가 응수를 막음 | endgame_book |
| `XAI2027-TB1` | `g6g7` (6/6표 · 계통 3/3) | 0.153 (mistake) | 6/10 (0.6) | 338 | 동률 0 · Lc0 분산 HIGH · TABLEBASE_NON_ALONE_CP_GAP_CONFLICT | 초점 수 2/2 합법 | tablebase_non_alone |
| `XAI2027-TB2` | `d7e8` (4/6표 · 계통 3/3) | 0.001 (excellent) | 0/10 (0) | 4 | 동률 3 · Lc0 분산 HIGH · cp_scale_divergence_x16.9 | 초점 수 2/2 합법 | tablebase_non_alone |
| `XAI2027-TB3` | `d4b5` (6/6표 · 계통 3/3) | 0.094 (inaccuracy) | 0/10 (0) | 317 | 동률 0 · Lc0 분산 HIGH · TABLEBASE_NON_ALONE_CP_GAP_CONFLICT | 초점 수 5/5 합법 | tablebase_non_alone |

## 4. 축별 상세

### 4.1 A축 — objective_strength

| 포지션 | 합의 수 | 표 | 계통 일치(stockfish/lc0/komodo) | 1선 cp 중앙 | 2선 EP 손실 중앙 | 구간 | 경계 점수 행 | 메이트 엔진 | 플래그 |
| --- | --- | ---: | --- | ---: | ---: | --- | ---: | ---: | --- |
| `XAI2027-FIG1` | `h2h3` | 6/6 | ✓/✓/✓ | 35 | 0.058 | inaccuracy | 2 | 0 | BOUNDED_SCORE_PRESENT |
| `XAI2027-SC1` | `c4d3` | 6/6 | ✓/✓/✓ | 487 | 0.035 | good | 0 | 0 | — |
| `XAI2027-SC2` | `c6a5` | 3/6 | ✓/✓/✗ | -16 | 0.015 | excellent | 2 | 0 | SPLIT_CONSENSUS, BOUNDED_SCORE_PRESENT |
| `XAI2027-OR1` | `e7e6` | 6/6 | ✓/✓/✓ | -145 | 0.09 | inaccuracy | 2 | 0 | BOUNDED_SCORE_PRESENT |
| `XAI2027-OR2` | `f6e4` | 4/6 | ✓/✓/✓ | 264.5 | 0.063 | inaccuracy | 1 | 0 | SPLIT_CONSENSUS, BOUNDED_SCORE_PRESENT |
| `XAI2027-OR3` | `g4g5` | 6/6 | ✓/✓/✓ | 611 | 0.399 | blunder | 0 | 0 | — |
| `XAI2027-KPK1` | `c2c4` | 6/6 | ✓/✓/✓ | 1398.5 | 0 | best | 0 | 4 | MATE_SCORE_PRESENT |
| `XAI2027-TB1` | `g6g7` | 6/6 | ✓/✓/✓ | 796.5 | 0.153 | mistake | 0 | 0 | — |
| `XAI2027-TB2` | `d7e8` | 4/6 | ✗/✗/✓ | 533.5 | 0.001 | excellent | 0 | 0 | SPLIT_CONSENSUS |
| `XAI2027-TB3` | `d4b5` | 6/6 | ✓/✓/✓ | 779 | 0.094 | inaccuracy | 1 | 0 | BOUNDED_SCORE_PRESENT |

- `1선 cp 중앙`은 엔진 계통마다 cp 척도가 달라 값 비교를 하지 않는다. 같은 수의 cp가 계통마다 3–17배 달라지는 사례가 C축 경고로 잡힌다.

### 4.2 B축 — human_difficulty (Maia 10티어 1100–2200, MultiPV 1)

| 포지션 | 1100 | 1200 | 1300 | 1400 | 1500 | 1600 | 1700 | 1800 | 1900 | 2200 | 합의 수 지지 | 최빈 수 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | --- |
| `XAI2027-FIG1` | `a2a4` | `a2a4` | `a2a4` | `a2a4` | `a2a4` | `a2a3` | `a2a4` | `a2a4` | `a2a4` | `a2a4` | 0/10 | `a2a4` (9) |
| `XAI2027-SC1` | `c4b5` | `c4b5` | `c4b5` | `c4b5` | `c4b5` | `c4d3` | `c4b5` | `a1c1` | `c4d3` | `c4d3` | 3/10 | `c4b5` (6) |
| `XAI2027-SC2` | `f7f6` | `f7f6` | `f7f6` | `f7f6` | `c6a5` | `c6a5` | `c6a5` | `c6a5` | `c6a5` | `c6a5` | 6/10 | `c6a5` (6) |
| `XAI2027-OR1` | `e7e6` | `e7e6` | `e7e6` | `e7e6` | `e7e6` | `e7e6` | `e7e6` | `e7e6` | `e7e6` | `e7e6` | 10/10 | `e7e6` (10) |
| `XAI2027-OR2` | `h5g4` | `h5g4` | `h5g4` | `h5g4` | `h5g4` | `f8c8` | `h5g4` | `h5g4` | `f8c8` | `f8b8` | 0/10 | `h5g4` (7) |
| `XAI2027-OR3` | `h4g5` | `g4g5` | `h4g5` | `h4g5` | `g4g5` | `h4g5` | `g4g5` | `h4g5` | `g4g5` | `g4g5` | 5/10 | `g4g5` (5) |
| `XAI2027-KPK1` | `c2c4` | `c2c4` | `c2c4` | `c2c4` | `c2c4` | `c2c4` | `c2c4` | `c2c4` | `c2c4` | `c2c4` | 10/10 | `c2c4` (10) |
| `XAI2027-TB1` | `g6g7` | `g6g7` | `g6g7` | `g6g7` | `g6g7` | `d3c4` | `d3f5` | `d3c4` | `d3c4` | `g6g7` | 6/10 | `g6g7` (6) |
| `XAI2027-TB2` | `d7e7` | `d7e7` | `d7e7` | `d7e7` | `d7e7` | `d7e7` | `d7e7` | `d7e7` | `d7e7` | `d7e7` | 0/10 | `d7e7` (10) |
| `XAI2027-TB3` | `b7b8q` | `b7b8q` | `d4c6` | `c8d7` | `b7b8q` | `d4c6` | `b7b8q` | `b7b8q` | `b7b8q` | `b7b8q` | 0/10 | `b7b8q` (7) |

- `XAI2027-FIG1`: 합의 수 `h2h3`을 고른 Maia 티어 0/10. 최저 지지 티어 없음 · 최빈 수 `a2a4` 9/10.
- `XAI2027-OR2`: 합의 수 `f6e4`을 고른 Maia 티어 0/10. 최저 지지 티어 없음 · 최빈 수 `h5g4` 7/10.
- `XAI2027-TB2`: 합의 수 `d7e8`을 고른 Maia 티어 0/10. 최저 지지 티어 없음 · 최빈 수 `d7e7` 10/10.
- `XAI2027-TB3`: 합의 수 `d4b5`을 고른 Maia 티어 0/10. 최저 지지 티어 없음 · 최빈 수 `b7b8q` 7/10.
- `tier_support_rate`는 10티어의 top-1 선택률이다. Maia가 `go nodes 1`이라 정책 사전의 최빈 수만 내고 탐색하지 않았으며, 수별 정책 확률은 JSONL에 저장되어 있지 않다.
- Zaidi (2024) 주의: Maia 승률을 가린 뒤 분류 점수가 평균 +0.02554 (sd 0.0471, n=4057, p<0.001) 올랐다. Maia 지지가 낮다는 사실만으로 탁월수를 주장하지 않는다.

### 4.3 C축 — counterfactual_uniqueness

| 포지션 | SF19 | SFdev | Lc0-CPU | Lc0-GPU | Dragon | K13.02 | 중앙(cp) | 동률 엔진 | 유일성 결과 | 경고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |
| `XAI2027-FIG1` | 49 | 54 | 72 | 98 | 78 | 55 | 63.5 | — | UNIQUE_BY_CP_GAP | — |
| `XAI2027-SC1` | 69 | 56 | 261 | 110 | 163 | 16 | 89.5 | — | UNIQUE_BY_CP_GAP | — |
| `XAI2027-SC2` | 19 | 13 | 19 | 0 | 22 | 7 | 16 | Lc0-onnx-dml | TIE_PRESENT | cp_sign_divergence_across_families |
| `XAI2027-OR1` | 241 | 198 | 117 | 106 | 92 | 92 | 111.5 | — | UNIQUE_BY_CP_GAP | — |
| `XAI2027-OR2` | 180 | 187 | 98 | 60 | 15 | 17 | 79 | — | SPLIT | — |
| `XAI2027-OR3` | 723 | 499 | 62 | 86 | 818 | 988 | 611 | — | UNIQUE_BY_TRUTH_ONLY_WINNING | cp_scale_divergence_x13.3 |
| `XAI2027-KPK1` | mate+1 | mate+1 | -8066 | -292 | mate+1 | mate+2 | -4179 (cp 엔진만) | — | UNIQUE_BY_CP_GAP | negative_gap:Lc0-v0.33.0-rc0-dnnl, negative_gap:Lc0-onnx-dml |
| `XAI2027-TB1` | 189 | 304 | 372 | 547 | 259 | 708 | 338 | — | TABLEBASE_NON_ALONE | TABLEBASE_NON_ALONE_CP_GAP_CONFLICT |
| `XAI2027-TB2` | 0 | 0 | 0 | 18 | 8 | 147 | 4 | SF19, SF-dev-20261226, Lc0-v0.33.0-rc0-dnnl | TIE_PRESENT | cp_scale_divergence_x16.9 |
| `XAI2027-TB3` | 238 | 309 | 83 | 427 | 325 | 540 | 317 | — | TABLEBASE_NON_ALONE | TABLEBASE_NON_ALONE_CP_GAP_CONFLICT |

| 포지션 | Lc0 CPU 최선수 | Lc0 GPU 최선수 | 일치 | 1선 cp 차 | 격차 차 | 분산 수준 |
| --- | --- | --- | --- | ---: | ---: | --- |
| `XAI2027-FIG1` | `h2h3` | `h2h3` | True | 4 | 26 | LOW |
| `XAI2027-SC1` | `c4d3` | `c4d3` | True | 315 | 151 | HIGH |
| `XAI2027-SC2` | `a8c8` | `a8c8` | True | 11 | 19 | LOW |
| `XAI2027-OR1` | `e7e6` | `e7e6` | True | 4 | 11 | LOW |
| `XAI2027-OR2` | `f6e4` | `f6e4` | True | 14 | 38 | LOW |
| `XAI2027-OR3` | `g4g5` | `g4g5` | True | 20 | 24 | LOW |
| `XAI2027-KPK1` | `c2c4` | `c2c4` | True | 823 | 7774 | HIGH |
| `XAI2027-TB1` | `g6g7` | `g6g7` | True | 271 | 175 | HIGH |
| `XAI2027-TB2` | `d7e7` | `d7e8` | False | 64 | 18 | HIGH |
| `XAI2027-TB3` | `d4b5` | `d4b5` | True | 332 | 344 | HIGH |
- `XAI2027-KPK1`: 중앙(cp) -4179는 mate 4행을 뺀 cp 2행만의 중앙값이다.
- **정정 (2026-12-28, Claude).** 위 표의 `XAI2027-KPK1` 판정 `UNIQUE_BY_CP_GAP`는 틀렸다. 강한 엔진 4개는 1선·2선이 모두 메이트이고, Lc0 2행은 2선 cp가 1선보다 높아서 "1선만 통한다"를 보인 엔진이 하나도 없다. 지금 코드는 `CP_GAP_NOT_ESTABLISHED`를 낸다(강한 6엔진 모두 양의 cp 격차가 있어야 `UNIQUE_BY_CP_GAP`). 같은 수정에서 승·패가 갈리는 메이트 두 선의 격차 부호, 보관 격차 비율과 동률 판정에 메이트 수가 cp처럼 섞이던 것을 고쳤다. 같은 입력(SHA-256 f0e83f41…)을 다시 돌리면 10포지션에서 바뀌는 값은 이 판정 하나다. 표의 다른 값은 그대로다.

- cp 격차가 0인 엔진이 있는 포지션(TB2 3대, SC2 1대)은 동률 최선수로 표시했다.
- KPK1의 Lc0 두 백엔드는 2선 cp가 1선보다 크다(CPU 1,810 → 9,876 · GPU 987 → 1,279). cp 척도를 계통 간에 비교하지 않는 근거다.
- 테이블베이스 비단일(non-alone) 포지션 TB1·TB3은 cp 격차가 100–700 cp로 커도 테이블베이스는 여러 수가 같은 승리라 `TABLEBASE_NON_ALONE_CP_GAP_CONFLICT`를 붙였다.

### 4.4 D축 — semantic_grounding

| 포지션 | 초점 수 합법 | 초점 응수 | 응수 역할(Root / 합법인 초점 수 수) | 개념 태그 | 씨드 정렬 | Kim 4차원 |
| --- | --- | --- | --- | --- | --- | --- |
| `XAI2027-FIG1` | `h2h3` h3, `a2a4` a4, `b2b3` b3 | `f6g4` root=불법 | h2h3:✓, a2a4:✓, b2b3:✓ | figure_1, archived_ban_test | 0/75 | CONTEXT NULL · NOT_MEASURED_NO_COMMENTARY_TEXT |
| `XAI2027-SC1` | `c4d3` Bd3, `c4e2` Be2 | `g7g6` root=불법 | c4d3:✗, c4e2:✓ | strong_control | 0/75 | CONTEXT NULL · NOT_MEASURED_NO_COMMENTARY_TEXT |
| `XAI2027-SC2` | `c6a5` Na5, `c5a4` Na4 | `c5e4` root=합법 | c6a5:✗, c5a4:✗ | strong_control | 0/75 | CONTEXT NULL · NOT_MEASURED_NO_COMMENTARY_TEXT |
| `XAI2027-OR1` | `d8d5` Qd5 | `h1h4` root=불법 | d8d5:✓ | single_reply_claim | 0/75 | CONTEXT NULL · NOT_MEASURED_NO_COMMENTARY_TEXT |
| `XAI2027-OR2` | `f8e8` Rfe8 | `c4d3` root=불법 | f8e8:✓ | single_reply_claim | 0/75 | CONTEXT NULL · NOT_MEASURED_NO_COMMENTARY_TEXT |
| `XAI2027-OR3` | `g4g5` g5 | — | — | single_reply_claim, only_winning_move_claim | 0/75 | CONTEXT NULL · NOT_MEASURED_NO_COMMENTARY_TEXT |
| `XAI2027-KPK1` | `b5c6` Kc6, `b5c5` Kc5 | `e4d4` root=불법 | b5c6:✓, b5c5:✗ | endgame_book | 0/75 | CONTEXT NULL · NOT_MEASURED_NO_COMMENTARY_TEXT |
| `XAI2027-TB1` | `g6g7` g7, `b5b6` b6 | — | — | tablebase_non_alone | 0/75 | CONTEXT NULL · NOT_MEASURED_NO_COMMENTARY_TEXT |
| `XAI2027-TB2` | `d7e8` Ke8, `d7e7` Ke7 | — | — | tablebase_non_alone | 0/75 | CONTEXT NULL · NOT_MEASURED_NO_COMMENTARY_TEXT |
| `XAI2027-TB3` | `d4b5` Nb5, `d4f3` Nf3, `d4f5` Nf5, `c8d7` Kd7, `c8d8` Kd8 | — | — | tablebase_non_alone | 0/75 | CONTEXT NULL · NOT_MEASURED_NO_COMMENTARY_TEXT |

- Kim et al. (2025) GCC-Eval의 relevance·completeness·clarity·fluency 네 차원은 이 10포지션에 대한 해설 문장이 없어 모두 `null`이다. 근거 기록만 있고 문장이 없다는 뜻을 `NOT_MEASURED_NO_COMMENTARY_TEXT`로 남겼다.
- SC1의 초점 응수 `g7g6`은 `c4e2` 뒤에는 합법이고 `c4d3`(Bd3) 뒤에는 불법이다(비숍이 g6를 막는다). KPK1의 `e4d4`는 `b5c6`(Kc6) 뒤에는 합법이고 `b5c5`(Kc5) 뒤에는 불법이다(킹이 d4를 지킨다). 두 경우 모두 `FOCUS_REPLY_GUARDED_BY_FOCUS_MOVE`로 표시했다.

## 5. RT-1~RT-4 결과 (10포지션)

| 포지션 | RT-1 | RT-2 | RT-3 | RT-4 |
| --- | --- | --- | --- | --- |
| `XAI2027-FIG1` | CLEAN | TRIGGERED · archived_depth_below_floor; archived_gap_shrinks_at_deeper_search | BRILLIANT_CANDIDATE_NON_SACRIFICE [TRIGGERED] · non_sacrifice_brilliant_candidate | CLEAN |
| `XAI2027-SC1` | CLEAN | CLEAN | BRILLIANT_CANDIDATE_NON_SACRIFICE [TRIGGERED] · non_sacrifice_brilliant_candidate | TRIGGERED · win_percent_or_cp_saturation |
| `XAI2027-SC2` | CLEAN | TRIGGERED · depth_inversion_near_tie:komodo | NOT_BRILLIANT_TIE_BLOCKED [TRIGGERED] · tie_best_no_unique; human_difficulty_low | TRIGGERED · accuracy_ceiling |
| `XAI2027-OR1` | CLEAN | CLEAN | NOT_BRILLIANT_EASY_FOR_HUMANS [TRIGGERED] · human_difficulty_low | TRIGGERED · accuracy_difficulty_decoupling |
| `XAI2027-OR2` | CLEAN | CLEAN | BRILLIANT_CANDIDATE_CONTESTED [TRIGGERED] · capture_preference_split | CLEAN |
| `XAI2027-OR3` | CLEAN | CLEAN | NOT_BRILLIANT_EASY_FOR_HUMANS [TRIGGERED] · human_difficulty_low | TRIGGERED · win_percent_or_cp_saturation |
| `XAI2027-KPK1` | CLEAN | CLEAN | NOT_BRILLIANT_ALREADY_WINNING [TRIGGERED] · already_winning; human_difficulty_low | TRIGGERED · win_percent_or_cp_saturation; accuracy_ceiling; accuracy_difficulty_decoupling |
| `XAI2027-TB1` | CLEAN | CLEAN | NOT_BRILLIANT_NON_ALONE_BY_TABLEBASE [TRIGGERED] · tablebase_non_alone; human_difficulty_low | TRIGGERED · win_percent_or_cp_saturation |
| `XAI2027-TB2` | CLEAN | TRIGGERED · depth_inversion_tie:stockfish; depth_inversion_tie:lc0 | NOT_BRILLIANT_TIE_BLOCKED [TRIGGERED] · tie_best_no_unique; tablebase_non_alone | TRIGGERED · accuracy_ceiling; accuracy_difficulty_decoupling |
| `XAI2027-TB3` | CLEAN | CLEAN | NOT_BRILLIANT_NON_ALONE_BY_TABLEBASE [TRIGGERED] · tablebase_non_alone | TRIGGERED · accuracy_difficulty_decoupling |

| RT | CLEAN | TRIGGERED | 고정하는 역사적 실패 |
| --- | ---: | ---: | --- |
| RT-1 | 10 | 0 | 1881년 이전 `(!)` = blunder, 1881년 이후 `(!)` = best move |
| RT-2 | 7 | 3 | Brilliant v1: 엔진이 늦게 찾은 수를 탁월수로 부름 |
| RT-3 | 0 | 10 | Brilliant v2: 동률 최선 수 중 희생한 쪽만 `!!` |
| RT-4 | 2 | 8 | Lichess Accuracy 포화(−4.6 → −26.5 cp가 mistake 하나)와 난이도 미반영 |

### 5.1 검출 포인트 다섯 곳

- **FIG1**: RT-2가 보관 깊이 [12, 13, 14, 15]의 격차 중앙 101.5 cp와 160행 1–2선 격차 중앙 63.5 cp의 비율 0.626을 잡아 `archived_depth_below_floor`·`archived_gap_shrinks_at_deeper_search`를 붙였다. RT-3은 합의 `17.h3`(6/6, 계통 3/3)이 Maia 0/10, 동률 없음, 승률 중앙 53.22%, 캡처 아님의 세 조건을 채워 `BRILLIANT_CANDIDATE_NON_SACRIFICE`로 분류했다.
- **OR2**: RT-3이 합의 `20...Ne4`(4/6)와 Stockfish 두 빌드의 `20...hxg4`(2/6, 캡처) 갈림을 `capture_preference_split`으로 잡고 `BRILLIANT_CANDIDATE_CONTESTED`로 분류했다. 거의 최선 비율 0.6667, Maia 지지 0.0, 캡처 여부 False, 1–2선 격차 중앙 79 cp.
- **SC2**: RT-3이 동률 엔진 Lc0-onnx-dml(격차 0)을 근거로 `NOT_BRILLIANT_TIE_BLOCKED`를 반환했다. 합의 수 `c6a5`는 3/6표에 그쳤고 1–2선 격차 중앙은 16 cp, Lc0 분산은 LOW, cp 부호가 계통 사이에서 갈려 `cp_sign_divergence_across_families`가 붙었다.
- **TB2**: RT-2가 Stockfish 계통 깊이 38 대 48에서 서로 다른 수(`Ke8` 대 `Ke7`)를 고르고 두 격차가 0인 `depth_inversion_tie:stockfish`와 Lc0 `depth_inversion_tie:lc0`를 잡았다. RT-3은 동률 엔진 SF19, SF-dev-20261226, Lc0-v0.33.0-rc0-dnnl으로 `NOT_BRILLIANT_TIE_BLOCKED`, RT-4는 Accuracy 상한 엔진 SF19, SF-dev-20261226, Lc0-v0.33.0-rc0-dnnl로 `accuracy_ceiling`을 붙였다. cp 척도 경고는 cp_scale_divergence_x16.9이다.
- **KPK1**: RT-3이 승률 중앙 100%와 Maia 10/10을 근거로 `NOT_BRILLIANT_ALREADY_WINNING`을 반환했다. RT-4는 포화 엔진 6/6, `negative_gap` 경고 negative_gap:Lc0-v0.33.0-rc0-dnnl, negative_gap:Lc0-onnx-dml, 1선 mate 15 대 2선 mate 16의 1수 차를 기록했다.

### 5.2 RT-4 포화·분리 상세

- 역사적 쌍 재생: cp -4.6 → -26.5(하락 21.9 cp)는 Win% 49.58 → 47.56(차 2.01 pt), Accuracy 91.34%로 접힌다. cp 하락 21.9가 승률 2 pt로 뭉개지는 구간이라 `cp_saturation` 플래그를 고정했다.
- 포화 기준: |cp| ≥ 950(d(Win%)/d(cp) < 0.01 pt/cp) 또는 Win% ≥ 99, Accuracy ≥ 99.9.
- `XAI2027-SC1`: 포화 엔진 Lc0-v0.33.0-rc0-dnnl · Accuracy 상한 엔진 — · Accuracy 중앙값 85.36.
- `XAI2027-SC2`: 포화 엔진 — · Accuracy 상한 엔진 Lc0-onnx-dml · Accuracy 중앙값 93.62.
- `XAI2027-OR3`: 포화 엔진 Komodo-13.02 · Accuracy 상한 엔진 — · Accuracy 중앙값 15.24.
- `XAI2027-KPK1`: 포화 엔진 SF19, SF-dev-20261226, Lc0-v0.33.0-rc0-dnnl, Lc0-onnx-dml, Komodo-Dragon, Komodo-13.02 · Accuracy 상한 엔진 SF19, SF-dev-20261226, Lc0-v0.33.0-rc0-dnnl, Lc0-onnx-dml, Komodo-Dragon, Komodo-13.02 · Accuracy 중앙값 100.0.
- `XAI2027-TB1`: 포화 엔진 Komodo-13.02 · Accuracy 상한 엔진 — · Accuracy 중앙값 52.7.
- `XAI2027-TB2`: 포화 엔진 — · Accuracy 상한 엔진 SF19, SF-dev-20261226, Lc0-v0.33.0-rc0-dnnl · Accuracy 중앙값 99.39.

| 분리 쌍 | A 포지션 Accuracy 중앙 | B 포지션 Accuracy 중앙 | 차 | Maia 지지 차 |
| --- | ---: | ---: | ---: | ---: |
| `XAI2027-OR1` ↔ `XAI2027-TB3` | 66.48 | 65.87 | 0.61 | 1.0 (1 대 0) |
| `XAI2027-KPK1` ↔ `XAI2027-TB2` | 100 | 99.39 | 0.61 | 1.0 (1 대 0) |

- `accuracy_difficulty_decoupling`: 2선 Accuracy 중앙값이 2 pt 이내인데 Maia 지지가 30 pt 이상 다른 쌍이다. 같은 Accuracy가 서로 다른 난이도를 감춘다는 RT-4 경보의 실측 사례다.

## 6. RT-1~RT-4 고정 규칙(코드 요약)

| RT | 함수 | 입력 → 출력 |
| --- | --- | --- |
| RT-1 | `resolve_annotation_label(symbol, year, source)` | `(!)`+연도·출처 → `blunder`(<1881) / `best`(≥1881) / `UNKNOWN`(출처 없음) |
| RT-2 | `rt2_late_discovery(position_id, strong_rows)` | 계통 내 깊이 역전 · 깊이 하한 · 보관 깊이 12–15 격차 대비 → 트리거 |
| RT-3 | `rt3_brilliant_guard(BrilliantConditions)` | 거의 최선 · 사람 난이도 · 유일성(동률·테이블베이스) · 이미 압승 · 희생/포획 → 라벨 |
| RT-4 | `rt4_position_check(strong_rows, maia_present)` · `rt4_historical_probe()` · `rt4_decoupling_pairs(...)` | 포화 엔진 · Accuracy 상한 · 난이도 축 결손 → 트리거 |

## 7. 한계와 미측정

- `cross_engine_20261227-043253.jsonl`은 10개 포지션을 확률 표본으로 뽑은 자료가 아니다. 원고와 증거가 이미 다룬 포지션을 그대로 골랐고, 이 10곳의 비율을 모집단 비율로 읽지 않는다.
- Maia 10티어는 `go nodes 1`이고 `MultiPV 1`이다. B축은 top-1 선택률과 cp 곡선만 측정했고, 수별 정책 확률과 Maia 승률 마스킹은 계산하지 않았다.
- Lc0의 depth(4–14)는 Stockfish·Komodo의 depth(16–65)와 단위가 달라 깊이 비교에서 제외했다.
- cp 절대값은 계통마다 척도가 다르다. 엔진 사이에는 최선수 일치 여부만 비교하고, 1–2선 격차는 엔진 안에서만 읽는다.
- JSONL에는 기물 희생 여부 필드가 없다. RT-3의 `is_sacrifice`는 합법 수 캡처 여부(python-chess `is_capture`)로만 계산했고, 진짜 희생(되잡히는 기물 투입)은 측정하지 않았다.
- 보관 Table 1(깊이 12–15)은 이 160행 3초 탐색으로 다시 재지 않았다. FIG1의 RT-2 비교는 보관 `17.h3 − 17.a4` 격차와 160행 1–2선 격차를 맞세운 근사 비교다.
- 어떤 해설 문장도 생성하지 않았다. D축의 Kim 4차원은 모두 `null`이며, A·B·C 값에서 문장을 자동으로 만들지 않는다.

## 8. 품질 검사

- `unittest test_c3x_rt_and_4axis.py` — 케이스 수는 테스트 실행 결과에 기록한다.
- `slop_gate v1.1.0 --mode paper --strict` — 이 문서 0E/0W.
- `code-rigor v0.2.0 check --strict` — `c3x_rt_and_4axis.py`·`test_c3x_rt_and_4axis.py` 0E/0W.

