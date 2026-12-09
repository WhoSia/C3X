# Archived evidence CLI and exact group attribution — 2026-12-09

Baseline 6945f61325882537f6411b553dfc5989020df04c. Product-first continuation, no release bump. This work separates an offline evidence viewer from a new exact algebraic attribution experiment.

## Product
[Archive reader](../../product/c3x_evidence_archive.py) admits only the pinned contrast ZIP SHA 3816062d4199cea17ea0611eb4094aee60b051d11c37918bb9356b11d5f080fd and result member SHA 59948dc7d27cd42ec21ae4d6054c76f9735c5c6cf1aa2be857b4ca80582d3877. Bounded input, no extraction or execution of archive code, no dependency on the research pipeline, Stockfish or chess library. [CLI](../../product/c3x_cli.py) adds evidence --archive PATH with unique case-prefix lookup, five filters, sorted pagination, explicit raw-unit and search-scope labels, no engine factory call, and existing exclusive output creation. A pinned receipt is provenance, not causal truth.
All 576 rows passed local brief construction; 71 have both static and comparable search, with 49 unweighted raw positional+PSQT proxy sign agreements, 16 disagreements and 6 ties in one or both. Remaining 505 are comparison HOLD; 498 lack comparable search. Filters same-capture23 and pawn-rook6. Actual CLI subprocess runs on pinned ZIP: pawn-rook index, e6d4c079 agreement, 26ae6ef6 disagreement. Four local unit tests pass (half-unit scope, mixed-depth and missing, tamper/prefix/pagination, wrong archive/no engine/output protection). Existing C3X assistant regression and hygiene at e1a5cbd passed: runs 48331016395 and 48331016281. [Windows runbook](../user/WINDOWS.md) updated; local smoke runner includes the new fixture tests, but full Windows/native smoke was not executed here. Viewer shows prior sampled attribution, not the new exact result.

## Exact coalition experiment
[Implementation](../../research/active/inspector/exact_attribution.py). Use the three original source-locked NNUE ZIPs and the fourth pinned contrast ZIP; recompute FC1 from frozen training data, replay complete tail on both children, join exact case/pair/split. For each of the 15 grouped mixed0 pairs, compute its additive FC1 update. Remove only exact zero-update dummy groups, enumerate all subsets of remaining groups, apply actual clipped ReLU and affine fc2. Shapley weights are exact rationals with common denominator lcm(n*C(n-1,k)); integer weighted sums and efficiency check. Record exact marginal min/max over all subsets, not only sampled paths. No skip/PSQT attribution, cross-bucket coalition, native intervention or chess reachability claim. All 472 eligible archived fixed-head pairs, 7,391,152 reduced coalitions. All endpoints, efficiency and sampled range containment passed. Twenty seeded four-group tests compared with independent explicit permutation enumeration, including exact fractions, range and reversal; zero delta and corruption tests passed (two unittest cases). 
| Metric | Overall | External only |
|---|---:|---:|
| Pairs |472|164|
| Exact sign-cross group instances |3501|1191|
| Sample sign-cross group instances |2433|822|
| Missed by 32 paths |1068|369|
| Pairs with missed crossing |412|147|
| Top 3 exact set match |430|152|
| Mean attribution sign disagreements (including zero) |95|31|
| Median relative L1 error (sum abs errors / sum abs exact) |.027502|.026843|
471/472 pairs have at least one sign-crossing group, versus 468/472 sampled. Top3 overlap is 2 in all other42. Exact vs sampled mean sign differs in85 pairs, 95 group instances. Maximum absolute error 597.483877 raw. Pawn-rook: 5 eligible, 94208 coalitions, all5 top3 exact, 33 vs24 crossings. The illustrative e6d4c079 has 7 vs6 crossings, 1 mean sign disagreement, same top3. The exact values are not uniquely true semantic explanations: grouping, reference, fixed head and algebraic hybrid are choices. No prospective generalization or human learning result.

Reproduce from repository root with PYTHONPATH=. and NumPy:
```sh
python research/active/inspector/exact_attribution.py R82B-native.zip R82C-native.zip R83-readout.zip contrast.zip --output exact.json
python -m unittest discover -s research/active/inspector -p test_exact_attribution.py -v
```
Actual exact JSON SHA a6fe5246dd92b9ef61b8f7f91a24169851cd7c5886af4498944c6c0cd3fa1424. Source commit c086bafeee434f0f8bac8bf9ce86e0578bea73e5. Five local code/test blobs match GitHub: viewer 7892d7a4bda8acf6378d378646b581c55be0d2a0, CLI 04b663447990574adc588778a2ab88e6ec6a9ef1, product tests 2220ff9f130b988f8fa965bf8e9adbb052812474, exact 85075e9af7823691911172b6701e0e5e39d0b5ca, exact tests 95f9170cc5853dcf7dc4649fa57c864c19ef2da2. [Drive receipt](https://drive.google.com/file/d/1FfyX7v5Dlh5H6QXMaxRPYtqtEo_8XzaY/view) 139274 bytes, SHA 98fb2b519a8dd270c0bbab8c2f3b06bd5397e2971993ef7c3a00e7a1aea39af5, downloaded readback CRC and all nine member hashes verified. Inputs referenced by SHA, not duplicated.
Next: integrate exact attribution receipt into a versioned viewer catalog, acquire source-pinned NNUE parameters and independent full evaluation; connect verified board counterfactuals to source-known calculation and search. No new Stockfish execution, native/Windows test, new literature note, or broad legacy retirement this turn.
