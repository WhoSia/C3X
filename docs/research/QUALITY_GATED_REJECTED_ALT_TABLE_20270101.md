# Quality-gated coverage and rejected-alternative facts: quantitative table (2027-01-01)

**Sentence for a learner: none.** A check of the checker; base `aaa103b3`, live re-run
on 2027-01-01, no engine, no new data. Companion notes:
[BLUNDER_HANGS_GATE](BLUNDER_HANGS_GATE_20270101.md),
[REJECTED_ALTERNATIVE_RIVAL_FREQUENCY](REJECTED_ALTERNATIVE_RIVAL_FREQUENCY_20270101.md).

## 1. Hang gate (`hang_facts`, `HANG_DROP_CP = 300`)

| Fixture | Move | blunder_hangs | hang_drop_cp | hang_capture |
|---|---|---|---|---|
| M1 | c3c7 `Rc7` | true | -500 | Rxc7 |
| M2 | e3e4 `e4` | false | -100 | dxe4 |
| E3 | d4d5 `d5` | false | -100 | exd5 |
| other 9 fixtures | — | false | 0 | — |

Official `coverage()` counts are unchanged: opening 4/5, middlegame 1/8, tactics 4/8,
endgame 3/8 (12/29 COVERED). The separate `quality_gated` view:

| Phase | COVERED | GATED | UNCOVERED | official COVERED |
|---|---|---|---|---|
| opening | 4 | 0 | 1 | 4/5 |
| middlegame | 0 | 1 | 7 | 1/8 |
| tactics | 4 | 0 | 4 | 4/8 |
| endgame | 3 | 0 | 5 | 3/8 |

Excluded (GATED): exactly one cell, M1 `piece_activity` (`rook_reaches_seventh_rank`,
warning `COVERED_BUT_HANGS`, capture `Rxc7`, drop -500). Below threshold, so not flagged:
M2 `e4` (`dxe4`, -100) and E3 `d5` (`exd5`, -100).

## 2. Rejected-alternative diagnostic (`diagnostic_only: true`)

| Fixture | Move | tag | official demand | diagnostic view |
|---|---|---|---|---|
| E1 | e4d4 `Kd4` | `rejected_alternative_fact: [opposition_given_up]` | opposition UNCOVERED | DIAGNOSTIC_COVERED (endgame: 3 COVERED, 1 DIAGNOSTIC_COVERED, 4 UNCOVERED) |

Official per-phase counts unchanged (4/5, 1/8, 4/8, 3/8); no other fixture or demand is relabelled.

## 3. Rival-fact frequency on 357 stored real moves

| Fact | fires | share | Wilson 95% |
|---|---|---|---|
| `king_flight_squares_increased` (M3 rival) | 57 | 16.0% | 12.5-20.1 |
| `attacks_undefended_pawn` (M1 rival) | 41 | 11.5% | 8.6-15.2 |
| `attacks_backward_pawn` | 21 | 5.9% | 3.9-8.8 |
| `promotion_race` | 2 | 0.6% | 0.2-2.0 |
| `blunder_hangs` (hang_drop_cp <= -300) | 2 | 0.6% | 0.2-2.0 |

Samples: refutation_words 120, only_reply_endgame 37, critical200 best+bad 200.
Overlap: 188/357 (52.7%) carry an activity or weakness fact; both hanging moves also carry
one, 2/2 (Wilson 34.2-100.0); hangs among positive moves 2/188 = 1.1% (0.3-3.8).

## Limits

- n = 2 hangs is a count, not a rate; the files are annotated errors and engine candidates,
  not a random move sample; one ply, no engine, no history.
- The `_opposed` rule fails after every legal E1 move (Kd3, Kd4, Kf3, Kf4), so the tag reads
  "this position's opposition is given up", not "this move is worse than another".
- The diagnostic view never enters official counts; one given-up concept only (opposition).
- `c3x/preseals/i10-p6-r3-candidate-manifest.json` (32 moves) was left unread: sealed.

Reproduce: `PYTHONPATH=product python3 product/c3x_idea_coverage.py` (quality_gated),
`product/c3x_rejected_alternative.py`, `product/c3x_rival_fact_frequency.py`.
