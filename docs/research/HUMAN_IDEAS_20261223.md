# Reading ideas into human mistakes, and checking that they fit — 2026-12-23

Claude, base main 9c1e82e5. Program target: Human transfer. A learner can now
read, for a classical game: "26...Qxh3 aims at Qh2 mate and looks best down to
depth 7, but overlooks Rf6+."

**Answer.** Such a story fits 26 of 106 mistakes that masters and their
opponents played, and 4 of 106 equally bad moves they did not play. The
commentary is therefore about human moves, not about bad moves in general. It
is incomplete: only 26% [19, 33] of all mistakes get a full story, and for 82
of 141 the module finds neither an aim nor a shallow attraction and says so.

## What was built

[c3x_move_idea.py](../../product/c3x_move_idea.py), CLI `ideas --pgn-file`.
For each move of a game it compares the move with the best alternative at
depths 1 to 14 and reports

- **pull**: to which depth it looked best, with the line seen there;
- **aim**: the follow-up that would win if the opponent passed, and that was
  not there before the move;
- **oversight**: the reply without which the move would be nearly fine;
- **point**: for good moves that look bad at first, the follow-up that makes
  them work (Morphy's 16.Qb8+: Rd8 mate).

Aim, oversight and point are named only if forbidding that one move changes the
result. The motive is worded as a possibility. Without a finding, the text says
that nothing can be said.

## Test

[human_ideas.py](../../research/active/dynamics/human_ideas.py), rules pushed in
e6ad575e before any search on these positions. 2891 positions, one per game,
from games of Morphy, Anderssen, Capablanca, Alekhine, Tal, Fischer and the
world championships, 1840–1972. 141 played moves were mistakes (80 cp or more at
three depths, game not already decided). For 106 an unplayed move of the same
position with a similar loss was found and treated identically.

| Gate | Result |
|---|---|
| `bench`; reply counts with a move forbidden | 2,593,605; exact |
| Ten positions repeated | identical |
| Oversight rule on unblocked clock placebos | fires in 4 of 423 |

| Part | Played | Unplayed, equally bad | Difference in points | Verdict |
|---|---|---|---|---|
| Looked best at low depth | 20 | 3 | +16 [8, 25] | HUMAN_PULL |
| New aim | 27 | 14 | +12 [1, 24] | HUMAN_AIM |
| Story: pull or aim, and oversight | 26 | 4 | +21 [12, 30] | HUMAN_STORY |
| Share of all 141 with a story | 37 | | 26% [19, 33] | PARTIAL |

The aim result is the weak one: its interval nearly touches zero and three
tests were made without correction.

## Exploratory

- Captures are far more common among the played moves (22 against 2). Among the
  81 pairs of quiet moves the story still fits 19 against 1.
- Before 1900 the story fits 16 of 47 mistakes, from 1900 on 21 of 94.
- 189 of the 2891 moves were good but looked bad at low depth; for 57 a single
  later move is what makes them work.
- 29...Bxh2 in Spassky–Fischer 1972, game 1, often called a blunder, stays
  within 10 cp of the best move at depths 12–14 here. The module does not call
  it a mistake.

## Prior work

That human errors tend to look good at low depth, and the depth at which they
stop doing so, was measured on 1.08 million modern moves by
[Biswas and Regan](https://rjlipton.com/2015/10/06/depth-of-satisficing/)
(2015). The pull result repeats this on older games. The named aim and oversight, each
tested by forbidding the move, are what is added here.

## Limits

SF16, one search per question, no game history. The comment fits; it does not
show what the player thought. Time trouble, positional judgement and
misremembered theory leave no trace here. 35 mistakes had no comparable
unplayed move. Dates and moves come from an unverified
[mirror](https://github.com/rozim/ChessData) of pgnmentor.com.

## Next

Sacrifices and traps are not read yet: in the Immortal Game, 18.Bd6 gets no
idea although it invites ...Bxg1. Add "if the opponent takes, this punishes"
and test it on games of other masters.
