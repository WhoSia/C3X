# C3X — scoped search budget robustness and cost-aware portfolio acquisition
2026-12-07 KST. Research-first C3X40. No release or scientific gate promotion.

## Scoped intervention budget robustness
Source [previous scoped experiment](C3X_SCOPED_SEARCH_AND_PORTFOLIOS_20261207.md). Parameterization 0c1d1b1c, workflow d63e9ca6. [CI47772962127](https://github.com/WhoSia/C3X/actions/runs/47772962127) SUCCESS. Same exposed 15 pairs, candidate restriction, exact FEN/expected activation check, reciprocal plans, fresh engine processes and control parity; requested 20k and 80k, compare previous 40k receipt. No new independent positions. 292 new searches, 13,648,783 reported nodes. All 26/30 sham/joint/full and 22/26 matched directions reached at every budget, same four no-hit directions; all original/disabled and sham parity passed.

| Arm | best changes 20k/40k/80k | strict CP reversals 20k/40k/80k | all reached and exact CP at three budgets | all three strict reversals |
|---|---|---|---:|---:|
|joint|4/5/4|3/2/1|7|0|
|full|3/2/1|2/1/1|7|0|
|matched|1/1/2|1/1/1|6|1|

Strict reversal = both finite unbounded CP reports at both candidates and arms, nonzero contrast sign reversed relative to same-budget baseline. Bestmove changes can include ties or censored scores. Exact common support small; nonexact results cannot be classified as no reversal. Same nonzero gap-delta sign across three budgets joint3/7, full4/7, matched2/6. Matched case082f516ef7b1 targeting b8f4 base/arm contrasts +27/-1, +22/-13, +15/-13cp. Final bestmove change not consistent across all three budgets despite strict reversal; final reported MultiPV ranks and CP can disagree under finite search. No selected-channel superiority, no broad stable causal/semantic claim. Stronger test needs common exact support, separate unrestricted root decision, prospective input selection, no-hit routing diagnosis.

Artifact16038568940 ZIP SHA256 0d85c3dd3140eff561db0a5d17810523e869248872af223a3a32106e0e82c48b; JSON 20k 25eb9c9e29b6e3a358dcfbca65935ada2b9472e7f9cbe6220a7afead56982aed; 80k 492cb0d5592e88774c5975590266e9c5352574a432c15b6fe69cb5cf49851260. Previous 40k artifact SHA and JSON rechecked. [Drive archive](https://drive.google.com/file/d/119_fzXZemoUDTbUdF1720WKHLu2KnvEl/view) re-download exact bytes, SHA, CRC.

## Goal-aware reply-block selection
Kernel 1a0d25c9, tests c93c1072, native experiment 52700057, workflow f9fd113c. [CI47773167422](https://github.com/WhoSia/C3X/actions/runs/47773167422) SUCCESS. Same historical 16-root policy source, different four roots (next four by same frozen salted SHA ordering). No fresh source or independent confirmation. 284 legal first replies,10032 legal own actions,1978 actual forced searches /29690829 reported nodes,647 nonexact reports. Full legal masks and historical Maia1800 policy available before selection. Each block purchases all legal own actions' 10k/20k forced-score tables. 120 action-pair ceiling per candidate. Baselines p and p/cost; proposed p*number_of_legal_joint_goals/(11*cost), skip zero joint. This is deterministic cost-aware ranking, not fully adaptive realized-gain policy. Shared cache of actual native results, no separate equal-runtime executions. Budget is same ceiling, not same consumption. Goal count includes nested correlated combinations, not weighted human importance.

| method | action pairs | requested nodes | blocks | mean initial width | mean final width | resolved joint contrasts /44 |
|---|---:|---:|---:|---:|---:|---:|
|mass|876|26280000|41|.0835584851|.0182847933|4|
|mass_cost|872|26160000|41|.0835584851|.0180384859|4|
|joint_cost|649|19470000|23|.0835584851|.0176120175|4|

Requested reduction vs mass 25.91%; width 3.68% smaller. All four resolved comparisons from case200c6443df66, f4a4 vs d7d6, goals bit masks5,9,12,13; same direction all methods. That root accounts for217/227 action-pair savings (116+110 vs9+0). Other three roots only10 pair savings combined. Initial widths and targets differ from preceding four-root negative experiment; cannot attribute difference in resolution to policy. Shared cache union actual total not sum of nominal costs. No universal speed/quality or semantic claims. Next compare at equal realized costs, evaluate goal-specific acquisition after observed bounds and exact knapsack upper potential; include more source-disjoint roots, independent referee and no-goal versus nonzero-goal strata.

Artifact16040020135 ZIP SHA256 aa3efbde7ea7fa44b7bb5fee32d0234b2b6203fabe76895e4ec3e99bede722ec, JSON80908b79bfcd596cf814a3a97a18c054c3c96c671d868c6b6d77397128d1f251. [Drive archive](https://drive.google.com/file/d/1QTM4DJS1A1p69Zzd1YuKor-2JMZPXsbw/view) exact bytes re-download and SHA/CRC verified.

## Owned-source study and custody
Pîslar, Magliacane & Geiger (2025), Combining Causal Models for More Accurate Abstractions of Neural Networks, PMLR275:114–138. [Owned original](https://drive.google.com/file/d/1B9AxEppQNP2ynpE3LqLOpz_lc_Yyiano/view), 25 pages, SHA83a4d2f96da6de80a87cb59adb5edc20e221863175e04e1cc113b0bba3c29d59. [Shared study note](https://app.notion.com/p/42fef561cf92818bb3d0ceb51db2c201) saved/readback verified. §§1–7, Appendix A algorithms1–2 and B partly inspected; Figs2/5 rendered, seven teach-back questions. Strength vs faithfulness, directed intervention graph, threshold-based input partitions, paper prose/pseudocode ambiguities explicitly noted. No new graph reproduction or DAS training; current scoped receipts lack cross-input intervention matrix and high-level counterfactual predictions. Formal abstraction remains HOLD. 00_INTAKE checked, no new raw PDFs; Adebayo public proceedings download retried DNS failure, Yuan/Tang institutional bibliographic alternatives still no verified full text. Canonical 16-entry missing register unchanged. No code deletion. [Regression47773141352](https://github.com/WhoSia/C3X/actions/runs/47773141352):288 Python+18 JS pass. Total 2270 new searches /43,339,612 reported nodes, not independent observations.

## Subsequent identification correction — Claude S1/S2
See [full correction and scalar-control results](C3X_CLAUDE_S1_S2_RESPONSE_20261207.md). The actual receipts above remain unchanged. For a fixed position and search state, ac1 changes reach search solely through signed positional delta; inter-arm flip counts cannot identify channel specificity. Full-history scalar controls reproduce116/116 archived arms, including nonhits. Do not use earlier norm-matched arm comparison as evidence of semantic or channel-specific search mediation.

## Subsequent Claude Q1–Q3 correction
[Authoritative re-score](C3X_PIN_PILOT_CLAUDE_Q123_20261207.md), CI47787541755. Mixed-depth MultiPV reports are censored; prior reversal counts superseded. No common reached non-sham support across all three budgets. Same-depth scalar neighbourhood: two stable moderate roots, seven no reversal and nine censored cells. S1 116/116 unchanged. Common relevance/stop baseline yields identical 649 action pairs, width and decisions across all three block policies; prior 25.9% ranking advantage withdrawn. Preserve original records.
