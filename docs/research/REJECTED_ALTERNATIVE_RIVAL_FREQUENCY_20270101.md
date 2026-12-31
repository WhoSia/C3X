# Rejected-alternative tag and rival-fact frequency on 357 stored real moves (2027-01-01)

**Sentence for a learner: none.** A check of the checker, taking the two
candidates the phase-cell triage left ([PHASE_CELLS_TRIAGE](PHASE_CELLS_TRIAGE_20270101.md)).
Base `dac20eef`; no engine, no download, no new data.

## 1. Rejected-alternative diagnostic (`c3x_rejected_alternative.py`)

The audit asks what the played move does. E1 `Kd4` gives up the opposition the
position held, so that concept names the alternative the mover did not keep,
not the played move. The separate tag `rejected_alternative_fact` carries this
reading: `opposition_given_up` fires when the kings were opposed before the
move and are not after. The official counts are not touched; `rejected_alt_view`
is a separate report with `diagnostic_only: true`.

| Fixture | Move | rejected_alternative_fact | Official demand | Diagnostic view |
|---|---|---|---|---|
| E1 | e4d4 `Kd4` | `opposition_given_up` | opposition UNCOVERED | DIAGNOSTIC_COVERED |

- Official per-phase counts unchanged: opening 4/5, middlegame 1/8, tactics 4/8, endgame 3/8.
- Diagnostic endgame view: COVERED 3, DIAGNOSTIC_COVERED 1, UNCOVERED 4; no other fixture or demand is relabelled.
- Controls: a pawn move `a4` in an opposed position (kings e4 and e6, pawn a3) leaves the kings opposed, no fact; E3 `d5`, T1 `Nxd5`, M3 `h3` and starting `a3` give no fact.
- Limit: the operational `_opposed` rule (same line, even distance, no piece between) fails after every legal move of E1 (Kd3, Kd4, Kf3, Kf4), so the tag reads "this position's opposition is given up", not "this move is worse than another". One given-up concept only (opposition); it is not a chess judgment and no engine line was used.

## 2. Rival-fact frequency on the stored real moves (`c3x_rival_fact_frequency.py`)

No engine, no download. Three files already in `research/active`:
`refutation_words_20261224.json` 120 played moves (Corus 2004-2010),
`only_reply_endgame_20261225.json` 37 played moves (tablebase endgames),
`llm_reasons_20261228/engine_result.json` 100 critical200 positions, best and
bad candidate move each (ACT-Eval). 357 moves over 257 positions, all legal.

| Fact | fires | share of 357 | Wilson 95% |
|---|---|---|---|
| `king_flight_squares_increased` (M3 rival) | 57 | 16.0% | 12.5-20.1 |
| `attacks_undefended_pawn` (M1 rival) | 41 | 11.5% | 8.6-15.2 |
| `attacks_backward_pawn` | 21 | 5.9% | 3.9-8.8 |
| `promotion_race` (any promotion_facts) | 2 | 0.6% | 0.2-2.0 |
| `blunder_hangs` (hang_drop_cp at most -300) | 2 | 0.6% | 0.2-2.0 |

| Sample | moves | king flights | undef. pawn | backward | promotion | hangs |
|---|---|---|---|---|---|---|
| refutation_words | 120 | 16 | 19 | 10 | 1 | 0 |
| only_reply_endgame | 37 | 7 | 1 | 1 | 1 | 1 |
| critical200_best | 100 | 15 | 11 | 6 | 0 | 0 |
| critical200_bad | 100 | 19 | 10 | 4 | 0 | 1 |

## Hang overlap (false-positive coverage risk)

- 188 of 357 moves (52.7%) carry an activity fact (`piece_activity_facts`) or a weakness fact (`attacks_isolated_pawn`, `attacks_doubled_pawn`, `attacks_backward_pawn`, `attacks_undefended_pawn`): the facts the audit would count COVERED.
- `blunder_hangs` fires on 2 of 357 (0.6%); both also carry such a positive fact, 2 of 2 (Wilson 34.2-100.0), and 2 of the 188 positive moves hang (1.1%, Wilson 0.3-3.8).
  - only_reply_endgame `R7/7k/P5r1/5K2/8/8/8/8 b - - 43 71`: 71...Rf6+ `g6f6` hangs -500 (Kxf6), attacks_isolated_pawn a6.
  - critical200_bad `2r4r/pb1p1p2/1p3Nk1/4PRp1/1p6/1P1B4/P1P3PP/5RK1 w - - 4 25`: 25.Rxg5+ `f5g5` hangs -400 (Kxg5), moved_piece_attack_mobility_increased.
- Same drop band: at most -100: 11 moves, -200: 4, -300: 2, -400: 2, -500: 1.
- With 2 hangs the share is no rate. It reads: in this sample every move whose moved piece hangs for 300 cp or more would also have been COVERED by an activity or weakness fact.

## Limits

- The files are annotated errors and engine candidates, not a random move sample; the shares describe these 357 moves only.
- `promotion_race` is any phase-concept promotion fact (promotes_now, or a passed pawn with only kings and pawns left); it fires twice. `attacks_backward_pawn` fires on 21 real moves though on no fixture.
- One ply, no engine, no history. `c3x/preseals/i10-p6-r3-candidate-manifest.json` (32 played moves) was left unread: its outcomes are sealed.
- Reproduce: `python3 product/c3x_rejected_alternative.py`, `python3 product/c3x_rival_fact_frequency.py` (PYTHONPATH=product).

## Checks (local, 2027-01-01)

- `python3 -m unittest discover -s product -p "test_c3x_*.py"`: 667 tests, OK (15 skipped).
- `python3 scripts/verify_local.py --mode smoke`: VERIFY PASS.
- `scripts/check_breadth.py` BREADTH_PASS, `scripts/check_repository.py` LAYOUT_PASS, `scripts/check_commit_identity.py` IDENTITY_PASS.
