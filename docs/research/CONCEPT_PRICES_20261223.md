# Which textbook concepts does the network price? — 2026-12-23

Claude, base main f9a374f1. Program target: Mechanistic features. The game
commentary now compares positions only by concepts that passed here.

> Added the same day: when only the defender moves, an attacked piece loses about
> 11 cp, a tenth of the "undefended" rows below
> ([test](LOOSE_DEFENDER_20261223.md)). Those rows are correlations.
>
> 2026-12-24: the open file and the bishop pair were not shown when only one man
> moves ([test](PAIR_AND_FILE_20261224.md)); the pair is confirmed since ([test](BISHOP_PAIR_MEN_20261228.md)). The open file is no longer told.

**Answer.** Of 24 textbook concepts tested at once, 15 are priced by SF16's
network with the textbook sign in two separate sets of games. They come from
all five piece groups. Nine are not shown, among them the knight outpost, the
passed pawn, connected rooks and the rook on the seventh rank.

## Design

[concept_prices.py](../../research/active/inspector/concept_prices.py). The value
of a piece is the network's score with it minus the score without it, with the
layer stack held fixed. A regression compares equal pieces on equal squares, so
a concept must add something beyond the square. Static network, nominal cp,
99.8% intervals (24 tests), game bootstrap.

| Gate | Result |
|---|---|
| Batched evaluation against the audited one | 200 of 200 boards equal |
| Random-bit concept | interval contains 0 in all ten fits |

**First run: HOLD.** The random-bit gate asked for an interval inside ±3 cp,
which the sample could not give. Verdicts below come from a second pair of
cohorts, registered in d9ea47b8 with that gate corrected and everything else
unchanged: 5797 and 6984 positions. A launch in between stopped for lack of
games before computing anything; the size rule was relaxed in 2fbea536.

## Priced, cp in the two cohorts

| Concept | C | D |
|---|---|---|
| Attacked and undefended: knight | -106 | -104 |
| … bishop | -130 | -121 |
| … rook | -134 | -140 |
| … queen | -192 | -163 |
| Knight attacked by a pawn | -118 | -115 |
| Pawn in front of the own king | +28 | +31 |
| Doubled pawn | -22 | -22 |
| Bishop pair | +21 | +16 |
| Pawn defended by a pawn | +18 | +19 |
| Isolated pawn | -16 | -17 |
| Rook on an open file | +15 | +16 |
| Bishop, per safe square | +5.6 | +5.4 |
| Knight, per safe square | +5.1 | +4.5 |
| Queen, per safe square | +3.1 | +4.0 |
| Pawn with a piece in front | -3.2 | -4.8 |

## Not shown

| Concept | C | D |
|---|---|---|
| Knight outpost | +24 [5, 43] | +14 [-2, 31] |
| Knight near the enemy king | +27 [8, 48] | +16 [-6, 36] |
| Rook on the seventh | +32 [-29, 92] | +38 [-11, 89] |
| Connected rooks | +13 [5, 22] | +6 [-1, 14] |
| Rook on a half-open file | -4 [-14, 6] | +7 [-1, 16] |
| Rook, per safe square | +2.1 | +1.9 |
| Queen near the enemy king | +8 | +5 |
| Passed pawn | -5 [-11, 3] | -6 [-12, 1] |
| Own pawn on the bishop's colour | -1.0 [-3.3, 1.0] | -1.6 [-3.7, 0.0] |

Rook mobility misses only the 2 cp margin. "Not shown" is not "absent": the
intervals for outpost and seventh rank allow large effects.

## Consequences

- `c3x_game_story` names shape differences only for doubled and isolated pawns,
  bishop pair, rooks on open files, pawns before the king and undefended pieces.
- Passed pawns surprise: compared with other pawns on the same square and with
  the other concepts held fixed, the network adds nothing on average.
- The effects do not come from the linear piece-square output (at most 6.5 cp,
  for the king's pawns), so they are context the network has learned.
- The bishop-colour price of [the swap test](BISHOP_COLOUR_SWAP_20261223.md)
  was 4.5 cp against a knight. Here, on another measure, it is about 1 and not
  shown. The two questions differ, but the concept is weak either way and is
  not used in the commentary.

## Limits

Correlation within a square, not an intervention on the concept. Removing a
piece can take the position far from normal games. Pins cannot be tested this
way. One network, no search. No neuron is identified.
