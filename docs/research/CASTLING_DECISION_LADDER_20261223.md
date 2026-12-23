# The depth gate where castling is a real decision — 2026-12-23

Claude, base main 8a713969. Follows the
[edge ladder](NATIVE_DRIVER_REPAIR_AND_EDGE_LADDER_20261223.md), which passed
no single-right edge at the start position.

**Answer.** The gate is not blind. In 26 measurable positions around the first
castling move of real games, 47 of 832 single-right edges pass (5.6%), in 13
positions. None of 416 placebo edges pass. Castling rights measurably change
the engine's preference between two non-castling moves, but in a minority of
cases, and never enough here to reverse it beyond noise.

## Design

[castling_decision_ladder.py](../../research/active/rule_state/castling_decision_ladder.py),
rules pushed in 737bbf48 before any search on these positions. 40 positions
chosen by hash from one week of TWIC games where all four rights were present
at the first castling move: 20 just before castling (NOW), 20 two plies
earlier (PREP). A castling move is illegal in some worlds, so it cannot be a
candidate; the pair is the top two moves at depth 12 without rights. SF16,
16 rights worlds, depths 14–18. The placebo keeps the rights and raises the
halfmove clock by one.

| Rule | Result | Verdict |
|---|---|---|
| Measurable positions | 26 of 40; 14 HOLD_BAND_UNMEASURED (9 NOW, 5 PREP) | |
| V placebo edges that pass | 0 of 416 | GATE_VALID |
| E share of real minus placebo edges | +5.6 points [2.9, 8.8], position bootstrap | RIGHTS_DETECTED |
| R resolved by Stockfish 17.1 too, same sign | 17 of 43; same sign regardless of the gate 42 of 43 | REPORTED |

NOW: 5 of 11 positions, 11 edges. PREP: 8 of 15 positions, 36 edges. Own rights
25 of 416, opponent rights 22 of 416.

## Exploratory, after the results

- All 47 are shifts of the gap, none a resolved reversal. The smallest change
  across the five depths is 16 to 96 cp, median 45.
- 37 of 47 concern kingside rights.
- None is trivial in the sense that a candidate moves the king or rook
  concerned, or captures on its square (8 such edges exist, none passes).

## Consequences

- The earlier start-position null is a property of that position, not of the
  gate. Deeper probes are now justified for these 13 positions, not for the
  start position.
- When castling is the best move in the worlds that allow it, the band is
  often unmeasurable. The gate covers those positions worst.

## Limits

The placebo is mild: a clock step changes the evaluation by about half a
percent. It shows that the gate rejects small search perturbations, not that
it rejects every irrelevant change of position. Edges within a position are
dependent; 42 of 43 agreeing signs come from 11 positions. SF17.1 shares
lineage with SF16 and was run only on positions selected by SF16. Worlds are
synthetic FENs, without history. Search differences, not causal explanations.

Positions are not published because the game file is licensed for personal use.

## Next

For the 13 positions, find where the shift arises: compare principal
variations across the edge and test whether it survives when castling is
forbidden only below the root.
