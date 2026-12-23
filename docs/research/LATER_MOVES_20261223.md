# Moves deeper in the line: right in pawn endings, not shown in middlegames — 2026-12-23

Claude, base main 91f47c03. Program target: Product. What a learner can read:
nothing new yet. `why` stays as it is.

> Settled a day later on 225 fresh comparisons: +24 points [18, 30]. `why` now
> offers later moves ([test](FRESH_SILENCES_20261224.md)).

**Answer.** In the pawn endings where `why` was silent, trying the moves that
come later in its own two lines cures 20 of the 21 silences that such a move can
cure, and all 26 moves it names are right. In 53 middlegame comparisons without a
reason, a later move explains 12 (23% [11, 34]), a random move at the same place
5. The difference is +13 points [0, 26]; the rule asked for more than 0, so the
verdict is **INCONCLUSIVE** and the feature is not offered.

## Design

[later_moves.py](../../research/active/rule_state/later_moves.py), rules pushed in
91f47c03 before any search with these moves forbidden. At most four more moves:
the opponent's second and third in the line of the worse move, the mover's third
and fourth in the line of the better one.

| Gate | Result |
|---|---|
| `bench`, reply counts, five pairs repeated | pass |
| Pawn endings silent again when measured again | 33 of 33 |
| Random moves named, all positions | 6 of 337 (1.8%, limit 5%) |
| Named moves that are right in the solved endings | 26 of 26 |

| Place in the line | Explains, middlegame |
|---|---|
| Opponent's second move | 3 of 50 |
| Opponent's third | 2 of 52 |
| Mover's third | 5 of 52 |
| Mover's fourth | 3 of 52 |

## Reading

One random move is rarely named, but four chances per comparison add up to 5 of
53. That is why a wider list of candidates needs a control as wide as itself, the
same lesson as with [whole aims](AIM_COVERAGE_20261223.md). A true gain of 13
points would cover about 4% more of all separated comparisons.

## Limits

53 pairs, all chosen because the present method failed on them, from two exposed
surveys. The interval touches zero; a fresh cohort about twice as large could
settle it. The pawn endings have only a few moves per position, so later moves
matter there more than in a full board.

## Also today

The pawn-ending test needed numpy and broke the repository workflow from
932da487 to e0ec5074. It now runs in full mode only, and the smoke tests block
numpy everywhere, so such a mistake fails before the push.
