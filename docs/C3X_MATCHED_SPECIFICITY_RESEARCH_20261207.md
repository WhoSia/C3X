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
