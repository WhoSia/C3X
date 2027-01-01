# Hang gate vs fact grounding: four-condition ablation on 12 fixtures and 357 real moves (2027-01-01)

**Sentence for a learner: none.** A deterministic component ablation
([c3x_gate_ablation.py](../../product/c3x_gate_ablation.py)): no external LLM
call and no engine; every verdict comes from python-chess one-ply facts and the
claim guard's deterministic checks on fixed in-memory reports. Base `aaa103b3`.
Conditions: `baseline` (no gate), `hang_gate` (`hang_facts` + `quality_gated`),
`fact_grounding` (claim guard with its hang ABSTAIN rule off, so an ABSTAIN on
`move_hangs` returns to the pre-gate `UNVERIFIABLE keep_labeled`), `combined`
(the live guard + `quality_gated`).

## 1. Coverage layer — 12 phase-cell fixtures, 29 demand cells

| Condition | COVERED cells | GATED | hanging cell still COVERED | middlegame view |
|---|---|---|---|---|
| baseline | 12 | 0 | 1 (M1 `piece_activity`) | COVERED 1 / UNCOVERED 7 |
| hang_gate | 11 | 1 | 0 | GATED 1 / UNCOVERED 7 |
| fact_grounding | 12 | 0 | 1 (M1 `piece_activity`) | COVERED 1 / UNCOVERED 7 |
| combined | 11 | 1 | 0 | GATED 1 / UNCOVERED 7 |

Official per-phase counts stay 4/5, 1/8, 4/8, 3/8 in every condition; only the
separate `quality_gated` view removes M1. Fact grounding alone cannot gate M1:
`rook_reaches_seventh_rank` is a true one-ply fact, so a true fact does not make a
hanging move safe.

## 2. Sentence layer — 10 gold-labelled draft sentences (3 control fixtures)

Gold: 2 hanging plan sentences (EN, KO), 2 false claims (`Rc7 attacks h8.`,
`추천수는 Rc7입니다.` on the honest report), 3 true statements (`Rc7 is a blunder.`
on both reports, `Rc7 attacks b7.`), 3 controls (start, pawn hang -100, equal trade).

| Condition | hanging plan flagged (of 2) | false claim stripped (of 2) | true kept (of 3) | control alarms (of 3) |
|---|---|---|---|---|
| baseline | 0 | 0 | 3 | 0 |
| hang_gate | 2 | 0 | 3 | 0 |
| fact_grounding | 0 | 2 | 3 | 0 |
| combined | 2 | 2 | 3 | 0 |

## 3. Real-move replication — 357 stored moves, coverage gate only

| Condition | positive (of 357) | gated | hanging positive left |
|---|---|---|---|
| baseline | 188 | 0 | 2 |
| hang_gate | 186 | 2 | 0 |
| fact_grounding | N/A (no gold sentence corpus committed) | — | — |
| combined | 186 | 2 | 0 |

## Reading

Each component catches what the other cannot: the hang gate flags plan sentences on
a hanging move and gates the M1 coverage cell, but it does not strip a false factual
claim (`Rc7 attacks h8.`) or a false best-move claim; fact grounding strips both and
keeps all true statements, yet it cannot gate a hanging move whose activity fact is
true. Combined has both effects with no control alarm.

## Limits

- 12 synthetic fixtures, 10 hand-fixed sentences, 357 stored annotated moves: a
  component ablation, not a model evaluation and not a random move sample.
- `fact_grounding` alone is a reconstruction: it removes the hang rule from the live
  guard (pre-Q311 guard behaviour), disclosed in the module docstring.
- Claim-guard reports are in-memory fixtures with hand-set scores (Rc7 -550, Rxc7,
  Ne1); threshold 300 cp only; no history, no engine.
- Reproduce: `PYTHONPATH=product python3 product/c3x_gate_ablation.py`;
  `PYTHONPATH=product python3 -m unittest discover -s product -p "test_c3x_gate_ablation.py"`.
