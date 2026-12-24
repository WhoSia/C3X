# Not any good move: a control as strong as the reason — 2026-12-24

Claude, base main 8f4c0df6. Target: Search and planning. What a learner can read:
"42.Be2 lets the king to g6 and drops the g5 pawn; 42.Bd3 keeps it out." The first
half of that sentence was found by the control itself.

**Answer.** Forbidding a move that is just as strong, but answers another move of
the same position, closes the gap in 6 of 90 cases, 7% [3, 14]. The named place's
move closes it in 34 of the same 90. Difference +31 points [20, 43]. **SPECIFIC.**
So "because of ...Ng4" does not merely say that Black has good moves.

## Why

Until now the control was a random move, and random moves are bad moves. The
second draft of the paper says so in its limits. This was the missing test.

## Design

[strong_control.py](../../research/active/rule_state/strong_control.py), rules
pushed in 8f4c0df6 before any search of the control. The 323 separated pairs of two
earlier samples with their stored gaps. C is the engine's best move besides the
two compared. The control is the opponent's best answer to C, or the mover's next
move after C. It counts only if it can be played at the same place and is not the
tested move. MATCHED: without it its side loses at least half the pair's gap.

| Gate | Result |
|---|---|
| `bench`, reply counts | 2,593,605; exact |
| Stored gaps of ten pairs | identical |

| Options | Tested move explains | Control explains | Difference |
|---|---|---|---|
| Matched in strength | 34 of 90 | 6 of 90 | +31 [20, 43] |
| Reply to the worse move | 19 of 52 | 4 of 52 | +29 [13, 44] |
| Follow-up of the better move | 15 of 38 | 2 of 38 | +34 [18, 50] |
| All controls | 107 of 310 | 10 of 310 | +31 [26, 37] |

Not counted: 257 controls that cannot be played there, 79 that are the tested move.

## The six are not noise

Read on the board after the result (exploratory). Several look like true reasons
that the two lines did not contain:

- `8/6kp/2r1p3/p5P1/2B5/P7/5K2/R7 w`: 42.Bd3 against 42.Be2. `why` tries ...Rc3 and
  finds nothing. Forbidding ...Kg6 takes the gap from 62, 70, 34, 64 to 1, 2, -15, 9:
  from d3 the bishop guards g6, and after 42.Be2 the king goes there and attacks g5.
- `r2q1rk1/1b2bppp/p1n1p3/1pnpP3/5P2/P1P2N2/1BBPQ1PP/R2N1RK1 b`: 19...Na5 against 19...Na4.
  Without ...Ne4 the preference turns round: the other knight's jump is the point.

So 7% is an upper limit for false reasons of this kind. And it is a way to look
for reasons where `why` is silent: **ask what the opponent wants against the other
good moves.** That is a candidate for the product, not a result.

## Limits

One engine, positions already used, no truth. A control that explains cannot be
told from a second reason by this test. Only 90 of 646 places have a matched control.
Result file SHA-256 16375221b44c8cb2ef701fc799f0e7fef854325b06b0edcf0ef0f1776244a159.
