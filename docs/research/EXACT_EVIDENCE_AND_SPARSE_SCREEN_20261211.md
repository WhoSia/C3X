# Exact evidence integration and sparse residual screening — 2026-12-11

Baseline 86d0ffb7e3867809e10704aa62d045e98ad24b54. No release bump. Two tracks executed: offline product integration and train-only neuron screening. Native engine acquisition remains HOLD.

## Product
[Attribution extension](../../product/c3x_evidence_attribution.py) admits the pinned exact Shapley and order-two Shapley–Taylor receipts; bounds compressed and uncompressed sizes, checks outer/inner SHA, schema, exact 472-case coverage. Joins the two receipts to existing contrast records by case, split, bucket, fc2 delta, coalition count; verifies rational efficiency and Shapley ranges. Converts signs once from child to root mover A-B, preserves exact numerators/denominators. Both optional receipts and a unique case prefix are required together. No engine, chess package, NumPy, or research module imported by the new path. Old evidence query remains available. 104 of 576 cases lack fixed-head attribution receipts and return HOLD, not zero. Actual local CLI subprocess on e6d4c079 returned -143 raw fc2, 16384 coalitions, top absolute Shapley groups 5(-559.152),4(+437.284),2(+423.304); top absolute ST pairs (2,4) +167.522,(2,5) -102.475,(2,9) -97.792. Actual HOLD query 9100e8c5. No causal bridge or arbitrary FEN analysis. Eight evidence tests pass (four new). Smoke command now includes both evidence test modules, Windows runbook updated. Full smoke/Windows/native not executed.

## Sparse residual screen
[sparse_screen.py](../../research/active/inspector/sparse_screen.py). Same 472 pinned eligible cases, bucket-specific 247 train,61 internal,164 external. Train-only standardization, fixed ridge penalty10, 18 movement coordinates (actor/captured piece one-hot differences, signed and absolute displacements, promotion indicator). Baseline fits all movement coordinates jointly. Select raw transform or ac1 channels by largest absolute standardized correlation with current train residual, refit movement plus selected coordinates jointly, fixed sizes1,2,4,8. No test-target selection; same selected lists for both splits. Family disjointness enforced. This is sparse raw coordinate regression, not learned SAE or causal identification.

| Model | Internal MAE | External MAE |
|---|---:|---:|
| Mean |1.555444|1.413389|
| Movement ridge |1.623837|1.281964|
| Movement + transform1 |1.619797|1.339296|
| Movement + transform2 |1.598285|1.461895|
| Movement + transform4 |1.757722|1.886579|
| Movement + transform8 |1.680619|1.899010|
| Movement + ac1_1 |1.932795|1.347671|
| Movement + ac1_2 |1.831153|1.352260|
| Movement + ac1_4 |1.906067|1.341113|
| Movement + ac1_8 |1.880846|1.428153|

External family-equal MAE movement1.282289, transform1/2/4/8 1.323056/1.555966/1.972134/1.951161, ac1 1.350872/1.355513/1.331541/1.424797. All fixed neural extensions worse than movement externally. Internal family-equal movement1.870991, transform2 1.677419; no independent generalization. Exposed cohorts, small buckets, fixed ridge/no tuning; negative result does not exclude nonlinear or distributed representations. Two independent synthetic tests pass: train scaling, train selection/test-target invariance, disjoint family rejection. Actual result SHA cb5aa44ef729c3838963bf398b7b137b94fd5ef7693d8673902890478137cb6c.

## Source and custody
Executed source/test blobs: attribution bedf3f732d8a85022f9671ea952e15868a0cbfd1, CLI aaeb291e24e7847927a1a6348523d72026f72db9, tests f6c3e55e7a7d3303cff034bc15c92595fc7ac58c, sparse 0484fcbb9b96eba5e10ce6b4eced6acdf2d1c8df, sparse tests 043032ca5fea3135d40c9df85584541009b0462f. [Verified Drive ZIP](https://drive.google.com/file/d/10_D0dkE13u7S6N1T3QHJuT4uCv9B768c/view),51871 bytes SHA e6cf684124b18140a41ece59463e28d5be8d5c7ffccd30886b23c55d4ba7e910; downloaded readback CRC and eight member hashes pass. Original inputs referenced by exact SHA in manifest. Source commit 23ad0a2ea42757ccc92851d6d4a853ce7a1fecb5.

## Literature ledger
Current canonical 00_MISSING_LITERATURE.txt (Drive ID 1NtFbOpy9Mcv_f-f_iIr6adDuZQTyWoy1) read immediately before modification; original SHA eb01671c91685424e52a9ff49b57249ff6823f2fa942ea59d3f6f1d8d6c846c0. Existing 12 entries preserved byte-for-byte before appended newline and entry013 Sundararajan, Dhamdhere & Agarwal (2020), Shapley Taylor Interaction Index, PMLR 119:9259–9268. PDF publisher/arXiv/mirror downloads failed DNS, duplicate Drive search returned none. Same ID in-place raw update succeeded using returned file reference identifier; metadata and text readback verify 13 consecutive entries, original header date 2026-12-11, no triple newline, size10333, SHA e54a28088f06fd48b7c8b8c125f3322e941746c622deea45bb0346c2a2e65cb9 (local UTF8 BOM/LF verified). Temporary transport copy moved to Trash, no parallel ledger. No new complete paper note.

Next: source-pinned NNUE bytes and transformer decoder; actual engine evaluation and search link; richer nonlinear or sparse learned feature basis and fresh cohorts; temporal dynamics and referee execution. Keep frequent verified commits per coherent feature and no automatic retry of ambiguous mutations without readback.
