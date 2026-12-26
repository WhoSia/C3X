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

## The same words for small mistakes

> `1r1q1rbk/6bp/2np4/p2Np3/R1B2p2/1PP4Q/5PPP/4NRK1 w`, Damaso–Maga 1992. 23.Nf3 runs into
> **...e4**. It threatens ...exf3, taking the knight. After 23.Qd3 the queen guards e4
> and takes there.

The first and last sentence came from [c3x_better_move](BETTER_MOVE_20261224.md). The
middle one is new: a third of those texts had ended at the name of the reply. Those
mistakes are smaller and read at depths 12 to 15, so the test was repeated
([reply_words.py](../../research/active/dynamics/reply_words.py), rules pushed in a3c1d169
before any search on these games). 360 games of 1991 to 1993, one mistake each, until 100 replies
were named.

| | |
|---|---|
| The text already said what the reply does | 14 of 100 |
| New answer among the other 86 | 37, 43% [33, 54] |
| Another legal move forbidden instead passes | 2 of 96, 2% [1, 7] |
| Stockfish 17.1 confirms the second move | 26 of 33, 79% [62, 89]; 8 not asked, no clear preference there |

**USEFUL, TRUST**; gates pass. All 41 texts were read before they went into `story`: no
recaptures and no answers to checks among them, because those filters were already in
place. 13 of the 41 are of the plain kind: "it attacks this piece and will take it".

## Next

Replies and refutations that stay silent: 42 of 113 and 49 of 86. What do they do?
Reading suggests trades into a better ending and squares taken away; nothing is counted yet.

Result files (Drive, Claude_R36_workspace), SHA-256:
[refutations](https://drive.google.com/file/d/1BBuRsG8MnlMA1Ei6t3p-b1IXhDFc5Jem/view) 9c1eb8a51c6b7a5cd8f253cb36b0102ddf59c68baec7d9bd9f96c654d8a2b600,
[replies](https://drive.google.com/file/d/1kPjZwLHi_0SFNBrw9w0Owo09-Pu21wfG/view) c44f356cda7ce699627e62de56271a1da4069e5f77f56df59d0bc5161f2d046c.

The 120 refutation rows were rerun from the public games on 2026-12-26 and
stored in [refutation_words_20261224.json](../../research/active/dynamics/refutation_words_20261224.json);
the after-reading column came back (113; 18; 53 of 95; 42) and 17.1 confirmed
51 of 61. What the 42 are and the 17.1 re-ask: [SILENT_REFUTATIONS_20261226](SILENT_REFUTATIONS_20261226.md).
