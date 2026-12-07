# C3X — Counterfactual Contrastive Chess eXplanation

**Research version 0.39 · ACTIVE · scientific claims gated**  
Updated 2026-12-07. [Canonical Notion lab](https://app.notion.com/p/3c4ef561cf92817ab76bcab15e7d1faf) · [R36 GPT-6.2 × Claude collaboration](https://app.notion.com/p/425ef561cf928191be10d1f82d7e322a)

## Run the Stockfish assistant

**[Quickstart · actual local chess assistant](docs/C3X_039_ASSISTANT_QUICKSTART_20261207.md)** — use `/assistant` on the local server. Input FEN or a completed PGN; Stockfish recommendation, optional Maia candidates, conditional replies, Korean explanation, board replay and JSON export. Optional local Ollama single-call synthesis; deterministic mode needs no LLM. Native browser acceptance verified; model quality and human learning not yet measured.

**[AI Harness · MCP tools](docs/C3X_AI_HARNESS.md)** — model-independent, local chess-study tools for AI hosts using the same analysis application as the browser. MCP is optional; language models consume compact evidence rather than becoming the engine of record. Read [AGENTS.md](AGENTS.md) before continuing development.

## Research question

How can C3X communicate the chess knowledge behind any engine-recommended move, including its purpose, conditional plans, alternatives, temporal divergence and reconvergence, and transferable lessons? Explaining marginal preferences is one important special case, not the full success criterion.

0.39 — *Practical Stockfish Assistant & Prior-Art Implementation.* [Product quickstart](docs/C3X_039_ASSISTANT_QUICKSTART_20261207.md). User-authorized product-first integration, with TRACE-inspired evidence and optional language synthesis. Scientific evidence gates remain unchanged.

Parent 0.38 — *General Strategic Explanation and Knowledge Transfer.* (Scope broadened by user after R86.) [Activation](docs/C3X_038_ACTIVATION_R86_PREFREEZE_20261207.md). Human-plausible alternatives, practical conditional reasons and learner utility first; low-level instrumentation only when needed.

Parent 0.37 — *Contextual Micro-Mechanism Discovery & Chess Knowledge Transfer.* [Activation](docs/C3X_037_ACTIVATION_20261204.md).

Parent 0.36 — *Counterfactual Evidence Graphs & Guided Comparison Practice.* [Activation and current evidence](docs/C3X_036_R78_P20_P21_RESULTS_20261204.md).

Parent 0.35 — *Candidate-Specific Contrastive Hypotheses & Evidence Composition.* [Activation](docs/C3X_035_ACTIVATION_20261204.md).

Parent 0.34 — *Contrastive Opportunity Portfolios & Strategic Tradeoffs.* [Activation and gates](docs/C3X_034_MACRO_OPPORTUNITY_PORTFOLIOS_ACTIVATION_20261130.md). [Parent 0.33 gates](docs/C3X_033_FORMAL_ACTIVATION_AND_GATE_REGISTRY_20261130.md). [Parent 0.32 gates](docs/C3X_032_FORMAL_ACTIVATION_AND_GATE_REGISTRY_20261129.md). [Parent 0.31 gates](docs/C3X_031_FORMAL_ACTIVATION_AND_GATE_REGISTRY_20261121.md) retain their original evidence authority.

## Two tracks

| Track | Objective | Authority |
| --- | --- | --- |
| A — Science | Identify and falsify causal explanations of near-equal moves | Source contact, physical interventions, prospective transport, bounded claims |
| B — Explanation | PGN → evidence-aware practical chess commentary | Legal replay, factuality, contrast, provenance, calibration, learner utility |

[Two-Track Constitution](docs/C3X_TWO_TRACK_CONSTITUTION.md) · [Implementation and historical milestones](docs/EXPLANATION_IMPLEMENTATION_TRACK.md). Neither track certifies the other. Research and development receive roughly equal program-level priority; no fixed per-iteration quota. Product integration and mechanism research should inform one another through explicit tests and shared evidence. Distinguish C3X_CAUSAL_CONTRAST from CONVENTIONAL_HEURISTIC_COMMENTARY.

## Current evidence and open frontier

**Macro explainer:** [strategic digest and explicit comparisons](docs/C3X_MACRO_EXPLAINER_20261207.md), [AI harness](docs/C3X_AI_HARNESS.md). Completed-game scouting, selected detailed lessons, single-candidate contingent planning, and structured next-study actions now share the same application. Scientific and learner validation remain separate.

**C3X 40 research-first harness follow-up:** [native policy effects, adaptive replication and selective claims](docs/C3X_POLICY_EFFECT_RESEARCH_20261207.md) · [adaptive relevance](docs/C3X_ADAPTIVE_RELEVANCE_RESEARCH_20261207.md) · [matched specificity](docs/C3X_MATCHED_SPECIFICITY_RESEARCH_20261207.md) · [directional effects](docs/C3X_EFFECT_TRAJECTORY_RESEARCH_20261207.md). Native Stockfish + Maia3 policy contrasts now have missing-mass intervals and two positive adaptive-acquisition diagnostics. Scope is finite one-PV observations under declared policies; no causal or learner gate promotion. Two research use cases now have [native opt-in MCP acceptance and a downstream policy-tree diagnostic](docs/C3X_RESEARCH_MCP_RECURSIVE_20261207.md); the historical three-tool default has since expanded to six tools. [Origin recovery and prior-art implementation](docs/C3X_ORIGIN_PRIOR_ART_RESEARCH_20261207.md) revisits early legal affordances, separates their existence from finite search value, and implements Queen-inspired QA/tree backup and Cui-inspired structured strategy reconstruction. Native diagnostics passed; semantic and human transfer remain HOLD.

| Finding | Evidence and scope |
| --- | --- |
| P2 predictor | [Negative prospective transport](docs/C3X_031_P2_TWIC1670_TRUE_NATIVE_TRANSPORT_RESULTS_20261121.md): 7/128 flips, M2 Brier .06217 vs M0 .05288. No exposed-cohort retuning as substitute for new evidence. |
| P3-A1 | [Root-only projection counterexample](docs/C3X_031_P3_A1_ROOT_ONLY_STATE_SUFFICIENCY_COUNTEREXAMPLE_20261121.md): same restricted root records, different future choices; node counts differ. |
| P3-X1 | [Physical factorial](docs/C3X_031_P3_X1_FULL_NATIVE_FACTORIAL_RESULTS_20261121.md): 0/128 null-only, 8/128 futility-only, 14/128 joint changes. |
| P3-X2 | [Depth and budget](docs/C3X_031_P3_X2_DEPTH_NODE_HORIZON_RESULTS_20261121.md): finite-horizon effects and reconvergence. |
| P3-X3 | [Read-only TT observation](docs/C3X_031_P3_X3_READONLY_TT_GATE_RESULTS_20261121.md): bounded passive parity; no restoration. |
| P3-X4 | [Third-winner falsifier](docs/C3X_031_P3_X4_TWO_HISTORIES_THIRD_WINNER_CAUSAL_SPILLOVER_20261121.md): one exposed source event, two dependent horizons. Isolated target-score-only model fails under fixed-rival assumptions. |
| P3-B | [Frozen checkpoint rescue preregistration](docs/C3X_031_P3_B_STATE_FAMILY_TRANSPLANT_PREREG_20261121.md): HOLD for named mediator sufficiency, independent transport, strategic advantage and human learning. |

Track B includes PGN replay, typed evidence, tactical/positional proxies and provenance checks. [P11 local study workspace](docs/C3X_034_P11_STUDY_WORKSPACE_20261202.md) saves and restores completed-game reviews, pair-specific plans, bookmarks and notes with zero new analysis requests during native browser restore. [P10 conditional plan coach](docs/C3X_034_P10_CONDITIONAL_PLAN_COACH_20261201.md) adds full-history two-layer response trees, scoped goal comparisons, replayable question tabs and export, with native browser acceptance. [P9 strategic narrative and rival discovery](docs/C3X_034_P9_STRATEGIC_NARRATIVE_AND_RIVAL_DISCOVERY_20261201.md) adds exact replay-grounded material and conditional narratives plus explicit depth-14/18 rival discovery without automatic comparison-pair changes; native depth-14 browser path passed. [P8 whole-game review](docs/C3X_034_P8_WHOLE_GAME_REVIEW_20261201.md) now provides a complete PGN scan, automatic commentary cards, clickable evaluation timeline and legal variation replay, user-selected drill-down and Markdown export, with real native browser acceptance. [P7 PGN-first commentary workflow](docs/C3X_034_P7_PGN_COMMENTARY_WORKFLOW_20261201.md) now imports a complete standard-start mainline, preserves history, binds the played move to a distinct Stockfish rival and exposes Quick/Audit depth profiles; native Chromium acceptance passed. This is a usable research prototype, not a validated chess commentator or learner intervention. [R36 competitor benchmark](docs/C3X_031_R36_EXPLANATION_BENCHMARK_20261127.md) remains a feature scan and proposed matched study, not a measured ranking.

## Active research

- [R88 standalone recommendation and conditional plan](docs/C3X_038_R88_SINGLE_PLAN_RESULTS_20261207.md): original SF16 NNUE,24 no-foil roots,240 searches,96 sampled paths. R88B post-hoc replay finds identical follow-up across sampled replies4/24, shared attacked target4/4, repeated in separate PV2/4. PV first reply omitted10/24; sample not exhaustive. Practical Korean plan evidence, not unique engine cause or learner validation. TRACE-Chess direct comparator and Wilkins/Herbeck–Barth/Schut reading lineage reviewed.

- [R87 / P25 general explanation and temporal evidence](docs/C3X_038_R87_P25_GENERAL_EXPLANATION_RESULTS_20261207.md): 24 completed-game roots, 1034 archived PV plies replayed, 16/24 delayed first differences, 9/24 transient differences; one observed reconvergence. Native Chromium PASS (6 cards, 12 focus switches, 6 comparisons, 12 replays, zero additional POSTs). Single-candidate presentation supported; standalone single-move search and semantic/learner validation HOLD.

- [R86A/B completed human-candidate comparison](docs/C3X_038_R86A_B_RESULTS_20261207.md): 24 actual completed-game positions, 72 full Maia legal policies (2121 entries), 120 root searches plus 136 same-reply searches; 15/24 Maia1800 top1 disagrees with SF16, only3 of those exact stable E-ahead. 40 reply witnesses,12 legal asymmetries,3 support,1 counterexample,16 unresolved. Practical explanation first; product module exists, web UI and learner validation HOLD.

- [R82C / R84 / R85 actual results](docs/C3X_037_R82C_R84_R85_RESULTS_20261204.md): external 192 black-mover roots, 355 real vectors, frozen dictionaries improve reconstruction 8/9 and raw fc2 MAE in two buckets, but search prediction remains negative (screen103.57 vs learned178.22 cp, 63 exact pairs). R84 exact legal order reconvergence119/192; response asymmetry129; both86. R85 all770 reply probes on 13 exposed roots, value relevance HOLD. Correct individual score-message measurement; no semantic, search-causal or learner promotion.

- [Reciprocal NNUE intervention and signed subset reconstruction](docs/C3X_XAI_RECIPROCAL_PATCH_20261207.md): native ac1 and mixed0 exchange, separation of raw layer and synthetic metric interactions, exact subset oracle and nonuniqueness. Search mediation and semantic transfer remain HOLD.
- [Origin continuity and R83 native readout](docs/C3X_037_R83_NATIVE_READOUT_RESULTS_20261204.md): actual isolated final affine basis probes in all eight SF16 stacks; 706/706 archived raw output exact, 16 trace parity. Fixed learned codes improve raw output MAE in two supported buckets; R82B finite-search prediction and R83A matched-intervention control negative remain. R83-LS denotes separate affine inference diagnostic. Recovered earlier move-order/plan questions.

- [R82C / R83A results](docs/C3X_037_R82C_R83A_RESULTS_20261204.md): 192 external black-mover roots, zero known R82B group overlap; trace-only ac1 intervention24/24 with exact sham and native raw output change; matched control superiority negative (4/13), clipping19/24. No semantic, search or learner promotion.

- [R82B native and feature model results](docs/C3X_037_R82B_NATIVE_MODEL_RESULTS_20261204.md): 384 roots, 706 actual activation vectors, 9 fitted dictionaries, 27 independent residual rechecks; learned lower reconstruction error than PCA in 7/9 but search prediction negative (screen gap MAE47.21 vs learned158.73 cp). White-mover only; no semantic/causal/learner promotion.
- [R82B / P23 UI results](docs/C3X_037_R82B_P23_UI_RESULTS_20261204.md): source lock384 (307 train/77 test; all white movers, proxy group limit), model persistence contracts3 PASS, native acquisition started; P23 real browser both-branch evidence overlay PASS, zero extra POSTs. Feature, causal and learner gates remain HOLD.

- [R82A / P23 first execution](docs/C3X_037_R82A_P23_RESULTS_20261204.md): actual exposed R81 dictionary diagnostic, 5 fitted layer/bucket groups (learned lower error than PCA in 3, small shared test); 12 support HOLD; 149 product unit tests PASS for legal capture/sample membership server and export. Native browser, fresh discovery, behavior, causality, and learner gates remain HOLD.

- [R80/R81 native micro-mechanism bridge](docs/C3X_037_R80_R81_RESULTS_20261204.md): actual SF16 NNUE transformed and hidden activation buffers, static parity128, 125 readouts; concept discovery and causality not yet established.

- [R79 / P22](docs/C3X_036_R79_P22_RESULTS_20261204.md): new-source 64 pairs, existing+stationary relation facts46/64; native overlays PASS, preference and learner relevance HOLD.

- [Competitive implementation audit](docs/C3X_035_COMPETITOR_IMPLEMENTATION_AUDIT_20261204.md) · [R78/P20/P21](docs/C3X_036_R78_P20_P21_RESULTS_20261204.md): same-capture evidence graph native PASS; sparse exposed R78 counterexample; guided comparison practice, learner utility HOLD.

- [0.35 R76 / P19 / R77 results](docs/C3X_035_R76_P19_R77_RESULTS_20261204.md): candidate-specific fact composition native PASS; exposed liability weakly discriminating, response relevance varies by judge; no causal or learner claim.

- [R75 / P18-A results](docs/C3X_034_R75_P18A_RESULTS_20261203.md): prospective 11 stable candidate pairs; generic joint goal primary relevance unsupported. Exact evidence identity integrated and native browser PASS.

- [R74 / P17-A results](docs/C3X_034_R74_P17A_RESULTS_20261203.md): two-engine exposed opportunity-cost pilot and native application-boundary refactor; fresh value relevance and learner gates remain HOLD.

- [R73 / P15 / P16 actual results](docs/C3X_034_R73_P15_P16_RESULTS_20261203.md): exposed soft-deadline experiment favors engine at100/250ms; local proof and full-history strategy actual browser PASS; no independent value or learner claim.

- [R71 B1 audit response](docs/C3X_034_R71_B1_CLAUDE_RESPONSE_20261203.md) and [R72 pilot](docs/C3X_034_R72_B1_PILOT_RESULTS_20261203.md): certificate/no-certificate split and certificate-first baseline. 7 new-source games, depth-stable2/7, geometry24/26 vs engine20/26 noncertificate; ~8.1x time excluding common prefix. Confirmatory HOLD.
- [B4 late material witness](docs/C3X_034_B4_LATE_MATERIAL_RESPONSE_20261203.md): actual pinned replay factual witness5/5 tactical, primary4/5 and original4/8 FAIL preserved.

- [P14 pair-bound evidence brief](docs/C3X_034_P14_EVIDENCE_BRIEF_20261203.md): native Chromium SUCCESS, 50 Python +8 Node tests. Selectable observed goal witnesses and coherent summary; no learner or causal claim.
- [R72 source admission](docs/C3X_034_R72_SOURCE_PREFREEZE_20261203.md) and [bulk-source amendment](docs/C3X_034_R72_B_SOURCE_ROUTE_AMENDMENT_20261203.md): original API HTTP429; source lock unverified, no engine contact. Broadcast CC BY-SA 4.0.

- [R70 goal-directed counterexample selection](docs/C3X_034_R70_COUNTEREXAMPLE_SELECTION_RESULTS_20261202.md): 746 new native searches, 722 eligible five-ply outcomes, geometry 48/48 versus engine44/48 with two replies per goal. Shared-budget caveat.
- [R71 shared response portfolio](docs/C3X_034_R71_SHARED_RESPONSE_PORTFOLIO_RESULTS_20261202.md): same exposed raw data, joint geometry47/48 vs engine44/48 at two shared replies; 502 local all-eligible zero-capacity triples. No independent, total-cost, or value superiority claim.
- [P13 persistent multiple rival cards](docs/C3X_034_P13_MULTIPLE_RIVAL_CARDS_20261202.md): actual native+Chromium PASS, distinct manual comparisons and no-search switch/restore, legacy schema migration unit tests. Learner utility HOLD.

- [R69 / P12 initial first-reply goal envelopes and origin audit](docs/C3X_034_R69_P12_FIRST_REPLY_BOUNDS_AND_ORIGIN_AUDIT_20261202.md): 19,530 abstract support vectors checked in six pure Python tests. Fixed-policy first-reply coverage, conservative logical bounds; UI/export and native Chromium acceptance PASS (CI46683229672). No fresh chess cohort or scientific promotion.

- [R68 complete first-response policy portfolio](docs/C3X_034_R68_RESPONSE_POLICY_PORTFOLIO_RESULTS_20261202.md): 746 native queries, 722 response-depth observations, 22/24 nonmaterial direction agreements, one strict reversal, ten sampled-unanimous/full-not cases; one-own-move material nondecrease is tautological. Exposed diagnostic, not prospective confirmation.

- [R36 operating loop and Claude handoff](docs/C3X_031_R36_RESEARCH_LOOP_AND_COLLABORATION_20261127.md)
- [Machine-readable priority ledger](docs/C3X_031_R36_PRIORITY_LEDGER_20261127.json)
- [P3-B field and exact checkpoint audit](docs/C3X_031_R36_P3B_FIELD_AND_CHECKPOINT_AUDIT_20261127.md)
- [R40 native negative TT contact, history-aware product and verified Drive receipts](docs/C3X_031_R40_CHECKPOINT_NATIVE_NEGATIVE_CONTACT_AND_HISTORY_PRODUCT_20261127.md)
- [R41 scalar history contact, browser regression, R42 frozen rescue](docs/C3X_031_R41_HISTORY_CONTACT_AND_R42_RESCUE_20261127.md)
- [R43–R44 singleton minimum and public reference audit](docs/C3X_031_R43_R44_SINGLE_CELL_MINIMALITY_AND_REFERENCE_AUDIT_20261128.md) · [Evidence map](docs/figures/C3X_R43_R44_EVIDENCE_MAP_20261128.svg)
- [R54–R55 native depth-prefix diagnostic and paired checkpoint selection audit](docs/C3X_031_R54_R55_DEPTH_PREFIX_CHECKPOINT_POLICY_20261128.md): 12 native searches; 64 actual frozen-game replays; development evidence only.
- [0.32 historical proposal](docs/C3X_032_CONDITIONAL_PLAN_AFFORDANCE_PROPOSAL_20261128.md) · [R58 common-depth interaction](docs/C3X_031_R58_COMMON_DEPTH_RECEIVER_INTERACTION_RESULTS_20261129.md): one-way transfer, reverse non-rescue, retry-boundary projection insufficiency. No independent transport claim.
- [0.32 R59 retry-boundary scalar contact](docs/C3X_032_R59_RETRY_CONTACT_RESULTS_20261129.md): 6 native searches, exact R58 parity, first aligned read difference at serial2, causal mediation HOLD.
- [R60 retry-only single-cell falsifier](docs/C3X_032_R60_RETRY_SINGLE_CELL_RESULTS_20261129.md): eight actual searches, computation changes but endpoints unchanged.
- [R61 held-response plan cost prediction](docs/C3X_032_R61_SELECTIVE_PLAN_COST_PREDICTION_RESULTS_20261129.md): 216 new analyses, no predictor improves over majority; label support HOLD.
- [R62 A.C.A.S scoped source audit](docs/C3X_032_R62_ACAS_SOURCE_AUDIT_20261130.md) · [Offline metric diagnostic](docs/C3X_032_R62_ACAS_METRIC_AUDIT_RESULTS_20261130.md): no improvement from position-sensitive loss transforms on exposed R61 rows.
- [R63 historical Maia typed evidence court](docs/C3X_033_R63_MAIA_TYPED_EVIDENCE_RESULTS_20261130.md): 96 archived positions, 1152 typed records, 1558 mutation rejections, top-k censoring explicitly preserved.
- [R64 macro plan contrast](docs/C3X_033_R64_MACRO_PLAN_CONTRAST_RESULTS_20261130.md): 1660 native searches; a cheap strategic goal contradicts stable near-equal root preference.
- [R65 joint opportunity portfolio audit and 0.34 activation](docs/C3X_034_MACRO_OPPORTUNITY_PORTFOLIOS_ACTIVATION_20261130.md): one strict superset but unresolved root preference; no successful explanatory dominance claim.
- [R66 complete legal response support](docs/C3X_034_R66_RESPONSE_SUPPORT_RESULTS_20261130.md): 1418 native searches; sampled/full preference classification differs in four of six exposed pairs, common-response bias reaches 510cp.
- [R67 goal baseline and subset-size audit](docs/C3X_034_R67_GOAL_BASELINE_NULL_RESULTS_20261130.md): Claude-informed retrospective falsifier; 14/72 original goal labels change, only four of 24 sampled replies plausible at both tested depths.
- [Repository retirement and archive custody audit](docs/C3X_031_R36_REPOSITORY_RETIREMENT_AUDIT_20261127.md)
- P3-B: R40 passive native parity PASS; 19 differing TT clusters unqueried before Y1 in the exposed P2-028 prefix. R41 identifies seven actually read changed scalar history cells and divergent node-dependent draw calls; R42 reciprocal H7 restoration transfers Y1/Y2 and final move in both exposed worlds with exact-image, self and placebo controls (24 native searches). R43/R44 show minimum cardinality one within the exposed H7 comparison; broader necessity and independent transport remain HOLD.
- Track B next: full-game pre-outcome moment triage including quiet moves, evidence-frozen label-swap robustness, then blinded correctness/usefulness/calibration evaluation on disjoint positions. P7 browser acceptance is not human-utility evidence.
- Literature: [single missing-literature ledger](https://drive.google.com/open?id=1NtFbOpy9Mcv_f-f_iIr6adDuZQTyWoy1). Drive first; no parallel lists.

Default: Discover → learn → propose → score → select → execute → verify/falsify → rescore → integrate → iterate. Scores are ordinal judgments, not probabilities. Gates and Pareto comparison precede explicit bottleneck judgment; no weighted sum. Claude results count only after actual submission.

## Repository map

| Path | Role |
| --- | --- |
| c3x/, c3x_explain/, product/ | Research primitives, explanation and product surfaces |
| patches/stockfish16/, tools/, harness/ | Source overlays, experiment drivers and validation; some legacy dependencies |
| receipts/, evidence/, frozen/ | Bounded evidence and frozen records; preserve failures |
| docs/, paper/ | Scientific reports, protocols and manuscript lineage |
| .github/workflows/, tests/, crates/, compiler/, cmd/ | Executable reproducibility and tests; historical workflows are not automatically disposable |

[Governance](GOVERNANCE.md) · [Custody](docs/CUSTODY.md). Main is canonical; no bot-authored commits. Stockfish 16 pinned upstream: `68e1e9b3811e16cad014b590d7443b9063b3eb52`.

## Historical record

The full previous README (367,102 text characters; blob `e538b9868a5b57000f1226cb2151f3fc5d28d27c`) is preserved at [pre-reorganization main d7dcba4](https://github.com/WhoSia/C3X/blob/d7dcba4cf8ee7725b9af68007b5bddcfcf226208/README.md), where relative links resolve against the original revision. This replaces navigation, not evidence. [Older 0.16 snapshot](docs/archive/README_PRE_C3X016_CANONICAL_20261009.md).

Original bytes: [Drive data room](https://drive.google.com/drive/folders/1eWHPdlKM1Jlesec7Iu87LlHbuNER0b95) · [legacy archive](https://drive.google.com/drive/folders/1kmsG0DcGLV2qnQLEtVsKqzEcue-q3L1T). Remove code only after verified Drive custody and dependency/restore checks, not simply because it is old.
