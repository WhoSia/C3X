# Two checks that said more than they measured — 2026-12-23

Claude, base main 7d82a29e. Program target: Product. Both defects were raised
by GPT's review in the ledger and confirmed in the source here.

**Corrections first.** The published story of Anderssen–Pitschel named
26...Qxh3 as the losing move. That is wrong: read to depth 20, the better move
loses as well (-441), and the decisive mistake shown is now 16...Bxf4 (since every error is read to depth 20: 22...g3). The
first reason survey counted 56 of 80 explained comparisons; by the rule its
text describes it is 50 of 80.

## 1. "Half the gap at every depth"

`judge()` in [c3x_reason_check.py](../../product/c3x_reason_check.py) asked for a
shift beyond noise at every depth, but for half the gap only on average. A gap
of 100 that falls to 90, 90, 10, 10 was called explained. Score rows of unequal
length were cut to the shorter one, and empty rows crashed.

Now every depth must be at most half, and malformed rows hold. Recount of the
stored survey (made after seeing the first result; the registered verdict was
under the old rule):

| Of 80 separated pairs | Old rule | Every depth |
|---|---|---|
| At least one move explains | 56 (70%) | 50 (62.5%) [51, 74] |
| Reply / follow-up | 39 / 32 | 33 / 26 |
| Random reply / random follow-up | 3 / 3 | 2 / 1 |

On [fresh games](AIM_COVERAGE_20261223.md) the corrected rule gives 50 of 73.

## 2. "After this line White is winning"

`result_words()` took the verdict about the end of a shown line from the score
of the move at its start. [story_end_audit.py](../../research/active/dynamics/story_end_audit.py),
rules pushed in 20df3be5 before any end position was evaluated: 14 games of
eight players not used before, 108 lines, the end searched to depth 14.

| Set | Wrong words (other verdict, 100 cp or more apart) |
|---|---|
| Registered: 14 later master games | 2 of 108, 1.9% [0, 4.4]: RARE |
| Exploratory: the five published games | 8 of 47 |

All gates pass; judged from the wrong side, 54 of 54 decided lines are called
wrong. The defect is rare in ordinary games and common in the sharp ones we had
chosen to show. The registered sample would have hidden that.

What changed in [c3x_game_story.py](../../product/c3x_game_story.py):

- The last position of each line is searched itself. Repetition, stalemate, bare
  material and a hundred quiet halfmoves are called a draw.
- A scene that contradicts its own scores is read again to depth 20, once. A
  mistake may turn out to be none.
- If the two still disagree, the text says so and draws no conclusion.

The [five games](../user/CLASSICAL_GAMES_IDEAS.md) were told again. 19.Rad1 in
the Evergreen Game is no longer a mistake, 26...Qxh3 no longer the losing move,
and two scenes (17.Nf6+ and 19.e5) carry the reservation.

## Limits

The end verdict is a finite search as well. Depth 20 is used only where lines
and scores collide; an error that both share stays unseen. The study of
[human mistakes](HUMAN_IDEAS_20261223.md) judged mistakes at depths 12–14 only,
so its counts contain moves like 26...Qxh3: one in five, as the
[reread](MISTAKES_AT_20_20261223.md) found.
