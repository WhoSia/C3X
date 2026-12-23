# The bishop colour price survives search — 2026-12-23

Claude, base main 584c3ea3. Follows the
[static piece-swap test](BISHOP_COLOUR_SWAP_20261223.md).

**Answer.** The network's price for an own pawn on the bishop's colour is not a
shortcut that search removes. At depth 12 the step costs a bishop 7.3 cp more
than a knight with more than 16 pieces on the board, and 4.6 cp more with 16
or fewer. The static price is smaller with few pieces but not absent.

**Correction.** The exploratory remark in the static report, "no colour cost
with at most 16 pieces", is withdrawn. It rested on 1007 steps. In the larger
cohort the static price there is -3.1 cp [-3.9, -2.3].

## Design

[bishop_colour_search.py](../../research/active/inspector/bishop_colour_search.py):
same edit and regression, bishop against knight, stock SF16, depth 12, new
game per search. Positions with |static| at most 300 cp.

The first run (rules in c506c59a) found only 506 and 131 positions, below the
800 required: every verdict HOLD. The second cohort (dd5dbef2, before any
search on it) takes several positions per game with the game as cluster, rules
unchanged: 4000 positions per group, 2836 and 1736 games, 28,695 steps.

| Gate | Result |
|---|---|
| `bench` | 2,593,605 |
| 20 positions searched twice | identical |
| Random colour bit at depth 12 | 0.7 [-0.5, 1.8] and 1.2 [-1.0, 3.2] |

## Bishop − knight, cp per pawn stepping onto the bishop's colour

| Pieces | Static network | Search, depth 12 |
|---|---|---|
| more than 16 | -5.2 [-5.6, -4.8] | -7.3 [-8.8, -6.0] |
| 16 or fewer | -3.1 [-3.9, -2.3] | -4.6 [-7.3, -2.1] |

| Rule | Verdict |
|---|---|
| A more than 16, search | COST |
| B 16 or fewer, static | COST |
| D 16 or fewer, search | COST |
| T static, few minus many: +2.1 [1.2, 3.0] | FADES_WITH_PIECES |

Obstruction survives too: one more diagonal square is worth +8.0 [5.6, 10.3]
and +4.7 [0.8, 8.8] cp in search. Static results on games that the static
report never used: -5.0 [-5.9, -4.2] and -2.2 [-3.7, -0.6].

Exploratory, search minus static on the same rows: -2.2 [-3.6, -0.8] with many
pieces, -1.5 [-4.1, 1.0] with few. Part of this may be scale: the search score
also carries material scaling and optimism, the static value does not.

## Consequences

- A teaching statement is supported at this level: for SF16, pawns on the
  bishop's colour are a small cost of their own, apart from blocked diagonals.
- The textbook claim that a bad bishop matters most in endgames is not
  reproduced per pawn at depth 12. This does not refute it: endgame harm may
  need a longer horizon, and only balanced positions were used.

## Limits

One engine, one depth, average effects. A knight is the reference, so "cost"
means more than a knight pays. Edited positions without history. Interactions
beyond 150 cp were clipped: 8% of searched steps with many pieces, 15% with
few. Most games in cohort 2 also appear, at other plies, behind the static
report. Games from one week of mostly online blitz.

## Next

Turn it into a comparison feature: when two candidate moves put pawns on
different colours, name the price only if a swap check on that very position
confirms it.
