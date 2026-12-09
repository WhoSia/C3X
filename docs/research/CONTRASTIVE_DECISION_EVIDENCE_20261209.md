# Contrastive decision evidence — 2026-12-09

Baseline 9fe508e57289401917ad046c0c015acf882686c5. User direction: explain why one candidate capture is preferred to another, replacing numerical comparison with an understandable, evidence-bound account. Engineering prototype in research/active/inspector, no release or semantic claim promotion.

## Implementation
[contrast_reason.py](../../research/active/inspector/contrast_reason.py) combines source-locked R82B/C activations and candidate manifests, R83B native basis, train-only FC1 recovery, and the previously audited rule oracle. Verify archive hashes, exact candidate lock hash, identity/group/split/pair, legal candidates and all recorded PV moves from root FEN. No full-history repetition or draw adjudication. Three distinct layers: rule facts, static arithmetic, finite search receipts; no inference that a board fact causes a channel or search decision. Search comparisons admitted only for two finite CP labels at equal reported depth, not a guarantee of exact minimax or comparable search path.

For same-bucket pairs with recovered FC1, group the two mixed0 features from each of 15 FC0 coordinates. Starting from B, substitute each group from A, use the recovered FC1 linear coefficients and actual clipped ReLU and FC2 weights. 16 case-hash seeded permutations and their reversals (32 paths), exact telescoping identity for every path, group mean stored as integer numerator / 32. Preserve min/max and sign crossing across observed paths. Not exact Shapley attribution; hybrid activations may be off-manifold. Skip and PSQT separate. Child POV raw numbers are opposite root-mover POV. Cross-bucket pairs retain symmetric static head decomposition only. 

## Actual archive results
576 frozen candidate pairs and 7,604 recorded PV plies replayed. 499 complete static contrasts; 472 eligible for fixed-head path allocations, each with 32 exact telescoping paths (15,104 paths). In 468/472 pairs at least one of 15 groups has both positive and negative marginal contribution across the sampled paths; 2,433/7,080 group-pair instances. This is a descriptive order-sensitivity result, not a claim about all permutations or the natural activation manifold.

23 cases capture same victim with different piece types, 6 pawn/rook, 5 pawn/rook with complete paths. Only 3 of the 23 have two finite equal-depth CP observations (one pawn/rook). No broad capture-policy claim. 
| Split | Roots | Complete static | Path | Both static and finite equal-depth CP | Nonzero positional and CP delta | Agree positional | Agree unweighted raw positional+PSQT |
|---|---:|---:|---:|---:|---:|---:|---:|
| train |307|263|247|36|32|24/32|24/32|
| test |77|67|61|13|11|7/11|8/11|
| external_test |192|169|164|22|22|14/22|17/22|

Unweighted raw sum is a descriptive proxy, not the actual SF16 final evaluation with scaling/complexity. No prediction training or independent confirmation. Five external raw-sum direction disagreements; e.g. case 26ae6ef6ffed, d7e8/b4b3, mover raw sum +4368 yet finite depth-15 CP difference -53. Do not equate static preference and search preference.

## Concrete selected example
Case e6d4c079896e5ee1db574233fc857a67f9a0a1ecc8e1c7d461827fa1185361fa, train, root FEN 2r2rk1/1b1n3p/p5pP/6p1/N2NpP2/1P2K3/2P5/R5R1 w - - 0 31. A Rxg5 g1g5, B fxg5 f4g5. Both capture same g5 black pawn. A keeps own pawn f4, B vacates it. Opponent legal replies 27 vs30; B-only f8f1/f8f2/f8f3, no A-only or immediate recapture of g5. This identifies a concrete occupancy/reply effect, not proof of engine causation. Archived child searches 20,013/20,025 nodes, depth 11, root white +134/0 CP; PV starts f8f6 vs d7e5. Root mover A-B raw fc2 -143, skip +1664, positional +1521, PSQT +663 (raw units, not CP). The opposing fc2/skip effects make a useful contrast; do not call skip a chess concept. For the 15 group path decomposition, six groups cross zero across sampled orders. 

## Verification and custody
[Tests](../../research/active/inspector/test_contrast_reason.py): three locally executed regression tests for path reversal/conservation/tamper, same-victim factual case, mixed-depth rejection and illegal PV. Executed code blob 660587b4f2ef9b43622254abc07413b967222103; test blob 59fd72a2c9f89555db56d51b7364615a9f5e3267 aligned in 2464395e (whitespace only). Actual result SHA256 59948dc7d27cd42ec21ae4d6054c76f9735c5c6cf1aa2be857b4ca80582d3877. [Drive receipt](https://drive.google.com/file/d/1MN1OxZMDhs32y2Fcf8RuVwYvqBIFjr0F/view) ZIP SHA256 3816062d4199cea17ea0611eb4094aee60b051d11c37918bb9356b11d5f080fd, 357787 bytes, downloaded and checked CRC and all three member hashes. Source/test/result/manifest only; original ZIPs referenced by exact SHA in manifest, already in prior inspector archive. Manifest identifies implementation commit 82ed94c; test whitespace aligned afterward. 

Reproduce in PowerShell from repository root using original ZIPs as explicit arguments:
```powershell
$env:PYTHONPATH = (Get-Location).Path
python research/active/inspector/contrast_reason.py R82B-native.zip R82C-native.zip R83-readout.zip --output contrast.json
python -m unittest discover -s research/active/inspector -p 'test_*.py' -v
```
Use a new output path; no API, search or new packages. No new engine run, native intervention, independent semantic attribution, Windows run, human learning validation, or product CLI integration. Next: executable observation/intervention contrast that distinguishes board effects, NNUE mechanism and search, and direct parameter decoding to extend coverage. Preserve exact cases and contrary evidence. 
