# Forbidding an aim explains almost everything, and so nothing — 2026-12-23

Claude, base main 97e6c5c3. Program target: Search and planning. What a learner
can read: nothing new from aims. The sentence "A is better because of this
move" now rests on a second, different set of games.

**Answer.** When a whole aim is forbidden, 65 of 73 separated comparisons are
"explained". But the same ban on another square or piece explains 33. Among the
23 comparisons without a single-move reason, aims explain 17 and controls 13:
+5 points [-3, 14]. **INCONCLUSIVE**, and the controls name a reason in 39 of
245 cases (16%), above the 10% limit fixed beforehand. `why` stays unchanged.

## Design

[aim_coverage.py](../../research/active/rule_state/aim_coverage.py), rules
committed in 0680e691 before any search. [c3x_aims.py](../../product/c3x_aims.py)
forbids every capture on one square by one side, or every move of one piece.
150 comparisons from tournaments since 1990 (Dortmund, Linares, Wijk aan Zee,
Tilburg), chosen as in the [first survey](REASON_COVERAGE_20261223.md).

| Gate | Result |
|---|---|
| `bench` | 2,593,605 |
| Reply counts under each ban against python-chess | equal; the stock engine and the engine without the capture switch are refused |
| Five pairs repeated | identical |
| Clock placebos named | 4 of 219 |

| Ban | Proposed | Explains | Its control explains | Difference, 98.75% |
|---|---|---|---|---|
| Opponent's captures on the square | 60 | 29 | 8 of 60 | +29 [12, 45] |
| Mover's captures on the square | 52 | 21 | 5 of 52 | +22 [10, 36] |
| The replying piece stays | 68 | 40 | 8 of 68 | +44 [29, 59] |
| The follow-up piece stays | 66 | 32 | 18 of 65 | +19 [0, 37] |

The bans do find the right target more often than a wrong one. What they do not
do is add to the single moves beyond what a wide ban adds anywhere.

## Single moves on a second source

| | Online blitz, one week | Tournament games |
|---|---|---|
| Separated beyond noise | 80 of 150 | 73 of 150 |
| A checked move explains, corrected rule | 50 (62.5%) | 50 (68%) [58, 79] |
| Random reply or follow-up explains | 3 of 160 | 0 of 145 |

This is the useful result: the share holds for stronger players, slower games
and a rule that is stricter than the first.

## Consequences

- Wider bans are closed as a source of reasons. An unexplained gap is fragile:
  many unrelated restrictions remove it. That fits several small advantages
  better than one hidden aim, but this study does not show it.
- Any future family that forbids more than a move needs a control of equal
  width. Without it 65 of 73 would have looked like success.
- Exploratory: bans on captures alone explain 8 of the 23, their controls 4.

## Limits

SF16, depths 12–15, no game history. 23 unexplained pairs are few; the interval
allows a gain of up to 14 points. A piece that must stay is a strange chess
world, more so for the follow-up piece, where controls are worst.
