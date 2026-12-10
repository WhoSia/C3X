# Wiring controls, exact Shapley–Taylor and dense stack decoder — 2026-12-11

Baseline 74ddb0d187c365efe55bb681d68f45dde0cbc3db. Read current Claude audit: R1/R2 accepted (independent 3276 suffix tests), pair-only residual transfer 11/35 external,6/35 internal, additive model explains 70–90% of train residual variance. No new native engine execution or independent cohort.

## Parameter-only wiring null

[wiring_control.py](../../research/active/inspector/wiring_control.py) uses four exact SHA-locked archived structure, exact attribution, FC1 recovery and FC2 basis artifacts. 472 cases joined by identity/split/coalition count; train fit per bucket of log1p mean absolute second difference against log1p product of exact absolute Shapley marginals. Project mean residual onto 15 group incidence columns (105 edges); remove additive fit. The parameter-only proxy is sum over FC1 output o of abs(w2_o)*(abs(W1_i,o)+abs(W1_i+15,o))*(abs(W1_j,o)+abs(W1_j+15,o)). Project log1p proxy onto same complement, fit a scalar coefficient on train pure residual; remove from train and test. No independence or causal interpretation of these projections. Target-specific comparisons, not a shared target across all rows.

| Selection → target | Internal overlap /35 | External overlap /35 | External mean bucket Spearman |
|---|---:|---:|---:|
| Raw residual → raw residual |7|12|.5563|
| Additive → raw residual |3|9|.5568|
| Pure residual → pure residual |6|11|.3280|
| Parameter-only projected wiring → pure residual |4|3|.1414|
| Remaining → remaining (train-fit wiring removed) |4|10|.3083|
| Projected wiring → remaining |0|2|-.0157|
| Pure residual → remaining |5|11|.2953|

Additive train R² .698–.895. External bucket1 only4 cases. Earlier Claude results independently reproduced (top-five overlap and Spearman). This particular wiring proxy cannot account for all observed recurrence; it is not a proof of a semantic or causal circuit. Freeze selected pure/remaining edge lists in output; fresh cohort remains HOLD. Result SHA256 5adb1cedc9d11e4e90754803b6d56c502170818ce607a58f0f32f613a890f88b.

## Prior-art implementation: Shapley–Taylor order 2

Sundararajan et al. (2020), [The Shapley Taylor Interaction Index](https://proceedings.mlr.press/v119/sundararajan20a.html), primary PDF theorem 1/equation 6 and appendix proof, inspected PDF p4 image. [shapley_taylor.py](../../research/active/inspector/shapley_taylor.py) independently implements the order-two allocation via subset Möbius transform. Singleton coefficient stays in singleton; every higher-order unanimity coefficient is split evenly among all its pairs. Exact rational numerator/denominator. Same algebraic FC0-group substitutions, fixed head, B reference, child raw fc2 only; skip/PSQT separate. Archive and tail parity checked. 472 pairs,7,391,152 reduced coalitions; all efficiency identities exact. Independent direct equation-6 calculation on 60 arbitrary set functions (2–6 groups),420 pair checks exact. On 39,033 nonzero-both signed pair comparisons,10,886 signs differ from uniform-context second difference. Top5 absolute ST pair overlap with mean absolute uniform-context pairs 3.008/5 on average. Median sum absolute pair allocation divided by sum absolute singleton+pair allocations .283789;52/472 above .5. This is an absolute allocation ratio, not explained variance or proportion of net output. No chess-causal claim. Result SHA256 ea0fad19471b0b7624c144dc7c6fd9ab093bef4a08950f2728e2901dfec9c15a.

## Reverse engineering

[Dense stack decoder](../../research/active/inspector/nnue_stacks.py) uses pinned SF16 source 68e1e9b3811e16cad014b590d7443b9063b3eb52: nnue_common.h, nnue_architecture.h, nnue_feature_transformer.h, evaluate_nnue.cpp, affine_transform*.h, clipped_relu.h, half_ka_v2_hm.h/.cpp. Verify format version, computed architecture/feature/stack hashes, three compressed block byte bounds and terminal counts, eight dense stacks, little-endian bias and int8 row-major weight padding, EOF. Compressed blocks indexed only, not decoded/range-certified. CLI demands exact network SHA5af11540bbfefcb54e38c5dd000cab4b469dfa7599a1d55be5d2722c20a8929b. Independent dense forward from archived transform to fc0/mixed0/fc1/ac1/scalar. Official Fishtest and raw GitHub download attempts failed (network/DNS); no actual network bytes or native parity test. Full architecture synthetic serialized fixture and corruption tests passed. No FEN-to-transformer or final scaled eval claim.

## Verification and custody

Four unittest cases executed locally, including projection orthogonality/rank ties, independent equation 6 checks, full-size synthetic eight-stack layout and forward arithmetic, malformed LEB checks. Four executed source blobs exactly matched GitHub at 67ed1bd40b2ef8bd855035095e6ef46cfd320a3a. [Drive archive](https://drive.google.com/file/d/1qryCMCQfHKidl-4Amr7GtSHiRVNFPTzd/view),330140 bytes SHA f0befed9929d8c61fdb995edb1c4bdf34cbe3759f8c92fe603da6186dcf9c4ce, downloaded readback CRC and six member SHA checks PASS. Reproduce using NumPy and existing explicit locked inputs; set PYTHONPATH to product for shapley_taylor.py and tests. Native binary not included. 
```sh
PYTHONPATH=product python -m unittest discover -s research/active/inspector -p test_wiring_attribution_stacks.py -v
python research/active/inspector/wiring_control.py STRUCTURE.zip EXACT.zip RECOVERY.zip HEAD.zip --output wiring.json
PYTHONPATH=product python research/active/inspector/shapley_taylor.py B.zip C.zip HEAD.zip CONTRAST.zip --output st.json
python research/active/inspector/nnue_stacks.py nn-5af11540bbfe.nnue B.zip C.zip
```
Last command not executed; source-locked native acquisition HOLD. Missing literature PDF download failed again; no duplicate register, prior merge draft remains uncommitted remotely, no new formal note. Product viewer integration, individual/sparse feature screening on new controls, actual temporal chess and native search, relocation/referee execution and Windows acceptance remain separate queued tracks. No version bump, new learner or semantic claim.
