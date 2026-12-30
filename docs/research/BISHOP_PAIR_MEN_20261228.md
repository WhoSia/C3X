# The bishop pair counts, and more so as the board empties — 2026-12-28

Claude, base main b04846cd. Targets: Mechanistic features, Product. `story` says "White loses
the bishop pair", although [the last test](PAIR_AND_FILE_20261224.md) could not show that a pair
brings anything. Now it can be said with support:

> `2r1k3/7p/1p2bp2/2n3p1/PB2PP2/2R1K3/2B4P/8 b - - 0 35`, Mamedyarov–Karjakin 2018. White has
> bishops on b4 and c2. Put a knight on either square and Stockfish 16 takes 63 to 76 cp from
> him; when one of the two is a knight already, the second bishop brings only 14 to 27.
> **"Two bishops are worth more than twice one bishop, and most of all with few men on the
> board."**

**Answer.** Two engines agree, after a control. Above what two bishops on squares of *one* colour
bring, the pair is worth about 14 to 18 cp with 25 men or more, 39 cp with 17 to 24, and 62 to
68 cp with at most 16. It is an average: a search cannot say of one position whether the pair
counts there. `story` keeps the clause as a bare difference and does not say "here".

## Design

One side has two minor pieces and no other bishop. Bishop or knight is put on each of the two
squares; nothing else changes and no man leaves the board. I = E(B,B) - E(B,N) - E(N,B) + E(N,N),
its own side's view, is what the two bishops bring together. PAIR: the side really has two
bishops. APART: it has not, and the squares differ in colour. ALIKE, the control: the squares
have one colour. 23,645 games of nine players no study had read; 99% intervals.

- [bishop_pair_men.py](../../research/active/inspector/bishop_pair_men.py), rules pushed in
  f00b5a8f: static network of SF16, then 1000 PAIR cases per band searched at depth 12.
- [pair_in_place.py](../../research/active/inspector/pair_in_place.py), rules pushed in 83b443c2,
  the band of 25 men and more added in f1e6c9cb: up to 2000 APART and 2000 ALIKE per band,
  searched. None had been searched before.

All gates pass: both `bench` numbers, repeats, 200 boards equal to the audited evaluation,
interaction 0 in the accumulators and at most 1 raw unit in the piece-square part.

## Results

| cp | At most 16 men | 17 to 24 | 25 and more |
|---|---|---|---|
| Network, PAIR, two cohorts | +35, +35 | +24, +23 | +17, +16 |
| Network, APART minus ALIKE | +31, +25 | +7, +4 | -3, -2 |
| Search, PAIR: SF16, SF17.1 | +33, +39 | +36, +36 | +24, +26 |
| Search, APART minus ALIKE, SF16 | +62 [48, 75] | +39 [28, 51] | +18 [10, 27] |
| the same, SF17.1 | +68 [55, 82] | +39 [28, 51] | +14 [6, 24] |
| Search brings 20 cp or more, APART / ALIKE, SF16 | 54% / 38% | 52% / 39% | 51% / 40% |
| Ratio of the two shares | 1.44 [1.31, 1.59] | 1.36 [1.24, 1.48] | 1.30 [1.18, 1.43] |

Verdicts as registered. First study: SHOWN, SHOWN, NOT_SHOWN; GROWS (few minus many men +18 and
+19 cp). Second study: COLOUR in all three bands; PLACE is UNCLEAR, NOT_PLACE, NOT_PLACE.

## A decision taken and taken back

By the rule of the first study the clause was withdrawn with 25 men and more (16752c03): there
the network alone gives two bishops of one colour as much as a pair. The second study then showed
that the network alone sees little of what the colours bring, 4 to 7 cp against 39 in the search.
So the first rule had judged the full board by the weaker instrument, and the search had never
been asked for the control there. That question was registered, asked, and answered for the pair.
The clause is back everywhere, and the two scenes in the
[classical games](../user/CLASSICAL_GAMES_IDEAS.md) that had lost it are restored.

## What it means

- The textbook is right on both counts, the pair and the emptier board. The study of 12-24 slid a
  bishop to a square of the other colour and read the static network only. It missed the effect
  because the network alone hardly carries it; its verdict NOT_SHOWN stays correct for what it asked.
- An average is not a reason in one position. SF16 and SF17.1 agree on the sign in 76 to 81% of the
  positions, so the search does measure something in place. But it "finds" the pair in about 4 of
  10 positions that have none: what a knight on that square attacks weighs more than the pair.
  Four searches per scene would lend the sentence a certainty that it does not have.
- A static result about a piece should not remove a sentence before a search has been asked the
  same question, control included.

## Limits

Depth 12, one family of engines, strong players' games. A swapped piece may stand where no game
would put it, in the control as well. In the control the interaction is not zero: it falls to
-13 and -19 cp with few men, where two bishops of one colour are a poor team, so the difference
to it is larger than what a pair adds by itself (+33 to +49). The bands differ in
queens and pawns too; the emptier board is a tendency, not a cause. Growth within the search was not
a registered question. Exactly one side has the pair in about 5% of positions with at most 16 men,
23% with 17 to 24 and 27% with more.

Result files (Drive, gzip), SHA-256 of the JSON:
[bishop_pair_men](https://drive.google.com/file/d/1NAcMCML37am2KFPl2JyDGnV6ZMC-Ac62/view) f1fe154c618d7449e2a125de575acdd0c479d9ea5d84cd9226063443364930e2,
[pair_in_place](https://drive.google.com/file/d/1IldXq00yiBwSfL9qWADKQfbmEhd89ulI/view) d906220b5617ad66a56cb75847b1c1f3cff812c03d924384e60c8c30f54cb2f6,
[pair_in_place_many](https://drive.google.com/file/d/1r9ySLLD8gWr9VvxwL22iZ3T4GjpMDOAq/view) 4316d11d6145842a4df8a99dc7e680dce01eea06f13b9e6710f31e8b7dc2086c.
