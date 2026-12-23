# Half of the unexplained differences have a reason after all — 2026-12-24

Claude, base main 18184e36. Program target: Search and planning. A learner can
now read, where `why` used to give up: "it is not the next move but the
opponent's second one, Nxd4, that explains the difference", or "after Qb3 Black
has two good answers, c5 and a5; stopping one is not enough".

**Answer.** In 225 comparisons without a reason, from games no study had read, a
move later in the line explains 67 (30%) and two alternative replies together
explain 65 (29%). Equal bans on random moves explain 13 and 16. Both kinds
**ADD**, both are right in solved pawn endings, and `why` now uses them. Together
they explain 106 of the 225 (47%), their controls 29 (13%). Forbidding the reply
and the follow-up at once is **INCONCLUSIVE** and stays out.

## Design

[fresh_silences.py](../../research/active/rule_state/fresh_silences.py), rules
pushed in 18184e36 before any search on these positions. 18 seasons of the
Bundesliga between 1980 and 2009. 1120 comparisons, chosen as in the
[first survey](REASON_COVERAGE_20261223.md): 563 within noise, 1 without a score,
331 with a reason from the four known families, 225 silent.

| Gate | Result |
|---|---|
| `bench`, reply counts | 2,593,605; exact |
| Quick silence test against the product, ten pairs | same verdict |
| Five silences repeated | identical |

| Forbidden | Explains | Its control | Difference | Verdict |
|---|---|---|---|---|
| A: one later move, up to four tried | 67 | 13 | +24 points [18, 30] | ADDS |
| B: reply and follow-up together | 48 | 36 | +5 [-1, 12] | INCONCLUSIVE |
| C: the reply and the one that replaces it | 65 | 16 | +22 [15, 29] | ADDS |

A has a 95% interval, B and C 97.5%. The control of B had two chances against
one, fixed beforehand, so B may do a little better than it looks.

| | A | B | C |
|---|---|---|---|
| Single controls that name a reason | 13 of 861 | 38 of 449 | 16 of 204 |
| Named moves that are right in 48 solved silences | 35 of 36 | 1 of 1 | 17 of 17 |

Later moves come from all four places alike: 24, 20, 25 and 22 times. Errors are
explained more often than close choices: A 35 of 85 against 32 of 140, C 29 of 85
against 36 of 140.

## What it settles

- [Yesterday's test](LATER_MOVES_20261223.md) of A had +13 points [0, 26] on 53
  pairs and could not decide. With both samples together: 79 of 278 against 18,
  +22 points [16, 28].
- "No single move explains it" often meant that the opponent had a second way.
  That was the lesson of the [pawn endings](KPK_TRUTH_20261223.md), and it holds
  in middlegames.
- On this third source the four families explain 331 of 556 separated
  comparisons, 60% (62% and 68% before). With A and C it is 437, 79%.

## In the product

`why` tries the new kinds only after the four families fail, and says which
move of which line it is. On 15 of the 225 positions the product gave the same
verdict as the experiment for all 71 bans; ten seconds each. The survey function
`check()` is unchanged unless asked, so older studies can be repeated.

## Asked again in Stockfish 17.1

[second_pass_171.py](../../research/active/rule_state/second_pass_171.py), rules
pushed in cbcedff5 before any search of these pairs with 17.1. A kind that 17.1
did not confirm would have left `why` again. Of the 106 comparisons SF16 could
now explain, 17.1 prefers the same move in 67, the opposite one in none, and sees
no clear difference in 39. `bench` 2,030,154 for the patched and the unpatched
engine, 5 of 201 clock placebos named, five pairs repeated identically.

| SF16's second-pass reason | Also one for 17.1 | Its random control | Difference, 97.5% | Verdict |
|---|---|---|---|---|
| A: a later move | 30 of 39, 77% [62, 90] | 2 | +72 points [54, 87] | TRANSFERS |
| C: two replies | 31 of 43, 72% [56, 86] | 11 | +47 [26, 65] | TRANSFERS |

Both stay. The first pass had 84% and no random move named, so the order is
clear: an early move is the best supported reason, then a later one, then two
replies. In 23 of the 67, 17.1's own first pass finds a reason where SF16 had
none. Result file SHA-256
dda063789eec21f6232ab2213e99079bf9b3e09eb43c5ae7bae741a400ccdbcc.

## Limits

- One in eight of these silences would also get a "reason" from random moves of
  the same number. A reason found on this second pass is weaker evidence than one
  found on the first.
- SF16, depths 12 to 15, no game history. Silences were chosen because one
  method failed; the shares say nothing about ordinary comparisons.
- A reason names a move, not why that move is strong.
- "Two replies" means that the engine turns to the second when the first is
  forbidden. How good the second is by itself was not measured.
- A timing run on 24 exposed positions came before the rules were committed. It
  is not in any count.

Result file SHA-256
69eea0b3d808f77c7a0835eddd795a87dd208d8531e098e0e1528b13de7abb18.
