# Preregistration v3 design memo: fresh independent sample for the LLM-reasons test (2027-01-01)

**Sentence for a learner: none.** Draft design memo; no v3 prompts, answers or sample exist yet.
Base `aaa103b3`. It answers the two limits of [LLM_REASONS_V2](LLM_REASONS_V2_20261230.md):
Holm-adjusted `0.0771` over the two runs and a single flipped pair moving `p` to
`0.065--0.092` (LOO 0.0654, worst flip 0.0923, both 0.1460).

## Why a new sample, not a re-test

- v2 primary endpoint: 27 vs 19 of 56, exact McNemar p = 0.0386; with v1 the two-look
  Holm threshold is 0.025 and Holm-adjusted p is 0.0771. 7 of the 10 gains copy the
  engine candidate (candidate-free 11 vs 10, p = 1.0).
- The §6.8 47-game cluster interval [3.4, 26.2] is UNVERIFIED (no `game_id` in the
  committed rows; [GAME_CLUSTER_CI](GAME_CLUSTER_CI_20270101.md)).
- Re-scoring the same 56 pairs cannot make the claim confirmatory. v3 is a new,
  independently sampled set of pairs with its own preregistration commit.

## Design fixed before any answer

1. **Primary endpoint (one only):** LINES vs BLIND on the new pairs, exact two-sided
   McNemar test, alpha = 0.05. With one confirmatory test no Holm step is needed; if a
   second confirmatory endpoint is added, its family is fixed in the prereg commit and
   Holm gives threshold 0.025 (0.05/2).
2. **Independent sample:** new games not in v1 or v2 (pair overlap 0 and game overlap 0
   verified and printed at freeze); a new deterministic selection seed named in the
