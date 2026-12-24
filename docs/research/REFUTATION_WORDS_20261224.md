# What the move that refutes a mistake does — 2026-12-24

Claude, base main 8a627db1. Target: Chess concepts. `story` can now say:

> `5r1k/ppR3b1/4Q2p/1P3p2/3q1P2/6NK/3r3P/7R w`, Lie–Muzychuk, Wijk aan Zee 2010.
> 33.Rxb7 runs into **...Qf2**. It threatens ...Qg2+, which attacks the king on h3
> and the rook on b7 together.
> `1rr3k1/6pp/p2p1p1P/3P4/nqnQ2P1/1N1B1P2/PP6/1KB4R w`, Almasi–Naiditsch 2006.
> 27.Qe4 runs into **...Na3+**. It needs ...Nc3+ to follow, a fork of king and queen.

Until today both scenes stopped at the name of the move.

**Answer.** The dictionary of tactics (fork, pin, open line, free capture) had a
word for only 21 of 120 refutations. For 67 of the other 99 one of three new
answers is confirmed. Verdicts as registered: **USEFUL**; **TRUST** for the threat and
the needed second move; **HOLD** for "it wins a pawn", which is not told.

## What was built

[c3x_reply_purpose.py](../../product/c3x_reply_purpose.py). X is the refutation.

- **THREAT.** The other side passes; T is what X's side plays then. It must gain
  100 cp and be new.
- **NEXT.** Otherwise T is X's side's next move in the line.
- For both, T alone is forbidden while X stays allowed. T is told only if half of
  the loss is gone at depths 18, 19 and 20. How X makes T possible is read from the board.
- **TAKES.** X captures and still has a pawn more when the line is quiet.

## Test

[refutation_words.py](../../research/active/dynamics/refutation_words.py), rules
pushed in 93e0eb26 before any search on these games. Wijk aan Zee 2004 to 2010, one
refutation per game, 360 games, 200 mistakes read at depth 20. Corus 2003 was used for
development only.

| | As registered | Without empty answers (after reading) |
|---|---|---|
| Refutations | 120 | 113 |
| A tactic from the old dictionary | 21 | 18 |
| New answer among those without one | 67 of 99, 68% [58, 76] | 53 of 95, 56% [46, 65] |
| Another legal move forbidden instead passes | 5 of 120, 4% [2, 9] | |
| The opponent's best answer to the better move, forbidden instead | 0 of 38 | |
| Stockfish 17.1 confirms threat or second move | 57 of 69, 83% [72, 90] | 51 of 61, 84% [72, 91] |
| Stockfish 17.1 confirms the kept pawn | 11 of 13, 15 needed | not told |

The left column includes TAKES (13), the right one does not. Gates pass: both
`bench` numbers, both engines can forbid, three cases repeated identically.
The old dictionary fits 5% of the legal moves at the same places, so a tactic there
is no accident either.

## What reading the answers removed

All of them were read after the result, as [the parallel unit](BETTER_MOVE_20261224.md)
taught the same hour. Three kinds were true and empty; the product no longer says them:

- 7 refutations are recaptures;
- in 4 the second move T only takes back what was just captured;
- in 1 T only answers a check.

These three filters came after the result. The registered limits also hold in the right column.

## Limits

- 42 of 113 refutations still have no word: exchanges, slow squeezes, endgames.
- NEXT is weaker than THREAT: "17...Nxd5 needs ...f4 to follow" says which two moves
  belong together, not what they achieve. 17.1 confirms 29 of 37 of these, 22 of 24 threats.
- Masters of one tournament series, two versions of one engine family, no history.
  "Needed" means needed in this search.
- Nobody but the author has read the sentences. Four whole stories were told with them;
  a game takes two to four minutes, two at a time.

## Next

The same words for the replies that `c3x_better_move` finds at depths 12 to 15: 24 of 67
sentences there end at the name of the move. The threshold was not tested at those depths.
Result file SHA-256 9c1eb8a51c6b7a5cd8f253cb36b0102ddf59c68baec7d9bd9f96c654d8a2b600.
