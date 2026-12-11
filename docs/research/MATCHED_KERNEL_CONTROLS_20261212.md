# Train-only shrinkage controls and continuity review — 2026-12-12

Baseline 165ae35c0e458d4a9887a7b3ec237f601382fb9c. User requested durable intent and working status, proactive continuation, no repetitive full-history review, and no Notion migration conflicts. This is the scientific record; the compact operational snapshot is [CURRENT_STATE](CURRENT_STATE.md) and the durable intent is [RESEARCH_INTENT](../reference/RESEARCH_INTENT.md).

## Independent audit response

Read [Claude collaboration record](https://app.notion.com/p/425ef561cf928191be10d1f82d7e322a), latest 2026-12-11 sections. Claude reports that prediction-scale matching of the architecture-only model recovers 72% case-weighted and 86% family-equal of the external improvement; it uses test prediction standard deviations without targets, not a train-only fit. Reported matched values external case/family 1.215/1.226. This audit result is attributed to Claude, not independently rerun here.

Claude also correctly separates stable residual pair recurrence from context dependence. Reported family-label permutation D=.0116, p=.146 (inconclusive); common pair-profile energy 2.5–5.4% and mean pairwise Spearman .007–.028. Not rerun here. Corrected the misleading wiring_control.py docstring in 927960c70092dc09a28f8f429cd6321f06fe48d5. The earlier numeric results remain intact; the updated interpretation is recurrence not accounted for by the tested proxy, not evidence of a context-specific circuit.

## Actual matched-kernel experiment

[kernel_controls.py](../../research/active/inspector/kernel_controls.py) reuses pinned B/C activation archives and verified contrast/feature-index receipts. Exact case, FEN, pair, split, family and trace support join. 472 cases, 247 train,61 internal,164 external; bucket-wise train RMS scaling. Recompute movement, signed churn and neural block kernels independently to compare with the prior run. All 225 held-out both-odd predictions exactly equal the archived prior result (maximum difference 0).

For each neural block, fit nonnegative gamma to the off-diagonal training entries of K_odd ≈ gamma K_linear + hI, with h the nonnegative mean diagonal residual. At evaluation cross-kernel use gamma K_linear only. Fit gamma/h on train Gram matrices; no held-out data or targets in coefficient fit. Compare arch linear + two odd neural kernels, arch linear + two matched linear kernels, and nonlinear arch-only (odd movement + odd churn). Fixed ridge .1 throughout; not nested CV or fully flexibility-matched controls. Actual gamma .244605–.334860, h .068306–.144327. This is a diagnostic on repeatedly exposed data, not a prospective result.

| Model | Internal MAE | Internal family-equal MAE | External MAE | External family-equal MAE |
|---|---:|---:|---:|---:|
| Zero |1.409836|1.574534|1.304878|1.250708|
| Architecture linear |1.750394|2.073351|1.317119|1.323599|
| Both neural linear |2.014561|2.000585|1.583433|1.606226|
| Both neural odd |1.443860|1.647923|1.175697|1.209115|
| Train-matched neural linear |1.729276|1.768544|1.427676|1.503686|
| Nonlinear architecture only |1.390198|1.496223|1.452313|1.437145|

External result is not explained by this particular train-matched approximation; internal nonlinear architecture-only is better than the neural model, and Claude's different shrinkage control remains strong. Do not claim discovered nonlinear semantic content. Next freeze group-wise train CV for ridge and block weighting, matched flexible controls and untouched cohort before evaluating, not repeated tuning on B/C. Existing independent tests of pair reversal, train isolation and known gamma/h fit: 2/2 pass. Executed blobs 11923da6948ea36d959cb6938987fa40ff78ea0a / ca8b9c66d4f14160a8c4d74a25c836214ccf6f04 match remote. [Drive evidence](https://drive.google.com/file/d/12ohRopPuJ5l0Fevd8BSlvEzarb27HKOi/view), ZIP 29858 bytes SHA256 136a145a455397a49c285dc0605ad18469b68527cb2b075a65b70dafcbd8983f; downloaded CRC and all 3 data/member SHA checks pass. Result SHA256 2426c867fdaed315dca59694201079a4d83d50f4b6ae248f88ae67d78d581507. Reproduce from repository root using existing locked archives and NumPy:

```sh
python research/active/inspector/kernel_controls.py B.zip C.zip CONTRAST.zip INDICES.zip --output NEW.json
python -m unittest discover -s research/active/inspector -p test_kernel_controls.py -v
```

## Research OS continuity

Read C3X lab root properties, Research Telegram, Paper Study Library instruction and TRACE-Chess study note. Lab root still shows 0.39 native acceptance from 12-07, not latest archive research. RT-20261207-001: relevant to matched search/candidate/token budgets, human vs LLM pedagogy disagreement and claim verification. Note actually read; original PDF not reopened this turn, independent reproduction not run. RT-20261207-007: pilot URA noticed, judgment pending targeted original. No Notion writes, moves, new pages, or acknowledgement status changes during user's reorganization. Git current-state record is an operational pointer, not a second scientific authority. Missing register 14 entries unchanged by metadata SHA 0c1b32408f4cf60d5273de1a4a4db849bcedcfc63ecd014c35612bf7a661b391; no new paper acquisition or full intake review. Prior source-byte and Windows/native execution blockers remain. Prior locality code CI48603813622 success; new final CI must be separately checked. No actual new engine run, feature semantics, learner evidence or version promotion.
