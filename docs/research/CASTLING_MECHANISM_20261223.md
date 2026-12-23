# Castling rights act through the castling move — 2026-12-23

Claude, base main 47cca097. Follows the
[castling-decision ladder](CASTLING_DECISION_LADDER_20261223.md): 47 rights
edges in 13 positions passed the noise and depth gate. Why does the right
shift the preference between two non-castling moves?

**Answer.** Because castling can actually be played later in the search. When
the right stays in the position but its castling move is never generated, 6.5%
of the shift remains [-0.1%, 14.9%]. Rerouting through different hash keys
does not explain these edges. The move need not come soon: forbidding it for
the first four plies keeps 84% of the shift, for the first eight still 52%.

## Design

[castling_mechanism.py](../../research/active/rule_state/castling_mechanism.py),
rules pushed in cb82197f before any search with the modified engine. SF16 with
one change: the castling move of a named right is not generated at plies 1..L
after the root. Rights, keys and evaluation are untouched. Depths 14–18.

| Gate | Result |
|---|---|
| `bench`, nothing blocked | 2,593,605 |
| Stored gaps reproduced, nothing blocked | 47/47 edges, both worlds, five depths |
| Blocking a right that is absent | 0 of 47 edges change |
| perft 1 with none / one / two rights blocked | 43 / 42 / 41 |

## Share of the shift that remains

| Castling by the added right forbidden | Kept | 95%, position bootstrap |
|---|---|---|
| Everywhere below the root | 6.5% | [-0.1, 14.9] |
| Plies 1–2 | 89.7% | [84.4, 93.5] |
| Plies 1–4 | 83.9% | [74.0, 92.6] |
| Plies 1–6 | 64.7% | [48.7, 80.5] |
| Plies 1–8 | 52.0% | [38.6, 65.3] |

| Rule | Verdict |
|---|---|
| N, blocked everywhere | CASTLING_MOVE_NECESSARY |
| T, blocked for four plies | MIXED (low end 74.0%, threshold 75%) |

Descriptive: 1 of 47 edges still passes the gate with the move blocked. In all
47, at least one principal variation of the pair castles by that right (289
of 470 searches).

## Consequences

- For these edges a chess explanation is licensed: the preference changes
  because one side can still castle on that wing. "The engine's hash changed"
  is ruled out as the main cause.
- The effect behaves like an option rather than an immediate threat. An
  explanation should not say that castling next is what matters.
- This answers "through which move", not "why castling helps" (king safety,
  rook activity) nor whether a human should prefer the move.

## Limits

The edges were selected for a large shift, and 13 positions are few. Selection
bias works against the main verdict. The limited blocks leak through
transpositions, so their kept shares are upper bounds. SF16 only, depths 14–18,
synthetic worlds without history. Two rights blocked together, and other
rights than the one added, were not tested.

Tool error: the first launch stopped at an import (repository root missing
from the path) before any search; fixed in c5b06f05, rules unchanged.

## Next

Turn it into a product claim with a check: for a compared pair, report "this
depends on being able to castle kingside" only if the shift passes the ladder
and disappears when the move is blocked.
