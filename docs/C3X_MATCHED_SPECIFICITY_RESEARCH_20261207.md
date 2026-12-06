# Matched-reply effect specificity — TWIC 1673 diagnostic

2026-12-07 KST. Follow-up to [directional effects](C3X_EFFECT_TRAJECTORY_RESEARCH_20261207.md). Research-only, no product promotion.

## Freeze and method
- Publisher original: Mark Crowther, The Week in Chess 1673, 30 November 2026. https://theweekinchess.com/twic ; ZIP https://theweekinchess.com/zips/twic1673g.zip . CI acquired original bytes, SHA256 bce9991b7b5c299ec72bb72e90252a2c99a84f47917c6b68148384523a8ae71a; PGN SHA256 49fe5ebd6dc3a5383fd9d1ede37d0292331f8928f38a30e9511bf2a23fd2bd07. Do not redistribute publisher archive.
- Deterministic pre-outcome selection (product/c3x_specificity_cohort.py at cf66cf08): 6442 eligible records, 24 distinct games and FEN4 checkpoints, max two per normalized event header, 18 distinct event headers. Dates 24–30 Nov; standard starting position, completed result and legal parse, selected ply among 30/41/50/61/70/81. Frozen cohort SHA256 6179b6003a58132a092a5a4e8d4682cc1660d16f4d6e188496827eb967d090a4 before engine calls. Search for twic1673 in repository returned no earlier hits, but historical archive overlap is NOT fully audited. Time-control aliases (Titled Tue and 3-0 Thu) escaped the initial name filter; not classical-only. Do not modify frozen selection retrospectively.
- Pinned original SF16 NNUE. MultiPV2 top and second candidates; deterministic hash-ranked random legal foil excluding both. One 40k MultiPV3 screening call per child, select up to three common legal replies ranked by common presence and index in screens, hash tie break. Each candidate/reply gets one forced reply search at 40k requested nodes. Compare equal subset of full 8-ply continuations across all three. Candidate ordering is initial MultiPV, not a game-theoretic preference.
- product/c3x_matched_effects.py (b353f332): compare A-B at plies 6 and 8 with same sign and existing thresholds, record equal material balance flag (not proof material mediation absent). UCI bounds/mate excluded from numerical CP gaps. A directional difference is not necessarily a benefit.

## Observed results
[CI 47701979508](https://github.com/WhoSia/C3X/actions/runs/47701979508), head 203ef655, SUCCESS. 300 calls, 11,947,164 reported nodes. 24 roots, 5 triple-eligible, 18 insufficient complete triples, 1 no random foil. 23 roots had three branches, 207 forced paths. 122 complete 8-ply paths, 85 short; 80 of 85 short returned UCI bounds (all 122 full unbounded). These counts are diagnostic, not causal inference about the search implementation. At horizon 4 only 6 eligible triples; at 6 and 8 only 5. Top/second pair eligibility at horizons 4/6/8 is 8 roots under same initial shared menus.

| Measure | Result |
| --- | --- |
| Recurrence among five eligible roots: top / second / random | 4 / 3 / 5 |
| Matched top-vs-second, top-vs-random, random-vs-second recurring contrast | 1 / 3 / 4 roots |
| Any finite directional contrast across 11 matched replies per comparison | 8 / 10 / 11 |
| Exact score-gap pairs per comparison | 11 / 11 / 11 |
| A ahead >=30cp / B ahead >=30cp (top-vs-second) | 3 / 4 |
| A ahead >=30cp / B ahead >=30cp (top-vs-random) | 5 / 6 |
| A ahead >=30cp / B ahead >=30cp (random-vs-second) | 5 / 5 |

Conditional shared replies may be poor for one or more candidates. Do not interpret forced-reply score comparisons as unconditional move rankings. Recurrence is not discriminative here: random foil also has abundant effects. Sample selection and censoring preclude generalization; report negative result. Artifact 16009329200 ZIP SHA256 3720718505882cd39aa5b17f841fcc95cffbe3fc0c182b3486a8d17d39f32312, JSON SHA256 c87dd63a4f150472f884ded95ceacc0dc5794b6d1e40f422e72e171103cea7ec, both verified locally, ZIP CRC clean.

## Next frozen diagnostic
Short PV and bound prevalence motivate a different acquisition method. product/c3x_post_reply_probe.py at 7a11d15a replays the two specified legal plies, then searches from the resulting root with 40k requested nodes; terminal paths never padded or searched. Score origin explicitly after pair (mate distance origin changes). product/native_c3x_post_pair_experiment.py at 5ed8fe53 reuses exact cohort and original receipt hashes, verifies old trajectories, never changes archived candidate/reply selection. Compare complete path counts, triple eligibility, finite CP discrepancies, and profile support/opposite/neutral/short (product/c3x_contrast_profiles.py). No claim scores equivalent or new paths more correct merely because longer. CI [47702392306](https://github.com/WhoSia/C3X/actions/runs/47702392306) running at time of freeze. Regression [47702364324](https://github.com/WhoSia/C3X/actions/runs/47702364324) passed 218 Python and 18 JS.

## Post-pair acquisition result

[CI 47702392306](https://github.com/WhoSia/C3X/actions/runs/47702392306), head 88452302, SUCCESS. Reacquired same publisher ZIP/cohort and downloaded original receipt with verified hashes. All 207 old trajectories recomputed and matched. New unrestricted search after the specified pair: 207 calls, 8,223,892 reported nodes, no terminal pair. At identical requested 40k nodes, 123/207 new full paths versus 122/207 old; 88 both full, 35 rescued, 34 lost. Both methods returned 80 bound scores. Triple eligibility 6/24 versus 5/24. New recurrence top/second/random 2/4/6 among six eligible; no evidence that recurrence discriminates useful moves. 90 pairs with unbounded numeric CPs in both methods: absolute difference median 12cp (upper middle order statistic), 9 >=30cp, none >=100cp. Finite search results are not interchangeable.

Contrast profiles over all sampled matched replies (not just complete triples): top-vs-second 57 partial, 4 mixed direction, 0 unanimous; top-vs-random 57 partial, 6 mixed, 1 unanimous; random-vs-second 64 partial, 14 mixed, 5 unanimous. Unanimous means >=2 sampled replies with same direction, all sampled complete, not all legal replies or explanation quality. These are profile counts, not independent samples.

Post-hoc replay of a simple fallback: keep old complete paths, invoke new method only for old short paths. 157/207 full paths, 32 complete triples, 8/24 triple-eligible; 85 extra calls, 3,340,105 additional reported nodes. This is an offline policy replay with actual acquired data, not a separate native adaptive run or a fixed-budget victory. Extra budget buys coverage but does not establish validity. Do not promote either acquisition method as a replacement default.

Artifact 16008794365 ZIP SHA256 89ab0d895fbf45f34696156b5c7a16ae871148df2440b44562f902b8f791a47e, JSON SHA256 ec30be35df1f34e4497433ed28182700b3a00d100535bc601e2c740be2da25b8; downloaded ZIP and JSON verified, CRC clean. No Drive archival or removal. Next: equal-total-budget adaptive acquisition; retain short/terminal/bound states, compare direct root versus suffix probing; prioritize conditional regret/relevance and discriminative claims rather than increasing recurrence counts. Require new holdout and independent human assessment before explanation-quality claims.
