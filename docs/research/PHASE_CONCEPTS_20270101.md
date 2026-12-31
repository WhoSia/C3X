# Phase concepts in the synthetic idea coverage (2027-01-01)

**Sentence for a learner: none.** This is a check of the checker, not a finding
about chess. The audit asks whether a deterministic fact can say, for 12 legal
fixture moves, what a declared concept demands. It never asks whether a
commentary is right.

## Result

Prediction frozen in `667de7cb` (docstring of `c3x_phase_concepts.py`) before
any coverage run; it held on every cell. Covered demands per phase:

| Phase | Before | After |
|---|---|---|
| opening | 4/5 | 4/5 |
| middlegame | 1/8 | 1/8 |
| tactics | 4/8 | 4/8 |
| endgame | 2/8 | 3/8 |

Only one cell moved: E2 `a8=Q+` now covers `promotion_race` (the move promotes).
One defect was fixed before the first coverage run (`01b8160e`, a square name
passed as a square number); the unit tests found it.

## What the 12 remaining misses in the two phases are

- **Four need evidence the audit does not have.** `multi_move_plan` (M1) and
  `pawn_break_plan` (M2) need a three-ply line from `pinned_sf`;
  `prophylaxis` (M3, E1) needs engine evidence. Reason `MISSING_PINNED_SF_PLAN`
  or `MISSING_PROPHYLAXIS_EVIDENCE`.
- **Eight are checked and the fact says no.** M1 and M3 `weakness_exploitation`,
  M2 and E3 `pawn_structure`, M3 `king_safety`, E1 `opposition`, E3
  `king_activity` and `promotion_race`. Example: in E1 the kings already face
  each other on the e-file with White to move; `Kd4` steps off that file, so
  "gains the opposition" is not what the move does. Either the declared demand is wrong for that move or
  the one-ply fact is too narrow; this audit cannot tell which.

So the low middlegame figure is mostly not a missing category. Writing more
categories will not raise it honestly; a pinned line (two cells) and a
decision on the eight declared demands would.

## What was added

`product/c3x_phase_concepts.py`: six checks (`multi_move_plan`,
`pawn_break_plan`, `weakness_exploitation`, `opposition`, `king_activity`,
`promotion_race`), kept apart from the nine-category classical taxonomy, whose
tests are unchanged. Evidence tracks:

- The four geometry concepts need no engine and no source track.
- The two plan concepts accept a caller-supplied line only from `pinned_sf`.
  The same line labelled `lichess_cloud` or `master_frequency` gives
  `unverified` / `TRACK_CONFUSION`, the token claim guard already uses.
  Track names are imported from the bridge and tested equal to claim guard's.
- A line shorter than three plies, or not starting with the move, disagrees.

Negative controls in `test_c3x_phase_concepts.py`: a move that does not gain the
opposition, a king move that gets no nearer, a pawn that the enemy king
catches, a rook-bearing enemy, an attacked pawn that is neither isolated nor
doubled, a non-lever pawn push, short or misplaced lines.

## Limits

- `promotion_race` is pawn against king (no enemy pieces, one passed pawn
  timing), not a two-sided race.
- `weakness_exploitation` means the moved piece attacks an isolated or doubled
  pawn; backward pawns, outposts and colour complexes are not covered.
- No engine ran. No plan line exists in the audit; the plan path is exercised
  only by tests with invented lines.
- 12 fixtures declared earlier; the declared demands were not edited.
- Attributing these concept names to classical authors is UNVERIFIED.
- Coverage counts whether a fact exists for a demand. It is not explanation
  quality, and a rise after adding checkers is not evidence of better commentary.

## Next candidates (not commitments)

1. Run `pinned_sf` MultiPV on M1 and M2 and feed the first three plies in; see
   whether the two plan cells cover or disagree.
2. Decide, per the eight "fact says no" cells, whether the demand or the fact
   was wrong, before adding any checker.
