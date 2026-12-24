# "Right idea, one move too early" is seldom true — 2026-12-24

Claude, base main b3c2b877. Target: Human transfer. What a learner can read:
nothing in the product. By hand, where both engines agree: "7...Bb7 is the right
idea a move too early; 7...e6 first, and the bishop still goes to b7."

**Answer.** Annotators like this sentence, and the engine's lines seem full of it:
in 66 of 250 stored pairs, 26%, the rejected move comes back later in the better
move's line. Asked against the opponent's three best replies it survives in 24 of
540 mistakes, 4% [3, 7]: **SOME**. Stockfish 17.1 agrees in 10 of the 24, 42% [24, 61]:
**NOT_CONFIRMED**. It does not go into the product.

Mistakes that were played are right ideas a little more often than equally bad moves
that were not: 19 against 8 of 426, +2.6 points [0.2, 4.9]. **HUMAN**, by a hair.

## What it teaches

- **A move in a line is not a plan.** It is there because the opponent cooperated.
  One reply more, and 26% become 4%. The same trap as with reasons.
- The first example of [COMMENTARY_GUIDE](../reference/COMMENTARY_GUIDE.md) was
  itself this mistake (17.a4 after 17.h3) and was withdrawn before the run.
- In 58 of 540 the move is fine after the *best* reply alone. Said with that
  condition, "if Black answers ...Ne8, then a4", it may be true more often. Not tested.

## Design

[right_idea.py](../../research/active/dynamics/right_idea.py), rules pushed in
b3c2b877 before any search on these games. 755 games of British tournaments of the
1960s and 70s, one mistake each: 50 to 300 cp at depth 14, still 40 at depth 16.
After the best move and each of the three best replies, the played move must be
legal and cost at most a quarter of what it cost before; the best reply and one
more must agree. The twin is an unplayed move about as bad.

| Gate | Result |
|---|---|
| `bench` 16 and 17.1 | 2,593,605 and 2,030,154 |
| Ten games repeated | identical |

## Where both engines agree

| Position | Played | First | Then the played move costs |
|---|---|---|---|
| `rnbqkb1r/4pppp/p2p1n2/1p6/3NP3/1BN5/PPP2PPP/R1BQK2R b KQkq - 1 7` | 7...Bb7 | 7...e6 | 11, 26, 12 cp after Be3, a3, Bg5 |
| `3qr1k1/2Rn1pp1/1p4bp/3N4/3P4/1PQ3PP/6BK/8 b - - 3 31` | 31...Nf8 | 31...Kh7 | 0, 12, 0 after Qc6, h4, Qd2 |
| `r1q2rk1/1p1bppbp/2np2p1/p7/2PP1N2/1P4PP/PB1Q1PB1/3R1RK1 b - - 3 17` | 17...Bh6 | 17...Re8 | 0, 23, 0 after Rfe1, Kh2, Bc3 |

## Limits

Three replies, one move ahead. In 8 of the 24 the second engine does not even
find the move a mistake of 40 cp; the smaller the mistake, the less there is to agree on.
Result file SHA-256 ad6b3ec92ec1ea12951428b8bb40a7ce61b201614e858a40749d30912d7698ff.
