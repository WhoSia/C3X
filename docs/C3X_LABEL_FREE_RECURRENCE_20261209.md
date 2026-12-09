# C3X — Label-free recurrence and human concept atlas

2026-12-09 KST. User explicitly distinguishes human convenience categories (pin, passed pawn, endgame theory) from mechanisms actually learned by NNUE. This is an archive-only exploratory continuation, not a new confirmed concept or a version bump.

## Evidence and reproducibility
Prior main 362b22cb6a85736f084a286bc13eda3f402ad36b; repository hygiene run 48112693475 succeeded. Actual downloaded ZIPs and verified SHA256: R82B native artifact 15845803430, 3c412699f4e3b92b834f52a09c3d6e3ffa95253d7e2a4384ad5c966e887ded4d; R82C native corrected artifact 15852641024, bdeaa14c37b9a1ea5f825843c2f1f18890ceebe4d8b26c22d1cd24005bd024a8; ray bidirectional artifact 16054610247, 3ee56f6b59b672e667095053ca3dac6933bb20cd4e693842823df9e873cebb4f. Source cohorts previously exposed, same archive provider, color and event differences confounded. 1061 actual child activations. No new engine execution.
```
python harness/c3x_label_free_recurrence.py R82B-native.zip R82C-native.zip ray-bidirectional.zip
```
Executed locally with NumPy 2.3.5; source blob 5375f3e2d42388955ba548232dded1399730ca03 equals committed bytes at 0f4f4037. Result JSON SHA256 e2aa9a141659d71274c06fea2bf44e580d3ce4214e16e0c429bcbb3301b874a7; output not independently persisted to Drive. Full output regenerates all per-case records.

## Label-free cross-layer analogue retrieval
For each archived pair, take B-A transform and ac1 differences. Exclude incomplete pairs 54 internal/23 external, cross-bucket 15/5, zero deltas 0/0. 253 internal train pairs, 62 internal test, 164 external. Same bucket and different family; no fitting or human labels. Select max absolute cosine on 1536-dimensional transform; align reference sign to query. Compare to nearest log norm and exact average over uniform eligible references (same sign orientation convention). Evaluate cosine of the actual 32-dimensional ac1 deltas. Zero input cosine ties conventionally use positive sign; equivariance only for nonzero dot. Both layers belong to same deterministic network; this is cross-layer recurrence, not independent chess outcome prediction.
| Cohort | n/families | mean cosine retrieval | norm-only | uniform | family-equal retrieval / norm / uniform |
|---|---:|---:|---:|---:|---:|
| internal |62/23|.172054|.040105|.025417|.127063/.099954/.023972|
| external |164/37|.119506|.059606|.011692|.101452/.058462/.012152|
Positive similarity 39/62 vs32/62;104/164 vs93/164. Input mean absolute nearest cosine .16221/.17471. No unsupported query. Exploratory paired family bootstrap, 10000 replicates seed 0, family-equal retrieval-minus-norm means .02711/.04299; percentile intervals [-.13347,.17911] and [-.05971,.14904]. Both span zero. Neither superiority nor generalization established. All prior failed search-prediction and geometry decoding experiments remain negative.

## Human labels are post-hoc atlas, not ontology
Separate descriptive ac1-to-ac1 nearest neighbor among 61 annotated internal test references, 164 annotated external queries, same bucket and different family. Signed H ray-change tags exclude generic xray. No label in neighbor selection; ac1 already observed, not prospective prediction. Exact signed tag equality 61/164 (37.20%), uniform expectation 35.83%; 60 exact matches are both empty. Both nonempty 34, disjoint active tags 21/34. Mean nearest absolute cosine .53461, 11/164 >=.8, of these 3 both nonempty, 2 disjoint. No claim about all human concepts; sparse ray tags are only one slice of a human atlas.

Highest cosine among disjoint active tags: external case 43998d3e42214126a87b87ef7f0f4ae6922e613437254273e166dda84d07bf79, root FEN r3nrk1/1p1nq1p1/2p3p1/p2pppP1/Pb5P/1P1PP2Q/1BPNKPB1/3R3R b - - 1 19, pair b4d2/g8f7; H mover_attacks equal_value_ray +1. Internal case 51d1f653af5316f5a216bc28fe9b109dcef1c1c74771d576b800636778ff5dc6, FEN r1bq1rk1/1pp2pb1/3p1np1/p1nPp2p/2P1P1PP/2N1BP2/PP2B3/R2QK1NR w KQ - 0 11, pair e3c5/g4g5; H mover_attacks relative_pin_geometry +1. Same bucket 7, cosine .906809, drop one largest absolute coordinate product .874492, drop three .673311. Saturated coordinates and shared network architecture are alternative explanations; no shared mechanism proof. This is post-hoc selected and needs fresh cohort. Preserve exact case IDs and negative aggregate, avoid naming latent feature after either human tag.

## Next
Use state-transition signatures and activation analogues without fixed concept membership. Separate common response to move displacement/material/bucket/saturation from abstract recurrence via matched controls; add fresh cohort and signed perturbation, cross-layer recurrence versus behavior/causal intervention. For pawn endings, human key-square, opposition, race/blockade, promotion and file-dependent theory are external annotations and falsifiers, not mandatory discovery classes. Expand from rays and pawns to unrestricted position changes, and only translate verified relations into human teaching vocabulary. Do not claim tablebase or human learning validation. No new literature study note this turn.
