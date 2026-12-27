# The 42 silent refutations: what they are, and what Stockfish 17.1 says — 2026-12-26

Claude, base main 20e162cb. Target: Chess concepts. [Refutation words](REFUTATION_WORDS_20261224.md)
left 42 of 113 refutations without a word: 33 with no answer and 9 whose only
answer was TAKES, held back. Reading suggested trades into a better ending and
squares taken away; nothing was counted. This unit reran the study from the
public games to keep its rows, counted what the 42 are, and asked Stockfish
17.1 the same questions on them.

**Answer.** The 42 are not one thing: 18 are quiet piece moves, 14 captures
(9 of them the held-back TAKES), 6 pawn moves, 3 king moves and 1 check; 17
reach a queenless ending. Of the reading's two guesses, a trade into an ending
fits 7 of the 42 by a rule fixed before counting; squares taken away had no
rule and is not counted. Of the 33 without any answer, 24 had a 100 cp threat
that the half-gap ban test turned down and 22 a needed next move; 2 had no
candidate at all. Asked again by the same rules, **Stockfish 17.1 names a word
for 11 of the 42 (THREAT 6, NEXT 5) and keeps a pawn for 3 more; 28 stay
without a word in both engines** (one of them is only an INACCURACY there).
For 24 it names the same refutation and for 18 another. No product sentence is added.

## What was rerun

The stored rows of [REFUTATION_WORDS_20261224](REFUTATION_WORDS_20261224.md)
were on Drive only. The same design was run again on the public sources with
the repository's own code:

- games: rozim/ChessData `aaadf90e`, Corus 2004 to 2010, 1,888 games, the same
  SHA order and seed; 360 games, the same as the report;
- engine: Stockfish `sf_16` 68e1e9b3 with the edits of
  [build_castling_engine.py](../../research/active/rule_state/build_castling_engine.py),
  network `nn-5af11540bbfe.nnue`, bench 2,593,605, capability probe pass;
  second engine Stockfish `sf_17.1` 03e27488 with
  [build_reason_engine_171.py](../../research/active/rule_state/build_reason_engine_171.py),
  bench 2,015,154 (historical typo; official sf_17.1 bench is 2,030,154), capability probe pass. The machine had no gcc or make, so
  both were compiled with zig c++ 22.1.8 and the bench numbers confirm the
  build;
- rows: `refutation_words.py` functions called unchanged from a temporary
  driver on 4 threads, resumed from a per-row checkpoint; 122 rows in the last
  block, the first 120 kept as in `main()`.

| After reading (the column the state uses) | Reported | Rerun 2026-12-26 |
|---|---|---|
| Refutations (120 minus 7 that are themselves recaptures) | 113 | 113 |
| A tactic from the old dictionary | 18 | 18 |
| New answer among those without one (THREAT + NEXT) | 53 of 95, 56% [46, 65] | 53 of 95: THREAT 24, NEXT 29 |
| Silent | 42 | 42: no answer 33, only TAKES 9 |
| Stockfish 17.1 confirms THREAT or NEXT | 51 of 61, 84% [72, 91] | 51 of 61 |
| Stockfish 17.1 confirms the kept pawn | 11 of 13 | 10 of 13 |

The as-registered column (120, 21 old, 67 of 99, TAKES 13) was not re-derived.
Two NEXT filters were added to the code after that run (commit `a6cb805d`:
T that only takes back, T that only answers a check). With the code as it
stands the same 120 rows give 21 old, 54 of 99 THREAT or NEXT and 10 TAKES
(the report's 67 is 54 plus 13 TAKES); three TAKES rows could not be matched.
One kept-pawn answer of 13 also differs (10 against 11). We did not change
the code or the reading.

## What the 42 are

Rules fixed before counting (in
[silent_refutations.py](../../research/active/dynamics/silent_refutations.py)):
X is the refutation move; the settled line runs from X to its quiet point
(`c3x_scene_facts.settle`); **TRADE**: in it the count of non-pawn pieces falls
by at least 2, no queens are left at the quiet point, and X's side has at
least the material it had before X; **ENDING**: the quiet point has no queens.

| X | All 42 | No answer 33 | TAKES 9 |
|---|---|---|---|
| Quiet piece move | 18 | 18 | 0 |
| Capture | 14 | 5 | 9 |
| Pawn move | 6 | 6 | 0 |
| King move | 3 | 3 | 0 |
| Check | 1 | 1 | 0 |

- Quiet point without queens: 17 of 42 (14 of the 33, 3 of the 9 TAKES).
- TRADE by the rule above: 7 of 42.
- Candidates the half-gap test turned down, among the 33: a THREAT in 24
  (100 cp or more after a pass, new) and a NEXT move in 22; 2 had neither
  (Radjabov–Aronian 2007, Short–Cheparinov 2008). The turned-down THREAT gave
  back a quarter of the loss on average in 9 of the 24 and half of it at all
  three depths in none.
- "Squares taken away" had no rule fixed before counting and is not counted.
- All three king moves are endgames with no queens and two non-pawn pieces
  left (Spoelman–Nepomniachtchi 2008, Radjabov–Aronian 2007,
  Mecking–Kasimdzhanov 2009).

## Asked again in Stockfish 17.1

[silent_refutations.py](../../research/active/dynamics/silent_refutations.py)
reads the re-ask stored in `silent_refutations_20261226.json`:
`c3x_game_story.deepen(correct=True)` and `c3x_reply_purpose.purpose` at
depths 18 to 20 on the same position and mistake, with 17.1's own line.
Same refutation means the same ply and move as Stockfish 16's.

| Of the 42 silent in 16 | All 42 | Same refutation 24 | Another refutation 18 |
|---|---|---|---|
| THREAT | 6 | 2 | 4 |
| NEXT | 5 | 2 | 3 |
| TAKES (kept pawn) | 3 | 3 | 0 |
| No answer | 28 | 17 | 11 |
| Still an old tactic word | 0 | 0 | 0 |

Examples, in 17.1's own line from the mistake:

> `4r1k1/3p2pp/p1b5/1p2np1q/2pRPP2/2P3P1/PPBQ2P1/5NK1 b` Zuniga–Stefanova 2004.
> 25...Nf7 runs into 26.exd6; 17.1: it threatens d7 (forbidding d7 alone
> gives back the gap: -9, 19, 6 against -81, -86, -88).
> `8/pp2n1nk/3p1p2/1Nq4p/2P1rPp1/1P6/1BQ3PP/5R1K b` Hou Yifan–Jonkman 2007.
> 32...f5: 16 named 33.fxe5 with no word; 17.1 names 33.Qc3, which threatens
> Qxg7#.
> `4r3/6bk/2b3pp/1p3p2/5P1P/2nB2Q1/3R1BP1/q4NK1 b` Nijboer–Tiviakov 2004.
> 52...Be4 runs into 53.h5; 17.1: Qh3 has to follow (forbidding Qh3 leaves
> -4, -2, -1).
> `rn1q1rk1/pb1pbppp/5n2/1ppp4/2P4N/2N3P1/PPQ1PPBP/R1B1K2R w` Kamsky–Adams
> 2006. 10.b3 runs into 10...Nc6; 17.1: Nd4 has to follow (-47, -42, -45
> left when it is forbidden).

Of the 28 without a word in 17.1, one is no longer a mistake there but an
INACCURACY (Mamedyarov–Aronian 2006). The 9 TAKES of 16 kept a pawn in 3 of
9 in 17.1 (Ivanchuk–Radjabov 2009, L'Ami–Naiditsch 2006, Braun–Reinderman
2008).

## What it means

- The silence of the 42 is partly Stockfish 16's. In 17.1 about a quarter of
  them (11 of 42) get a THREAT or NEXT word by the same rules, 4 on the
  refutation both engines name and 7 with another refutation of its own.
  Another engine's answer is a lead for
  a fresh test, not a sentence to tell: `story` and `why` stay silent there.
- A quiet piece move is the commonest kind (18 of 42) and a capture the next
  (14); a trade into a queenless ending fits 7. No single new answer covers
  the rest; "squares taken away" is still only a reading.
- The 42 are fewer than 16's count suggests, and the 28 that stay without a
  word in both engines are the honest remainder of this sample.

## Limits

- The same games that were read: the counts are a diagnosis after the result,
  not a preregistered test. No new games.
- 17.1's answers are its own refutations and lines by the same rule, not
  confirmations of a 16 statement (16 had none). It picked another refutation
  in 18 of 42.
- Both engines were built with zig c++ and their bench numbers match; depths
  18 to 20, no game history. One TAKES answer and the as-registered TAKES
  count differ from the first run (see above).
- "Trade" is a board fact (piece count, queens, material), not a claim that
  the ending is the reason. "Squares taken away" is not counted.

## Next

The 11 THREAT and NEXT words that 17.1 found, and the 3 kept pawns, are the
first candidates for a preregistered test on a fresh tournament series; the
28 that both engines leave silent are not promised a sentence.

## Result files

[refutation_words_20261224.json](../../research/active/dynamics/refutation_words_20261224.json),
120 rows, SHA-256 `6cf339e599d9ff39adcfb8dd18f47ee10e26213c42a8e962cee7b22fb54d6848`;
[silent_refutations_20261226.json](../../research/active/dynamics/silent_refutations_20261226.json),
42 rows, SHA-256 `4296d0128de9ec40fd87330b4f6807cb839b608c885de8619aaa06cce902adf7`.
