# The right square, but the wrong piece — 2026-12-28

Claude, base main 78c62614. Target: Human transfer, one of the seven forms of the
[guide](../reference/COMMENTARY_GUIDE.md) that nobody had tested. `story` can now say:

> `r4rk1/1p3pbp/1pn3p1/1BppNb2/5B2/2P1P3/PP1N1PPP/R4RK1 b - - 0 14`, Moser–Lurje 2006.
> 14...Bxe5 takes back at once, and runs into 15.Bxc6. **Taking on e5 is right, but with
> the knight, not the bishop; every move to another square costs at least half as much.**

Until today it named 14...Nxe5 and left the learner to think that his idea was wrong.

**Answer.** Of 1815 mistakes, 79 (4%) share the square with the better move, and in 39 of
them, 2.1% [1.6, 2.9], the square really matters. Stockfish 17.1 agrees in 32 of 36.
**SOME, TRUST: it goes into `story`.** The sister sentence, "the rook has to move, but to
c6", passed its rules too (72 cases, 17.1 agrees in 46 of 51) and is **not** told: it says
nothing, see Reading.

## Test

[half_right.py](../../research/active/dynamics/half_right.py), rules pushed in bf14c6ec
before any search on these games; code under test
[c3x_half_right.py](../../product/c3x_half_right.py). 2800 games of 2006, 2306 with two
ratings, one mistake per game: at least 80 cp lost at depths 14, 15 and 16. That the better
move and the played one share a square is a coincidence until the best move to **another**
square loses at least half as much at all three depths. Then the half is NEEDED.

| Of 1815 mistakes | Same square, other piece | Same piece, other square |
|---|---|---|
| Shared with the better move | 79 | 352 |
| NEEDED | 39 | 169 |
| Another square, or another piece, is as good | 31 | 132 |
| The depths disagree | 9 | 35 |
| No other move by the rules | 0 | 16 |
| Told (for a piece: only if it was not attacked anyway) | 39, 2.1% [1.6, 2.9] | 72, 4.0% [3.2, 5.0] |
| Stockfish 17.1 says the same | 32 of 36, 89% [75, 96] | 46 of 51, 90% [79, 96] |
| Fits the played move / an equally bad unplayed one (1477 pairs) | 18 / 7, +0.7 points [0.1, 1.4] | 58 / 50, +0.5 [-0.7, 1.8] |
| Verdicts as registered | SOME, TRUST, HUMAN | USEFUL, TRUST, UNCLEAR |

Gates pass: both `bench` numbers, three mistakes repeated identically.

## Reading

All 39 sentences about a square and 60 of the 72 about a piece were read (all 52 where the
better move is quiet, and 8 captures or checks).

- **Square.** 25 of the 39 are captures: the pawn takes back where the queen, a bishop or a
  knight should, or the other way round (17.bxc3 for Qxc3 in the development games). A
  commentator says this. Three of the 39 stand in check. Nothing was removed.
- **Piece, removed as a sort.** "The knight has to move, but to f2, not e5", when 28...Nf2+ is a
  fork: the point is f2, not that the knight moves. The counts agree. The label fits
  equally bad moves that nobody played as often (50 against 58), and in 50 of the 72 no third
  square of that piece works either (measured after the result, exploratory), so the sentence
  says no more than the name of the better move. The rules fixed in advance would have let
  it in; the clause on empty sorts keeps it out.
- Five whole stories were made with the new code. The sentence appeared in one, above, and
  stayed silent where the two lines of a scene contradicted their scores (34...Nce5,
  Sarquis–Amed 2006).

## What it means

- "Right square" is said only after a check that has nothing to do with the played move:
  what happens on all other squares. In 40 of 79 shared squares that check fails or is
  undecided, so the bare coincidence would mislead half of the time.
- It is rare: about one mistake in fifty. That is the edge of what the guide calls worth a
  sentence. It costs three short searches for each error that `story` tells.
- For the square the played moves fit more often than unplayed ones, but by a margin that
  just clears zero, on 18 against 7. "People often get half of it right" is not said.

## Limits

- 338 mistakes have no equally bad unplayed move, among them 21 of the 39: captures often
  have no like. The comparison with unplayed moves speaks for the others only.
- NEEDED at depths 14 to 16 and half of the loss, no game history. `story` reads errors at
  depth 20 and tells the sentence only if both name the same better move.
- Two versions of one engine family; rated over-the-board players of 2006; nobody but the
  author has read the sentences. What the player had in mind is not known.
- The preregistration says that the runner was tried on 43 development mistakes; it was 41.

Result file (Drive, gzip): [half_right_20261228.json.gz](https://drive.google.com/file/d/1doGDBtv0GstYicbDVyBeRYRJ0xNKRGhv/view), SHA-256 of the JSON
6ba88a0d965524d3b346bd80350f6dc5b01121c9562d82f5b7fd9eed21d67664.
