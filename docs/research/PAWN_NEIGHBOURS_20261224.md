# Doubled pawns do cost something, mostly in endings — 2026-12-24

Claude, base main bdbaf814. Program target: Mechanistic features. A learner can
now read: "two pawns on one file are worth about a quarter of a pawn less than
two pawns apart; with few pieces left it is more, with many it is less", and "a
pawn beside yours helps most when one protects the other".

**Answer.** When nothing changes but the file of one pawn, doubling costs 27 and
28 cp in two sets of games, and a neighbour on the next file is worth 17 and 17.
Both are **SHOWN**. The comparison of different positions had said 22 and 16 to
17 ([screen](CONCEPT_PRICES_20261223.md)), so for these two concepts it was right,
unlike for defenders, where it was ten times too high.

## Design

[pawn_neighbours.py](../../research/active/inspector/pawn_neighbours.py), rules
pushed in bdbaf814 before any evaluation; only cases had been counted. One pawn
stands on the file of another, on the next, two or three files away, always on
its own rank. What it is worth on each file cancels, as in the
[defender test](LOOSE_DEFENDER_20261223.md). 8,815 cases from British
championships and Hastings, 10,291 from games of 1941 to 1960, none read before.

| Gate | Result |
|---|---|
| Evaluation against the audited one | 200 of 200 |
| Interaction in the accumulators | 0 |
| Cases per real place of the pawn | 563 to 6,674 (50 needed) |

## Prices, cp with 99% intervals

| | Cohort 1 | Cohort 2 |
|---|---|---|
| Same file instead of two files away | 27.0 [24.7, 29.4] | 27.7 [25.4, 30.1] |
| Next file instead of two files away | 17.3 [15.4, 19.3] | 17.1 [15.2, 19.1] |
| Control: two files away instead of three | -3.7 [-5.4, -2.2] | -4.6 [-6.1, -3.1] |

The control is not zero but small and of the other sign. This also explains the
first pilot ([PAWN_PAIR_INTERACTION](PAWN_PAIR_INTERACTION_20261223.md)). Its
control compared the next file with two files away, which is the neighbour effect
itself (+18 to +21 there, +17 here). Its +36 compared the next file with the same
file, so it held both effects at once (27 + 17 here). Its refusal to call the 36 a
price of doubling was right.

## Where it matters (descriptive)

| | Cohort 1 | Cohort 2 |
|---|---|---|
| Doubled, at most 16 pieces and pawns | 42 | 43 |
| Doubled, more than 16 | 17 | 16 |
| Neighbour one rank away, so that one protects the other | 23 | 24 |
| Neighbour two or more ranks away | 8 | 7 |
| Other pawn ahead / behind | 25 / 29 | 26 / 30 |

Between 12% and 13% of positions have a doubled white pawn, so the words are
worth keeping for commentary.

## Consequences

- `story` and `why` already say when a line leaves doubled or isolated pawns.
  Their wording gives no size and stays. If a size is ever told, it is this one,
  and only as an average: it is no reason in a single position.
- Doubled and isolated pawns no longer rest on correlation alone. Bishop pair
  and open file still do.

## Limits

Static network, no search. Four files must be free of the owner's other pawns,
so the structures are sparse and many are endings. The moved positions are legal
but need not have been reachable. A neighbour's worth depends on where the pawn
really stood (10 to 21 cp); real positions are not random.
Result file SHA-256
68690b86e879135b7b67d3b1f750e9396e4abf050f4a63700bd8a948524092a4.
