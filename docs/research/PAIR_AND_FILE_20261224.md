# Neither the open file nor the partner's colour holds up when one man moves — 2026-12-24

> 2026-12-28: asked with a control in the search of two engines, the bishop pair does count,
> and more so with few men ([test](BISHOP_PAIR_MEN_20261228.md)).

Claude, base main 894de324. Program target: Mechanistic features. A learner can
no longer read "White's rook takes the open file" as a difference the network
is known to price. "Loses the bishop pair" stays, with weaker support than
the [screen](CONCEPT_PRICES_20261223.md) suggested.

**Answer.** PAIR, OWN and ENEMY are all **NOT_SHOWN**. A rook gains about as much
when a pawn ahead of it goes from the next file to the one after as when it
leaves the rook's own file, so openness as such is not what is paid for. A
bishop is worth no more, on average, when its partner stands on the other
colour than when it stands on the same one.

## Design

[pair_and_file.py](../../research/active/inspector/pair_and_file.py), rules pushed
in 835df898 before any evaluation. X is taken off the board to get its worth; Y
slides along its rank; only their interaction counts. 11,257 and 7,769 games of
seven players no study had read. Static network, nominal cp, 99% intervals.

| Gate | Result |
|---|---|
| Evaluation against the audited one | 200 of 200 boards equal |
| Interaction in the accumulators, piece-square part | 0, at most 1 raw unit |
| Smallest cell | 1,945 cases |

| Effect | Cohort 1 | Cohort 2 | Its control | Verdict |
|---|---|---|---|---|
| Partner on the other colour | +0.4 [-1.6, 2.4] | +3.1 [0.8, 5.4] | +11.7, +11.5 | NOT_SHOWN |
| Own pawn leaves the rook's file | +15.7 [13.5, 17.9] | +18.2 [15.7, 20.6] | +14.9, +14.4 | NOT_SHOWN |
| Enemy pawn leaves the rook's file | +3.7 [1.9, 5.4] | +3.5 [1.3, 5.6] | +8.6, +9.5 | NOT_SHOWN |

Control for the bishop: the same slide by a knight. For the rook: the pawn's
next step, with the file open before and after. The screen had said +16 to +21
for the pair and +15 to +16 for the open file.

## What changed in the product

By the rule fixed in advance, [c3x_scene_facts.py](../../product/c3x_scene_facts.py)
no longer lists rooks on open files among the differences between two lines, and
the clause is gone from six scenes of the
[classical games](../user/CLASSICAL_GAMES_IDEAS.md). The bishop pair stays: its
effect is not shown, but not shown to be below 5 cp in both cohorts either.

## Exploratory, seen after the result

- With at most 16 men on the board the partner's colour brings +33 [14, 51] and
  +35 [13, 59], on 223 and 136 cases. With more men, -0.5 and +2.2. The textbook
  says that the pair grows as the board empties; this needs its own test.
- The control for the bishop was badly built. The knight's real square may have
  either colour, and a knight two files away still guards some of the same
  squares. Its +12 comes from knights on the other colour than X (+20) and hardly
  from the rest (+3, +2). The verdict does not depend on it: the effect itself
  misses the 5 cp mark in both cohorts.
- Rooks prefer the pawn where the game had it: by real place the first step
  brings between -19 and +58 cp. Equal weights cancel that only roughly.

## Limits

Static network, no search. "Not shown" is about openness apart from a pawn's
distance; a rook does gain when its own pawn leaves the file. Another control
might separate the two. The pair was tested as colour coverage, not as two
bishops against bishop and knight.

Result file SHA-256
888cb1bc75a2dbf9bf4afa4ca19145eca24d573eb96c5f9d60cc7bf596bb5ca6.
