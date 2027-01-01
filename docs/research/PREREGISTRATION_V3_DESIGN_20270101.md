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
   prereg commit; source file and every prompt/sample hash sealed before any answer.
   Same source family and pair rule as v2, so only the games are new.
3. **Target power (exact binomial discordant-pair power, same formula as the Q308
   re-analysis):** at the v2 observed rates (BLIND only 2/56, LINES only 10/56)
   n = 56 pairs gives 0.566, n = 112 gives 0.907, n = 140 gives 0.960, n = 168 gives
   0.985. If the true effect is half as large (1/56 vs 5/56), n = 168 gives 0.791,
   n = 224 gives 0.905, n = 280 gives 0.959. **Target: n >= 112 pairs** (one pair per
   distinct game, i.e. >= 112 independent clusters) for the observed effect, or
   n >= 224 pairs to keep 0.90 power at the halved effect.
4. **Cluster-aware reporting:** every row stores its `game_id` in the committed JSON.
   The primary interval is the game-level cluster bootstrap over independent games
   (10,000 resamples, seed fixed in the prereg commit); Wilson and row bootstrap are
   reported beside it. With one pair per game the clusters are singletons by design;
   more than one pair per game is allowed only with the design effect reported and the
   sample inflated or the cluster bootstrap alone used.
5. **Secondary endpoints, exploratory only:** `same_move` split, candidate-free
   confirmed, recapture removal, control arm. They are labelled exploratory in the
   report and never replace the primary endpoint.
6. **p-hacking bans:**
   - One look. No interim peeking, no grading before all answers are stored and sealed.
   - Sample size, seed, game list and hash are frozen in the prereg commit; no pair is
     added or dropped after answers are read (ungraded pairs stay in the denominator).
   - No stopping early, no sample extension, no switching the primary endpoint or its
     alpha after seeing results.
   - Report the exact p, the discordant cells, the one-flip sensitivity, the Holm value
     if a family is fixed, and every deviation. A null result is reported as null.
   - Any deviation goes into `DEVIATIONS.md` with its timestamp, before analysis.
   - The result report cites this prereg commit and the sample freeze hash.
