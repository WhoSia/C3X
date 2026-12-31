# C3X pre-display claim guard (`c3x-claim-guard-v1`) and why ladder

- State: prototype module (`product/c3x_claim_guard.py`) + explanation-order state
  (`product/c3x_why_ladder.py`), wired additively into
  `product/c3x_analysis_application.py` (`report["claim_guard"]`,
  `report["guarded_explanation"]`). Existing `language_status` and
  `model_explanation` fields are unchanged.
- Clean-room note: this implementation was written from a design note only. No
  GPL-3.0 source, templates, phrase packs or data files were copied. It uses
  the Python standard library and `chess` (python-chess), already required by
  C3X.

## What the guard does

The guard runs **before display** on the optional language draft
(`report["model_explanation"]`). It splits the draft into sentences, extracts
deterministic claim predicates from each sentence, verifies them against the
report's own evidence (board via `python-chess`, engine score, candidate list,
replayed main line) and applies one surface action per sentence:

| verdict | action | meaning |
|---|---|---|
| `SUPPORTED` | `keep` | every extracted claim matched the report evidence |
| `REFUTED` | `strip` | at least one claim contradicts the report/board; sentence removed |
| `OVERCLAIMED` | `hedge` | fixed substitution table only; no new chess fact is added |
| `UNVERIFIABLE` | `keep_labeled` | original sentence kept, explicit `label` attached (`UNVERIFIABLE_CLAIM`, `BOUNDED_SCORE`, `MISSING_EVIDENCE`, `VACUOUS_CLAIM`, `UNHEDGEABLE_OVERCLAIM`) |
| `ABSTAIN` | `keep_labeled` | plan/activity sentence about a move whose moved piece hangs next ply for at least `blunder_cp = 300` cp; kept with `label = "BLUNDER_HANGS_ABSTAIN"` and `abstain: true` (no endorsement) |

- `sentences[]` keeps one entry per original sentence. Deletion happens only as
  `action == "strip"`; there is no silent removal.
- `guarded_text` joins kept sentences in order. When every sentence is
  stripped, `guarded_text` falls back to `report["explanation"]` (the
  deterministic `summarize()` output) and `fallback_used` is `True`.
- The guard is fail-open: `guard_explanation` never raises. An internal error
  is stored in `error`, the draft (or the deterministic fallback) stays
  visible, and `residual_error_rate` stays `null`.
- `checked_predicates` is attached per sentence and lists only predicates that
  were actually verified as `SUPPORTED` for that sentence. A refuted sentence
  gets an empty list.

## Claim kinds (prototype scope)

Patterns are deterministic Korean/English regexes; SAN/UCI tokens are resolved
against the report board. Sentences that match no pattern are `UNVERIFIABLE`
(kept with a label).

| kind | example | evidence path | refuted when |
|---|---|---|---|
| `best_move` | "추천수는 Nf3입니다." | `best`, `candidates[0].san` | token resolves to another move |
| `move_legal` | "Ke7은 합법적인 수입니다." | board legal moves | claimed legality differs |
| `capture` | "Nxe5는 e5의 폰을 포획합니다." | `board.is_capture` (+ victim square/piece) | not a capture / victim mismatch |
| `check` | "Rh8+는 체크입니다." | `board.gives_check` | check status differs |
| `mate` / `mate_score` | "Qxf7#는 체크메이트입니다.", "메이트 3" | child board mate / `recommendation_score.mate` | not mate / mate value differs |
| `evaluation_value` | "엔진 평가 +0.88 (착수자 관점)." | `recommendation_score` `{cp,mate,bound}` | value off by > 1cp; bound scores become `BOUNDED_SCORE` |
| `evaluation_sign` | "백이 유리합니다." | `cp` sign with `equal_cp = 50` | sign reversed |
| `candidate_compare` | "Nf3가 e4보다 낫습니다." | `candidates[*].score` | order reversed / unbounded + missing candidate → labeled |
| `material_change` | "기물값이 +1 바뀝니다." | `candidates[0].main.material_delta` | final delta differs / no gain |
| `attack_target` | "d7의 폰에 새 공격선이 생깁니다." | `main.targets`, `shared_plans`, `recurring_targets`, `repeated` | target absent from the report |
| `piece_attacks` | "Nf3는 d4를 공격합니다.", "Rc7 attacks b7." | `board.attacks` after the move | square not attacked |
| `fork` | "Nf3는 d4의 나이트와 e5의 폰을 동시에 공격합니다." | `board.attacks` after the move | not a double attack |
| `pin` | "e2의 나이트는 핀되어 있습니다." | `board.is_pinned` | pin status differs |
| `file_opened` | "exf5는 e-file을 엽니다." | pawns on the file after the move | file still has pawns |
| `bishop_geometry` | "백의 두 비숍은 같은 대각선에 있습니다." | bishop squares (colour/diagonal) | geometry differs |
| `defender_count` | "d5의 흑 폰은 수비자가 하나입니다." | `board.attackers` count | count differs |
| `pawn_direction` | "흑 폰은 위로 전진합니다.", "e4 폰은 e3로 후퇴할 수 있습니다." | pawn direction rules | direction reversed / retreat claimed |
| `center_control` | "Nf3는 중앙을 장악합니다." | `board.attacks` ∩ {d4,e4,d5,e5} | no central square attacked |
| `development` | "Nf3는 나이트를 전개합니다." | operational rule: knight/bishop leaves its home rank | not a developing move |
| `turn_to_move` | "지금은 백의 차례입니다." | `board.turn` | wrong side |
| `coverage_universal` | "모든 응수에서 Nf3가 등장합니다." | `candidates[0].replies` vs `legal_replies` | not in all sampled replies → `REFUTED`; sampled < legal → `OVERCLAIMED` (hedged) |
| `reply_count` | "직후 합법 응수 20개 중 2개를 따로 분석했습니다." | `replies`, `legal_replies` | count mismatch |
| `move_quality` | "Nf3는 최고의 수입니다.", "e4는 블런더입니다." | `best`, candidate scores (`blunder_cp = 300`); board hang fact `_hang_info` | not best / drop below threshold and no >=300 cp board hang |
| `move_hangs` | "Rc7 activates the rook on the seventh rank." | board one-ply fact `_hang_info` (opponent capture of the moved piece, best immediate recapture) | `ABSTAIN` when the moved piece hangs for >=300 cp; only added to sentences with no other deterministic claim |
| `obligation` | "White must play Nf3.", "이 수는 반드시 두어야 합니다." | none (no forced-evidence field) | always `OVERCLAIMED`, hedged |
| `strategic_intent` | "백의 의도는 킹사이드 공격입니다." | none | always `UNVERIFIABLE` (kept + labeled) |
| `vacuous` | "이 수는 좋은 수입니다." | none | `VACUOUS` → kept with `VACUOUS_CLAIM` |
| `tactical_label` | "이 수는 포크입니다." (no geometry) | none | `UNVERIFIABLE` (kept + labeled) |

Thresholds are exposed as `THRESHOLDS` (not magic numbers): `equal_cp = 50`,
`blunder_cp = 300`, `eval_tolerance_cp = 1`, `material_tolerance_cp = 1`.

**Blunder hangs (2027-01-01).** A report that itself recommends a hanging move
(gap 0) no longer gets the true sentence "Rc7 is a blunder." stripped: the
`move_quality` negative check falls back to the engine-free board fact
`_hang_info` (after 1.Rc7 ...Rxc7 loses the rook for nothing, -500 cp). The
same fact adds `move_hangs` (`ABSTAIN`, `BLUNDER_HANGS_ABSTAIN`) to plan and
activity sentences with no other deterministic claim; a pawn loss (-100 cp)
stays below the 300 cp threshold. Tests: `product/test_c3x_claim_guard_hangs.py`.
`move_legal`, `capture`, `check` overlap with the R4 symbolic atom vocabulary
(`legal_move`, `move_is_capture`, `move_gives_check`).

## Hedging (fixed table only)

`OVERCLAIMED` sentences are rewritten by a fixed substitution table
(`_HEDGE_RULES` in the module), for example `must` → `should`,
`반드시 두어야 합니다` → `두는 편이 좋습니다`, `유일한 수` → `추천수`,
`모든 응수에서` → `조사한 응수 N개 중 M개에서`. If no rule applies, the
sentence is **not** rewritten: it is downgraded to `UNVERIFIABLE` with
`label = "UNHEDGEABLE_OVERCLAIM"`.

## Residual error rate — honest measurement protocol

`residual_error_rate` is **`null` everywhere until measured**. The guard's
accuracy is not asserted here and no percentage appears in code, tests or
docs.

Runtime ledger: when `log_path` is provided, one JSONL line
(`c3x-claim-guard-log-v1`) is appended per guard call with counts, SHA-256
digests of stripped/hedged/labeled sentences, `input_sha256`, `report_sha256`,
model context, `residual_error_rate: null`, `residual_protocol_version:
"UNMEASURED"`. Original text is not stored unless the owner passes
`keep_text_in_log=True`. A log write error never blocks display (it is stored
in `log_error`).

Measurement steps (to be run before quoting any reduction):

1. Sample a blind bundle of drafts not used for development (e.g. 30–100
   positions), pre-fixing model, prompt and date.
2. Independently label each sentence before and after the guard as "contains a
   refutable false claim / not" without showing the labeler the guard verdict.
3. Report `false_claim_rate_before`, `false_claim_rate_after`, denominators
   and a Wilson/paired-bootstrap 95% interval.
4. Publish the residual number alongside the limits below. Never claim
   "zero hallucination" or a percentage before this step.

## Limits

- Pattern-based extraction can miss paraphrases, complex clauses and pronouns.
  Missed claims stay `UNVERIFIABLE` (kept and labeled), never silently removed.
- Verification covers only the supplied report. It does not re-run the engine,
  does not certify chess truth beyond report evidence, and does not verify a
  learner benefit.
- Board facts (`piece_attacks`, `pin`, `fork`, `center_control`, `development`)
  are computed against the report root position; claims about deeper plies
  beyond the report's `main`/`replies` evidence are not verified.
- `development` is an operational proxy (a knight or bishop leaving its home
  rank), not a judgement of strategic quality.
- Only the fixed hedge table may rewrite a sentence; over-correction is
  avoided by downgrading unlisted overclaims to `UNVERIFIABLE`.

## Why ladder (`c3x-why-ladder-v1`)

`product/c3x_why_ladder.py` is a topic-pinned six-tier explanation-order
state: `DIRECT_CAUSAL → COUNTERFACTUAL_PROOF → BOARD_GEOMETRY →
MASTER_PRINCIPLE → CORE_MECHANICS_MATH → FIRST_PRINCIPLES_CCT`. It tracks
`root_topic`, monotone `explained_tiers` (no tier is explained twice),
`why_exhausted`, `next_tier`, `suggested_next`, and a `check_deferred` flag
that turns Tier 1 into check-evasion wording (`tier1_mode =
"check_evasion"`).

The ladder is an explanation order only. It is **separated from the R25
evidence-level authority**: every step reports `tier_is_evidence_level:
false` and echoes the unchanged `r25_level`; only the explicit R25 setter
changes it. Walking all six tiers never upgrades the evidence grade.
