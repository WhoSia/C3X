# C3X — XAI model-dependence and isolated NNUE readout
2026-12-07 KST. Research continuation, no default or causal/learner gate promotion.

## Prior art and origin
Reviewed [0.30 prior-art index](C3X_030_PRIOR_ART_IMPLEMENTATION_INDEX_20261114.md), [Fritz native saliency](C3X_030_P8_FRITZ_REAL_NATIVE_SALIENCY_SIX_NEW_ORIGINALS_20261111.md), and [R83 native readout](C3X_037_R83_NATIVE_READOUT_RESULTS_20261204.md). SARFA, conditional piece-Shapley, BinProp and interchange interventions already have bounded implementations; do not reinvent or claim novelty. Adebayo et al. (2018), [Sanity Checks for Saliency Maps](https://arxiv.org/abs/1810.03292), sections 2–5 and Appendix B methods, motivates parameter sensitivity with signed and absolute rank comparisons. [Shared study note](https://app.notion.com/p/42eef561cf9281e3aa4fd86ef79248a9) is PARTIAL: paper text/captions inspected; PDF byte acquisition and screenshot attempts failed; no complete source custody or independent teach-back. Zhang & Nanda (2024), [activation patching methods](https://arxiv.org/html/2309.16042), existing Drive original 1k5Y-wOyHVK1vGQ6l58O1axhBoY4JBQoM, warns against metric/corruption choice sensitivity; review only, not a separate new full study.

## Actual offline audit
product/c3x_nnue_readout_sanity.py at 33fd4b19, tests 77ae1e48, workflow dced2c4f; initial CI 47710034032 SUCCESS. Post-hoc active-only diagnostic at 827ce58b, [CI 47710205942](https://github.com/WhoSia/C3X/actions/runs/47710205942) SUCCESS.
Inputs: R82B native artifact15845803430 ZIP SHA256 3c412699f4e3b92b834f52a09c3d6e3ffa95253d7e2a4384ad5c966e887ded4d; R83 isolated readout artifact15849740039 ZIP SHA256 0750a70cce0da50297292ebfeee698a86280d900cb0d2f68d3eac141cd76b01e. Candidate identity join, exact affine raw parity 706/706 archived children, same-bucket difference identity. Historical test 77 roots, 62 eligible same-bucket complete pairs, 10 missing, 5 differing buckets. All exposed. Real native activation/coefficients; no fresh engine call. 32 independently sampled weight permutations per pair, 1984 comparisons, fixed seed 20261207. Per-pair controls preserve coefficient multiset, not a coherent full randomized neural network across cases. No physical parameter edits or training-data randomization. The readout target is raw fc2 only, not skip, full evaluation or search. Median 12 nonzero delta coordinates of 32; total 772/1984.

| Metric | Mean per-root |
| --- | ---: |
| Signed Spearman | .005901 |
| Absolute Spearman | .967296 |
| Signed, active coordinates only | -.009933 |
| Absolute, active coordinates only | .646598 |
| Top4 overlap fraction | .611895 |
| Active sign agreement | .505650 |
| Permutations changing scalar gap | 1.0 |

Absolute rank similarity can persist despite output difference. Zero ties and input structure contribute; active-only restriction reduces similarity. No causal explanation about chess or full network.

| retained K | abs(w*delta) ranking raw gap MAE | abs(delta) | abs(w) |
| ---: | ---: | ---: | ---: |
|1|1870.10|1725.60|2291.29|
|4|661.81|972.19|1851.27|
|8|295.50|607.74|1434.66|
|16|89.31|87.52|978.89|

Same actual contributions retained according to alternative ranks; no universal optimality of magnitude ranking due to signed cancellation. Results do not validate interpretation or model preference. R82B/C negative search prediction and R83A matched-control negative remain unchanged. No new native interventions. Regression [47710205951](https://github.com/WhoSia/C3X/actions/runs/47710205951) 274 Python +18 JS passed. Artifact16012619926 ZIP cde6a3a553d1a835f1fee6968dc320d3995e9cbeffe16e61573777c14dc6e983, JSON 731d7643832e37c689a62fc89081f283f8a4e890af01ab5b3484bccfc8bf44b8; downloaded hashes/CRC checked.

## Next
Use same model-wide bucket-specific controls, physical range-aware reciprocal activation exchange with norm-matched shams, and independent output vs root search measures. Investigate semantic probes with selectivity and independent transfer, preserve the source/decision authority firewall. Continue portfolio and recursive search research in parallel. Missing-literature register read from current Drive canonical file, checked duplicate title/author queries; prepared local 16-item proposed update, existing 15 preserved. No remote overwrite without authenticated replacement-byte reference. No Drive archive deletion or fabricated custody.
