# A second engine gives the same reasons — 2026-12-23

Claude, base main 1775aab6. Program target: Search and planning. What a learner
can rely on: "A is better than B because of this move" is not a quirk of the
one engine we asked.

**Answer.** Stockfish 17.1 has another network and another search. Of 153
comparisons that Stockfish 16 separates, it prefers the same move beyond its own
noise in 101 and the opposite one in none; 52 are within its noise. Where both
agree and SF16 had named a reason, the same move is a reason for 17.1 in 51 of
61 comparisons, 84% [74, 92]. A random move of the same comparison is one in 0
of 61. **TRANSFERS.**

## Design

[second_engine.py](../../research/active/rule_state/second_engine.py), rules
pushed in 76ec7e9a before any search of these pairs with 17.1. The pairs are
those of the [first](REASON_COVERAGE_20261223.md) and the
[second survey](AIM_COVERAGE_20261223.md). Same product code, depths 12–15, noise
measured anew. The move switch was ported by
[build_reason_engine_171.py](../../research/active/rule_state/build_reason_engine_171.py).

| Gate | Result |
|---|---|
| `bench`, patched and unpatched 17.1 | 2,030,154 both |
| Reply counts with a move forbidden | exact; unpatched engine refused |
| Clock placebos named | 2 of 303 |
| Five pairs repeated | identical |

| SF16's reason was | Also a reason for 17.1 |
|---|---|
| the reply to the worse move | 35 of 42 |
| the follow-up of the better move | 22 of 26 |
| a pawn break | 6 of 6 |
| castling | 1 of 1 |
| refused by SF16 | 21 of 182 (12%) |

Online blitz: 28 of 34. Tournament games: 23 of 27. With 17.1's own lines, 61 of
its 101 comparisons get a reason, close to SF16's share.

The first launch stopped before any search: the stored rows of the first survey
carry no positions, on purpose. They were rebuilt from the private archive by
case hash and are not in the published result.

## Limits

- Two versions of one program family are not two schools of chess. An engine
  of another kind (Leela) would be a harder test.
- In a third of the comparisons 17.1 sees no clear difference. A gap SF16 is
  sure of can still be nothing.
- Pairs were chosen with SF16, so this does not measure what 17.1 finds and
  SF16 misses.
- **HOLD:** Stockfish 18 and 19. Their networks sit in Git LFS, which these
  sessions cannot reach (403).
