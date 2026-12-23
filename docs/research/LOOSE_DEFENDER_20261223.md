# What a defender is worth, and which hidden units carry it — 2026-12-23

Claude, base main 97e6c5c3. Program target: Circuits. A learner can now read:
"an attacked piece loses value for the network when its last defender steps
away, by about 10 cp on average, before any search."

**Answer.** The defence itself has a price: 11.2 cp [6.8, 15.2] and 10.6
[5.8, 15.1] in two sets of games, and only if the piece is attacked. That is a
tenth of the -104 to -192 cp that the [concept screen](CONCEPT_PRICES_20261223.md)
found for undefended pieces by comparing different positions. Most of that
number goes with loose pieces but is not caused by the missing defender.

## Design

[loose_units.py](../../research/active/inspector/loose_units.py), rules pushed in
10139f46. One defender makes one quiet move; the piece it guarded is then
undefended, or the reverse. The value of the guarded piece is the evaluation
with it minus without it, in both worlds, so the defender's own better or worse
square cancels. The attackers stay the same. 12,000 positions, static network.

| Gate | Result |
|---|---|
| Evaluation against the audited one | 200 of 200 boards |
| Interaction in the accumulators, piece-square output | 0; at most 1 raw unit |
| Defender moves between two squares that do not defend | -1.8 [-6.7, 3.0], -0.8 [-5.8, 3.9] |

The first launch ran out of memory before any estimate existed; the storage was
changed, nothing else.

| cp, 99% | Set 1 | Set 2 | Verdict |
|---|---|---|---|
| Attacked piece (1594, 1595) | 11.2 [6.8, 15.2] | 10.6 [5.8, 15.1] | |
| Piece not attacked (5058, 4825) | 1.4 [-0.4, 3.1] | 0.6 [-1.3, 2.4] | |
| Difference | 9.8 [5.1, 14.2] | 10.0 [4.9, 14.9] | NEEDS_ATTACK |

## Units

All of the effect arises after the accumulators, where two halves are
multiplied. Units were ranked on set 1 and judged on set 2.

| Units removed, of 1536 | Share of the net price | 95% of dose-matched sets stay below |
|---|---|---|
| 8 | 22% | 4% |
| 32 | 56% | 7% |
| 128 | 106% | 5% |

By the registered rule: **CONCENTRATED**. The word flatters the result. Units
were picked for a positive effect while others work against it, so shares pass
100%. Exploratory: 770 units help in set 1, and in set 2 they still add up to
17.4 cp. Of that sum the first 32 carry 35%, the first 128 69%; 30 of the 32
keep their sign. So a small group carries much more than its size, and the
rest is spread widely.

## Exploratory: whose move it is

| cp | Set 1 | Set 2 |
|---|---|---|
| Opponent to move | 16.6 | 20.4 |
| Owner to move | 7.7 | 2.5 |
| Opponent to move, no cheaper attacker | 22.8 | 24.0 |

The network seems to know that a loose piece matters most when it can be taken
at once. This was not registered and needs its own test.

## Limits

- An average over many positions, with a wide spread (5% to 95%: -74 to
  +118 cp). It is no reason in one position.
- The effect is larger when the real position is the defended one (22 and 18)
  than when it is the undefended one (0 and 3). The registered average gives
  both the same weight; real loose pieces may be loose because it is harmless.
- One quiet move, one sole defender, no pawns or kings as defenders. No search.
- "Carries this effect" does not make a unit a loose-piece detector. Other
  concepts were not tried on the same units.

## Next

Ask the same units about another priced concept (pawns before the king). If
they respond as strongly, they are general and the group has no meaning of its
own.
