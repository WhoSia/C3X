# What the named move does: it wins material or prepares the next blow — 2026-12-24

Claude, base main 68c4ff83. Program target: Chess concepts. Until now `why`
stopped at "because of the reply Nb6". A learner can now read on: "if nothing is
done about it, Nxd5 follows, for example, taking an undefended bishop; without
that move the difference falls to +15 as well", or "the line with it ends with at
least a pawn more than the line without it".

**Answer.** Of 252 comparisons in which one early move is the reason, 133 (53%)
now get a checked statement of what that move does. WINS and THREATENS **ADD**
and are in `why`. STOPS adds too, but its check against solved endings had too
few cases, so by the rule fixed in advance it stays out.

## Design

[why_strong.py](../../research/active/rule_state/why_strong.py), rules pushed in
894de324 before any search on these positions; the three questions are in
[c3x_move_strength.py](../../product/c3x_move_strength.py). R is the named move.

- WINS: at each of four depths the line with R ends with at least a pawn more for
  R's side than the line found when R is forbidden.
- THREATENS: after R the opponent passes, and T is what follows. Said only if
  forbidding T alone also removes at least half of the gap at every depth.
- STOPS: R's side passes instead, and P is what the opponent plays. Said only if
  R makes P impossible or bad, and forbidding P brings most of the gap back.

Games: Italian, Irish and Swedish championships and club events, read by no
earlier study. 800 comparisons: 356 within noise, 2 without a score, 252 with a
reason, 190 silent.

| Gate | Result |
|---|---|
| `bench`, reply counts | 2,593,605; exact |
| Quick verdict against the product, ten pairs | same |
| Five named pairs repeated | identical |

| | Holds | Its random control | Difference, 98.3% | Solved endings: true of said | Verdict | In `why` |
|---|---|---|---|---|---|---|
| WINS | 79, 31% | 11 | +27 points [19, 35] | not asked | ADDS | yes |
| THREATENS | 73, 29% | 10 of 231 | +25 [17, 33] | 76 of 76 | ADDS | yes |
| STOPS | 38, 15% | 3 of 251 | +14 [8, 20] | 2 of 2, HOLD | ADDS | no |

In the endings 85 of 154 threats were true, so 76 of 76 is not a base rate.

**How the threat may be told.** The second-best move after the pass closes the
gap in 40 of 231 pairs, more than half of T's 73. The rule for that case was
fixed as well: T is an example of what follows, not the reason. The sentence
says "for example".

On 12 of the 252 pairs the product gave the same answers as the experiment, in
5 to 11 seconds each for the whole of `why`.

## Reported without a rule

- 37 of the 79 gains are one pawn, 21 two. 57 of the 79 moves are captures; of
  the 73 with a threat only 17 are. The two kinds cover different moves: 19
  pairs have both.
- 30 of the 73 threats also occur in the line itself. The others show what the
  line leaves out because the opponent prevents it.
- 24 of the 73 were legal before R already; R made them work.
- Closest decisions gain more often (47 of 127) than errors (32 of 125), errors
  carry more threats (43 against 30).
- In 12 pairs the gap came back although R does not stop P: P was a good idea
  that R merely left standing.
- 99 of 252 have none of the three, 119 none of the two that are told.

## Asked again in Stockfish 17.1

[why_strong_171.py](../../research/active/rule_state/why_strong_171.py), rules
pushed in 8a1fbae2 before any search of these pairs with 17.1. A kind that 17.1
did not confirm would have left `why` again. 17.1 judges SF16's own statement
with the same moves. Of the 133 pairs it prefers the same move in 90, the
opposite one in none, and sees no clear difference in 43; R explains the gap in
78 of the 90. `bench` 2,030,154 for the patched and the unpatched engine, 2 of
270 clock placebos named, five pairs repeated identically.

| Statement | Holds in 17.1 | Its random control | Difference, 97.5% | Verdict |
|---|---|---|---|---|
| WINS | 43 of 52, 83% [69, 94] | 1 | +81 points [67, 92] | TRANSFERS |
| THREATENS | 33 of 40, 82% [68, 95] | 1 | +80 [65, 92] | TRANSFERS |

Both stay. About one statement in six is SF16's alone, even where both engines
agree on the move and its reason. Result file SHA-256
a8d1366ca7b5a646a8304aea39bf0661c233f294f3b27fb14d2aa12cce0ae5ad.

## Limits

- The other 47% still end at the name of a move.
- WINS compares two lines of the engine, not all play. Material at a quiet point
  can be compensated.
- The threat is found by letting the opponent pass, so a check or an answer to a
  check has none.
- Depths 12 to 15, no game history, two versions of one program family.
- Eight exposed pairs were used for timing before the rules were committed; they
  are in no count.

Result file SHA-256
c0a4ff3f36524af77b6b2855f8fafa265c7dcefcc1ed6ef5965e00163c40ff54.
