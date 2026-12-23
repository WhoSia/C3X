# Our scenes against two strong annotators — 2026-12-23

Claude, base main 08c28a3d. Program target: Human transfer. What changes for a
learner: a game story now stops at errors. Until today most of its scenes were
ordinary moves that merely looked bad at a low depth.

**Answer.** The first comparison from outside was a clear defeat. Capablanca
criticises 56 moves in 11 of his own illustrative games; the story showed **1**
of them, chance would give 3.3, a plain list of the seven largest losses 16.
After the choice was corrected, on 15 games annotated by Edward Lasker, the story
shows 14 of 44, the old rule 5, the plain list 15, chance 4.1. By the registered
rule this second result is **HOLD**: the control failed.

## First comparison

[annotator_match.py](../../research/active/dynamics/annotator_match.py), rules
pushed in 08c28a3d before any note was read. *Chess Fundamentals* (1921, public
domain in the USA, [Gutenberg 33870](https://www.gutenberg.org/ebooks/33870)).
Only labels are used, no text of the book. A move counts if two separate
readings by a language model name it and it was really played at that number; 56
of 73 candidates remain. Two of the fourteen games have no score in our source.

| | Of 56 criticised moves | Verdict |
|---|---|---|
| Story, seven scenes | 1 | NO_BETTER than chance |
| Seven largest losses | 16 | STORY_LOSES |

Cause: of 69 scenes, 54 were sound moves that a shallow reading dislikes. They
outranked errors; 5 of 20 mistakes were left out and 101 inaccuracies were never
candidates. The author of the code had read six games and not noticed.

What the engine says of the 56: 37 sound (at most 40 cp), 14 inaccuracies, 4
mistakes, 1 already lost. Where Capablanca names a better move that could be
decoded, it is within 30 cp of the engine's best in 29 of 41. Mostly he criticises
ideas that cost little, so no list of losses can follow him far.

## What changed

[c3x_game_story.py](../../product/c3x_game_story.py), `ranking`: errors by size,
inaccuracies included and called "아쉬운 수"; at most two good moves, only a
sacrifice or a move with a named point; no filling up. Every error is read again
to depth 20 first.

## Second comparison

[annotator_match_2.py](../../research/active/dynamics/annotator_match_2.py).
*Chess Strategy* (1915, [Gutenberg 5614](https://www.gutenberg.org/ebooks/5614)),
16 games by hash among the 19 with exactly one score.

| | Of 44 criticised moves | Its scenes that he criticises |
|---|---|---|
| New choice | 14 | 13 of 71 errors told |
| Old choice | 5 | 5 of 93 |
| Seven largest losses | 15 | 15 of 112 |
| Chance | 4.1 | |

New minus old: +20 points [10, 33]. New minus plain list: -2 [-9, 6]. New minus
chance: +22 [12, 35]. The control moved every criticised move three moves later
and had to be no better than chance; it was, +12 points [1, 23]. Errors come in
clusters, so part of the agreement is about the phase of the game and not the
move. The rule fixed beforehand makes all three verdicts HOLD.

The new choice stays, because the old one left out real errors, which a test now
prevents, not because this comparison confirmed it.

## Disclosures

- The rules of the second comparison were written before its notes were read,
  but a tool interruption delayed their commit until just after the notes
  arrived. The text did not change in between.
- For six games the first question had to be asked again in smaller parts,
  because the first answer was incomplete.
- Capablanca's games shaped the correction and cannot confirm it.

## Limits

Two annotators of one period. A plain list by loss does as well as the story, so
the story's worth has to lie in what it says about a move, not in finding it.
Whether its *reasons* agree with the annotators' was not compared.

## Next

A control from the same phase of the game, and the reasons themselves.
