# The network charges a bishop for pawns on its colour — 2026-12-23

Claude, base main a9dd593b. First executed test of the bishop concept seed in
[program targets](PROGRAM_TARGETS.md).

**Answer.** Yes, beyond blocked diagonals. When an own pawn steps onto the
bishop's colour, SF16's raw network value drops by 7.1 cp more than with a
rook on the same square, with obstruction held constant. A knight shows part
of this too (2.6 cp), so about 4.5 cp belongs to the bishop. Obstruction is
priced separately: about 12 cp per diagonal square lost, against a rook.

## Design

[bishop_colour_swap.py](../../research/active/inspector/bishop_colour_swap.py),
rules pushed in 6e767e7a before any evaluation. In 3000 fresh game positions
one bishop's square holds a bishop, a knight or a rook, and each own pawn that
can step one square does so. A step always flips the pawn's colour. The
outcome is the change caused by the step with one piece minus the change with
another. Piece count and kings never change, so the layer stack is the same
and the linear piece-square part cancels. What remains is the network's
nonlinear response to bishop and pawn together. 12,658 steps; regression with
mobility and defence of all three pieces, pawn protection and distance;
position bootstrap.

| Gate | Result |
|---|---|
| Piece-square part cancels | at most 1 raw unit |
| Injected cost of 2 cp recovered | -2.000 |
| Colour replaced by a random bit | -0.2 [-1.0, 0.5] |

## Result, nominal cp

| Compared pieces | Pawn onto the bishop's colour | One more square for the bishop |
|---|---|---|
| Bishop − rook | -7.1 [-7.9, -6.3] | +12.1 [10.3, 13.9] |
| Knight − rook | -2.6 [-3.5, -1.8] | +3.9 [2.4, 5.3] |
| Bishop − knight | -4.5 [-5.0, -3.9] | +8.3 [6.9, 9.6] |

| Rule | Verdict |
|---|---|
| C colour, obstruction controlled | COLOUR_COST |
| S more than the knight shows | SPECIFIC |
| M squares lost | OBSTRUCTION_COSTS |

## Exploratory, after the result

- Steps that change nothing but colour (5099 steps, no mobility, defence or
  distance change), no regression: bishop − knight -3.6 [-4.1, -3.0].
- By pieces on the board, bishop − knight: 29–32 -5.2, 25–28 -5.2, 21–24 -5.5,
  17–20 -3.5, at most 16 -0.4 [-3.7, 3.2]. Withdrawn as a null: a larger cohort
  gives -3.1 [-3.9, -2.3] ([search test](BISHOP_COLOUR_SEARCH_20261223.md)).
- Whether the pawn is blocked after the step makes no visible difference.

## Consequences

- "Pawns on the bishop's colour" and "blocked diagonal" are separate terms in
  the learned evaluation, as they were in the hand-written one
  (`BishopPawns`, mobility). An explanation may name either, not one for both.
- The size is a few hundredths of a pawn per pawn. It should not be offered as
  the reason for a preference unless the rest of the comparison is close.

## Limits

Raw network output, in nominal units: no material scaling, optimism or search.
Edited positions, reachable or not. The knight's own colour effect shows that
part of the bishop − rook figure is not about bishops. Knight mobility and
knight defence are collinear here and are not interpreted. Average effect:
the ten covariates explain 23% of the variance. No neuron or circuit is identified.
