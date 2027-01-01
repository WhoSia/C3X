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
