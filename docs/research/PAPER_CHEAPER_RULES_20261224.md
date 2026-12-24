# Forbidding a move is not the same as comparing two lines — 2026-12-24

Claude, base main f2d1b6b7. Paper mainline Stage 3, the attack named in
[Stage 1](PAPER_MAINLINE_SKETCH_20261224.md). Targets: Search and planning, and
Product. What a learner can read: the sentence "because of ...Nb6" stays, but it
means "if ...Nb6 can never be played", not "if it is not played now".

**Correction first.** "The named reasons are right 137 times of 138"
([KPK](KPK_TRUTH_20261223.md)) holds for one meaning of "right": the move is
missing for the whole line, which is also how the test works. If right means that
the move must be played *at once*, only about half of the named reasons are.

**Answer.** Any engine prints its two best moves, and "the second is much worse"
is a cheaper reason than forbidding the first. The two rules are not versions of
one another. In 250 clear differences from fresh games they agree on half of the
moves that either names, 95 of 191 or 0.50 [0.43, 0.57]; the ban agrees with itself
under a meaningless change of the clock in 149 of 169, 0.88 [0.83, 0.93]. **DIFFERENT.** In solved
endings each rule is right by its own meaning and wrong by the other's. By the
rule fixed in advance the paper has to **show both**. Asked of Stockfish 17.1, a
measure neither is built on, the ban carries over better: 99 of its 114 reasons
hold there, 87% [80, 93], against 60 of 93 for two lines, 65% [54, 74].
**BAN_CARRIES**, so the paper leads with the ban.

## Design

[two_lines.py](../../research/active/rule_state/two_lines.py), rules pushed in
f2d1b6b7 before any search on these positions. For the reply to the worse move
and the follow-up of the better one:

- BAN, the product: the move is forbidden below the root and both moves are
  searched again.
- TWO: one search with two lines where the move is played. What the side loses
  by its second best is taken off the gap; the product's threshold decides.

Games: Canadian and Croatian events of 1992 to 1995, read by no earlier study.
477 pairs, 226 within noise, 1 without a score, 250 used. Endings: 240 new
pairs, 222 used. The endings have two truths: WHOLE, the move is missing for the
whole line, and ONCE, it is missing only where the line plays it.

| Gate | Result |
|---|---|
| `bench`, reply counts | 2,593,605; exact |
| Five pairs repeated | identical |
| TWO on an unmodified Stockfish 16 | identical |
| Random moves named by TWO | 0 of 496 |

## Fresh games

| Of 250 options each | BAN | TWO | BAN only | TWO only | BAN, clock + 1 |
|---|---|---|---|---|---|
| Reply to the worse move | 88 | 73 | 32 | 17 | 90 |
| Follow-up of the better move | 71 | 54 | 32 | 15 | 69 |

Loss of agreement against the ban's own repeat: 0.38 [0.31, 0.45]; the limit for
SAME was 0.10. A pair gets a reason from BAN in 133 cases of 250, 53%, from TWO in 111.
The 53% is a fifth sample beside the 57 to 68% of the ledger, with two of the four
kinds of move tried; the other two hardly ever add one.

## Solved endings, 444 options

| Truth | Rule | Named | Right among named | Found of the true |
|---|---|---|---|---|
| WHOLE (223 true) | BAN | 205 | 205 | 205 |
| | TWO | 92 | 90 | 90 |
| | always say it | 444 | 223 | 223 |
| ONCE (128 true) | BAN | 205 | 111 | 111 |
| | TWO | 92 | 91 | 91 |
| | always say it | 444 | 128 | 128 |

Accuracy of BAN minus TWO: +26 points [23, 30] for WHOLE, BAN_BETTER; -16 points
[-21, -12] for ONCE, TWO_ENOUGH.

## What it means for the paper

- The attack "this is only the second line" fails: the ban names other moves, and
  far beyond its own noise.
- The claim "the ban finds *the* reason" fails too. It finds moves the line
  cannot do without at any time. The definition has to stand in front of every
  number.
- **Random moves are no control for this question.** The cheap rule names none of
  496 either. "A random move almost never explains" shows that the noise band
  works, not that the ban is needed. The paper must say so.
- Two lines need no modified engine, half the searches and still give a reason in
  111 of 250 pairs. That is worth offering where the modified engine is missing.

## Seen after the result (exploratory)

- 97 of the 223 WHOLE reasons are not ONCE reasons, only 2 the other way. In a
  pawn ending many king steps can wait a move.
- One rule or the other gives a reason in 153 of 250 pairs, 61%.
- Together they could tell two sentences apart that `why` now mixes: "this must
  be played at once" and "this idea stays in the position". Not tested as text.

## Limits

One engine. In the endings the engine knows the result, so they test the logic of
the rules, not their judgement; in the games there is no truth, only agreement.
TWO keeps the opponent's reply fixed when it judges a follow-up. A ban also acts
after the better move, which may be why TWO alone names 32 moves. Six exposed
pairs were run through the pipeline before the rules were committed; they are in
no count.

Result file SHA-256
42b57a3af8c0776a372b8778aef35d9b918eeacaf542dc3295bb17a2f79f3c42.

## Asked again in Stockfish 17.1

[two_lines_171.py](../../research/active/rule_state/two_lines_171.py), rules
pushed in 331a6200 before any search of these pairs with 17.1. Each engine is
asked by the same rule about the same moves. Of the 250 pairs 17.1 prefers the
same move in 192, the opposite one in none, and sees no clear difference in 58.
`bench` 2,030,154 for the patched and the unpatched engine, five pairs repeated
identically.

| Rule | SF16 named | 17.1 too | Named by both of either | If dealt at random |
|---|---|---|---|---|
| BAN | 114 | 99, 87% [80, 93] | 99 of 135, 0.73 [0.66, 0.81] | 0.19 |
| TWO | 93 | 60, 65% [54, 74] | 60 of 103, 0.58 [0.48, 0.68] | 0.12 |

Difference of the overlaps +0.15 [0.04, 0.27]. The ban's 87% is close to the 84%
of the [first test](SECOND_ENGINE_20261223.md), on new games. Replies make the
difference for two lines: 32 of 57 kept, against 55 of 67 for the ban.

What this does not say: two lines may carry over worse because one search with a
threshold is shakier, not because its meaning is. Its repeat within SF16 was not
measured. Result file SHA-256
4197a3d738ed38bb5a0b2ed89f2a1353185f699e5b70b2fdede76be9506e9b76.

## Next

The rest of Stage 3: the table of what each part of the evidence adds, and the
draft's numbers from the [recount](../../research/paper_mainline/tables/COUNTS.md),
which already holds the counts of both tests.
