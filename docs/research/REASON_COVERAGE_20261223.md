# How many "why A, not B" questions can C3X answer? — 2026-12-23

Claude, base main 3980bf44. Program target: Product. A learner can now read:
"Nf6 is better than f6 because of White's d4; without it the gap falls from
128 to 57 cp."

> Corrected the same day: the code asked for half the gap on average, not at
> every depth. By the stricter rule 50 of 80 are explained, not 56
> ([audit](STORY_END_AUDIT_20261223.md)). Other games give 50 of 73
> ([second source](AIM_COVERAGE_20261223.md)). Numbers below are the first count.

**Answer.** When two moves differ beyond search noise, a single checked move
explains the gap in 56 of 80 cases, 70% [60, 80]. In 68 of 150 comparisons the
difference is within noise and no reason is given. Castling, the subject of
the last four castling units, explains 1 of 80. Pawn breaks explain 5 of 80
and never when the reply or the follow-up does not already.

## What was built

[c3x_reason_check.py](../../product/c3x_reason_check.py), CLI `why`. From the
two variations it proposes the reply to the worse move, the follow-up of the
better move, the first pawn break and castling. The engine searches both moves
again with the proposal forbidden below the root, depths 12–15. A move is
named only if the gap shrinks beyond noise at every depth and by at least half.

[c3x_bishop_colour.py](../../product/c3x_bishop_colour.py) adds a static remark
when two moves leave a different number of own pawns on an own bishop's colour.
The bishop is replaced by a knight and a rook in that very position, and the
remark is made only if both swaps confirm at least 5 cp and the bishop's reach
and defence are equal.

## Survey

[reason_coverage.py](../../research/active/rule_state/reason_coverage.py), rules
pushed in 1d81be29 before any search on the pairs. 150 comparisons from 150
new games: 75 played moves that trailed the best by 30–300 cp, 75 best moves
against the second best.

| Gate | Result |
|---|---|
| `bench` | 2,593,605 |
| Reply counts with one move forbidden, against python-chess | 1799 = 1799; stock engine refused |
| Five pairs repeated | identical |

| Rule | Result | Verdict |
|---|---|---|
| V clock placebos named as a reason | 4 of 240 | BAND_VALID |
| R reply minus a random legal reply | +45 points [34, 58] | INFORMATIVE |
| F follow-up minus a random legal move | +36 points [24, 49] | INFORMATIVE |
| C at least one move explains | 70% [60, 80] | BROAD |

| Reason | Proposed | Explains, of 80 | Only source |
|---|---|---|---|
| Reply to the worse move | 80 | 39 (49%) | 19 |
| Follow-up of the better move | 80 | 32 (40%) | 17 |
| Pawn break | 41 | 5 (6%) | 0 |
| Castling | 9 | 1 (1%) | 0 |
| Random reply / random follow-up | 80 / 80 | 3 / 3 (4%) | |

Played errors: 31 of 40 explained. Best against second best: 25 of 40.
Bishop colour: 30 of 150 pairs qualify, 5 are confirmed.

## Consequences

- Castling is closed as an explanation source of its own: below the 2% line
  fixed in advance. The work stays valid; it answers a rare question.
- The pawn-break family adds a label, not coverage. It is kept because it
  costs nothing extra to name a reply or follow-up as a break.
- The bishop remark is rare and small. It stays a side note.
- The gain now lies in the 24 separated pairs without an explaining move.

## Seen while reading ten outputs (exploratory)

Forbidding one move misses reasons that have substitutes: a pawn that falls to
another capture, or an attack that is a plan rather than a move. Those pairs
get "no single move explains this", which is honest but not yet useful.

## Limits

SF16, depths 12–15, no game history, one week of mostly online blitz. The best
reply is by selection a good move, so forbidding it must help somewhat; the
rule asks whether it carries half the gap. "Explains" is about the engine's
number. It does not say why the named move is strong, and no learner has been
tested. Moves with mate scores were left out.

## Next

Forbid an aim instead of a move: every capture of the pawn or piece that
falls, or every move of the attacking piece. Measure on the same kind of
survey whether the 30% shrinks without raising the random baseline.
