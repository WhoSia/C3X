# Does the opponent have to find one particular move? — 2026-12-25

Claude, base main 9b206de9. Target: Human transfer, column 8 of the
[guide](../reference/COMMENTARY_GUIDE.md). `story` can now say:

> `r2qkb1r/pp2ppp1/2p4p/4P2P/3P2n1/3Q2N1/PPP3P1/R1B1K2R b KQkq - 0 13`, Shaw–Diaz
> Montenegro 2005. 13...Qd5 looks active. **White must answer 14.Rh4 at once; after any
> other move more than half of the gain is gone.** He found it.
> `r4rk1/5pp1/pp2pnb1/7p/P1BP2Pq/BQ2PP1P/6K1/R4R2 b - - 4 20`, Furlan–Valic 2005.
> 20...Rfe8 is punished by 21.Bd3 only. White played 21.Bd6, and Black stood well again.

Until today `story` named the reply and left the impression that the move simply loses.

**Answer.** After 687 of 1515 mistakes, 45% [43, 48], one single reply keeps the
advantage, recaptures not counted. Stockfish 17.1 names the same single reply in 91 of
98. **USEFUL, TRUST.** And do not hope for it: rated players found the only reply 545
times out of 676, 81%. That it is a quiet move did **not** make it measurably harder.

## Test

[only_reply.py](../../research/active/dynamics/only_reply.py), rules pushed in 4e4c4ba7
before any search on these games; code under test
[c3x_only_reply.py](../../product/c3x_only_reply.py). 2560 games of 2005, 1964 with two
ratings, one mistake per game: at least 80 cp lost at depths 14, 15 and 16. A reply punishes
if it keeps half of the loss at all three depths; "only" means that the best of all
other replies fails at all three.

| Of 1515 mistakes | |
|---|---|
| One reply punishes, not a recapture | 687 |
| One reply punishes, a recapture | 75 |
| Several punish | 568 |
| The depths disagree | 181 |
| One legal reply | 4 |

| Found by the opponent in the game | | | Difference | Verdict as registered |
|---|---|---|---|---|
| Several replies punish / only one | 451 of 530, 85% | 545 of 676, 81% | +4 points [0, 9] | HARD, partly arithmetic |
| Only one: capture or check / quiet | 273 of 332, 82% | 226 of 290, 78% | +4 [-2, 11] | **NOT_SHOWN** |
| Only one: engine sees it by depth 6 / later | 395 of 473, 84% | 150 of 203, 74% | +10 [3, 17] | HARD, in both halves of loss and of rating |

Gates pass: both `bench` numbers, three mistakes repeated identically. 17.1 was asked about
the first 120 single replies; in 22 it saw no such loss.

## What it means

- "A quiet move is easy to miss" is a commentator's phrase that these games do not
  support, so the product does not say it.
- The depth at which the engine settles on a reply does say something about people. Until
  now `story` mentioned depth without any such evidence. It is an average, no reason in
  one position, and it is not told as one.
- `story` adds the sentence after the refutation. Where it used to say "no single reply
  explains this, no reason is given", it now gives at least this condition.
  It is silent if the opponent punished the move in another way, if the named
  refutation is another move, or if the evaluations of the scene contradict each other.

## Reading

36 of the 687 were read, then three whole stories. In 32 of the 687 the mistake and the
reply both capture: 14.Qxd8 Bxf2+ is the rest of a trade, on another square. As
registered, this kind is removed: 655 remain, 43% [41, 46], 17.1 agrees in 87 of 94, found
516 of 644. Removing it changes no verdict on use or trust. For the quiet contrast the
interval becomes [-3, 10], within the registered limits of EQUAL; the count above stands.
The stories also showed the third silence of the list above, which was then added.

Exploratory, after the result, with those 655: single replies seen only from depth 10 on were
found 33 of 51 times. By rating of the finder: below 2200, 115 of 156; 2200 to 2399, 182 of
228; from 2400, 219 of 260.

## Against exact truth

> `8/6k1/8/5P1P/6PK/8/8/3b4 w`, Nakamura–Hillarp Persson 2005, after 88...Bd1. **White wins
> with 89.g5 only; the five other moves draw.** He played it. `story` said "only", and the
> tablebase says the same.

Not registered at first; asked after the result, following Research Telegram RT-20261224-004.
The first look had 11 positions of at most seven men: 9 agree, 1 not, 1 without contrast.
Too few for a rate, so the same design was run on the next 8000 games of the same file and
order, rules pushed in 8a7b570 before any search
([only_reply_endgame.py](../../research/active/dynamics/only_reply_endgame.py)). Games that
never reach seven men after ply 12 cannot give such a row and were skipped without search
(5511); 513 mistakes, 26 new positions. Truth: Lichess tablebase through MCP-Hub, win > draw >
loss, cursed results as draws.

| Named single reply, at most seven men | First 11 | New 26 | All 37 |
|---|---|---|---|
| The only reply that keeps the best result (AGREE) | 9 | 23 | 32 |
| Best result, but other replies keep it too | 1 | 2 | 3 |
| Not the best result | 0 | 0 | 0 |
| Every reply has the same result | 1 | 1 | 2 |

**Answer.** 32 of 35 comparable, 91% [78, 97]. **TRUSTED**, as registered (lower end at
least .60, at least 20). The named reply never threw away a result. Where it is not alone,
the others reach the same result by another way: `4b3/p7/6P1/1P6/7K/3Bk3/8/8 w` g7, b6 and three
bishop moves; `8/3K1pk1/2R5/5P2/8/8/1b6/8 w` Ke8 or Ke7; `2K5/1P6/3b4/7k/3N1p2/7P/8/8 w` Nb5,
Nf3, Nf5, Kd7, Kd8. `story` stays as it is in such endgames.

Exploratory, after the result: the players found the reply in 25 of the 32 AGREE positions.

Limits of this check: only positions where the depths 14 to 16 already said ONLY; it does not
measure how often the engine misses a single reply. The tablebase ignores the halfmove clock
(two positions stood at 59 and 72). In every position the winning replies reach a capture or pawn
move within 18 plies, inside what the 50-move rule leaves, so no verdict changes. The answers are kept in
[only_reply_endgame_tablebase_20261225.json](../../research/active/dynamics/only_reply_endgame_tablebase_20261225.json)
reduced to the fields used (move and result), copied by hand from the tool output; every move list
was checked against the legal moves of its position. Result
[only_reply_endgame_20261225.json](../../research/active/dynamics/only_reply_endgame_20261225.json),
SHA-256 80e0ff0f8430e4e29f39e50f433f2ad0106edf32893cdb6f2297eb1b39e876a2.

## Limits

- "Only" is a statement about these searches at these depths and about half of the loss,
  not about winning. In 209 of the 655 every other reply even leaves the opponent worse
  off than before the mistake: there the "mistake" carried a threat.
- Whoever replied had just seen the mistake; players who resigned or whose game ended
  there are missing. FOUND says what was played, not why.
- Rated over-the-board players. For beginners the 81% is surely too high; not measured.
- Two versions of one engine family, no game history. Nobody but the author has read the texts.

[Result file](https://drive.google.com/file/d/1SpF8o4PgIlhsHMFNnB6ayT6PLHqT2U7i/view) (Drive, gzip), SHA-256 of the JSON
687f1fd18eb8c7eb3b2096842069588f21e1a72ccc2fe8362d1efb7e648c680d.
