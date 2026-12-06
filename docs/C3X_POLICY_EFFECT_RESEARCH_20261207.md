# Reply-policy effect bounds, acquisition replication and selective claims

2026-12-07 KST. Follow-up to [adaptive acquisition and anchored relevance](C3X_ADAPTIVE_RELEVANCE_RESEARCH_20261207.md). Research only; no default MCP or UI changes. Preserve both original science/learner gates.

## Frozen split and acquisition

- product/c3x_policy_effect_cohort.py at 8e2c3a59 selects 16 roots before engine outcomes from the pinned TWIC1673 ZIP. Excludes exact game hashes, FEN4 checkpoints and normalized event headers of the previous frozen 24-root cohort, at most two per new header. 9 new event headers; SHA256 8b18adcb7f3cd0d83972fef0f900bfb167caf31184d536d7359332569f142d16. Same issue and incomplete historical exposure audit; do not call this independent of all C3X work. The inherited source filter admits SpeedChess aliases, so not a classical-only cohort.
- product/native_c3x_policy_effect_experiment.py at 96606676, workflow f7b92008. [CI 47703976157](https://github.com/WhoSia/C3X/actions/runs/47703976157) succeeded. Pinned original Stockfish16 NNUE and Maia3-5M CPU (checkpoint ba14208b2992d85502f5fb501934abf6aaaeb355e9f3fdf90e326911f562524f). 16/16 two-candidate roots, initial root MultiPV2 (not unconditional best). Each child has its own top-three engine screen and top-three Maia1800 replies; union selected, no identical-UCI constraint. Full Maia legal distributions for ELO1200/1800/2400 with history, full uniform legal policy, reciprocal rank conditional on engine screen, and deterministic first engine reply. The rank model is synthetic, not a calibrated opponent distribution. Maia probabilities are model outputs, not measured human frequencies.
- 135 selected candidate/reply pairs. Fixed 80k forced vs adaptive 40k forced + 40k post-pair only when short, both actually run, deterministic hash-counterbalanced order, existing fresh game token per search. 91/135 vs 110/135 full paths; 80 both complete, 30 adaptive only, 11 fixed only, 14 neither. Per-root 11 improved, 2 tied, 3 worse. Fixed 135 calls, 10,746,590 reported nodes, 16.69746s summed function time; adaptive 178 calls, 7,084,785 nodes, 11.63041s. +14.07pp coverage, -34.07% nodes, -30.35% measured function time. Same requested ceiling, not equal consumed work. Timing measured in one CI environment, not end-to-end latency. Screen 48 calls/1,921,125 nodes; total 361 calls/19,752,500 nodes. These are repeated positive diagnostics, not a general performance guarantee.

## Partial identification

product/c3x_policy_effect_bounds.py at 316e81cf. For a directional event at plies 6/8, each reply gets one legally replayed selected PV; full path without event is a model-specific absence. A short or unsearched path remains unknown. Lower = observed hit mass; upper = lower + unknown mass; candidate A-B interval = [L_A-U_B,U_A-L_B]. No renormalization on observed support, confidence interval or true future play claim. One PV per reply cannot characterize downstream response uncertainty. Events enumerated from union of observed positive/negative directional effects, not all conceivable features.

| Policy | Mean sampled mass | Mean complete mass | Resolved event directions /137 | Roots with >=1 resolved /16 |
| --- | ---: | ---: | ---: | ---: |
| Uniform full | .128304 | .109055 | 0 | 0 |
| Maia1200 | .782080 | .667750 | 62 | 12 |
| Maia1800 | .869318 | .735959 | 72 | 12 |
| Maia2400 | .903415 | .781889 | 77 | 13 |
| Engine rank conditional | 1 | .829545 | 80 | 13 |
| Engine first only | 1 | .8125 | 44 | 12 |

Maia1800 complete-case differences >=.25: 71, 18 unresolved when missing mass restored. Uniform full: 100 such naive gaps, all unresolved. Directional difference does not imply benefit or explain engine choice; no learner/expert evaluation. Artifact 16010851722 ZIP SHA256 8665674d54217e6798b99a77b92b55d218baa7b1392fb6bbb60ea892c561cdce, JSON SHA256 8b50f0f252c20d083f6acce1fba9dee2ff2f8e085c1f72e82b8878b781086ea6. Downloaded ZIP/JSON verified with CRC.

## Mass scheduling and selective claims

product/c3x_mass_scheduler.py and product/c3x_policy_claims.py. Equal query count, fixed acquired union pool, 4 queries across A/B; uniform mixture of three Maia Elo policies defines objective. Greedy highest weighted mass maximizes additive sampled mass within fixed pool at equal cost, not observed complete mass or explanatory value. Balanced variant alternates lowest count branch. Engine top2 each and Maia1800 top2 each baselines. Uniform k-of-N expected mass exact using inclusion probability. No outcomes used for selection; offline replay, not fresh engine runs or full legal pool test.

[Audit CI 47704334599](https://github.com/WhoSia/C3X/actions/runs/47704334599) succeeded.

| Policy | Mean sampled mass | Mean complete mass |
| --- | ---: | ---: |
| Global mass | .749273 | .649268 |
| Balanced mass | .740877 | .640871 |
| Maia1800 top2 | .738528 | .638523 |
| Engine top2 | .570237 | .502265 |
| Uniform expected | .420109 | .366093 |

Small gain over Maia baseline, not evidence of general superiority. 1,644 structured direction claims (both directions per observed event/policy) checked: 335 supported, 526 contradicted by interval, 783 unresolved. Agreement with interval direction is an internal consistency test, NOT independent accuracy or natural-language claim verification. Fingerprint identifies supplied policy, replay observations, candidate UCI and exact claim content, not authenticated provenance. Artifact 16011046069 ZIP c0676edecadbda6313022ea720b6b4011716b5816356d8126bf53779051636ef, JSON e966df8065b760804eec0d60956641e8831081299608be7abcda49d1efd665e2, verified both hashes and CRC.

## Policy sensitivity

product/c3x_policy_sensitivity.py at a76e807a; [audit CI 47704500616](https://github.com/WhoSia/C3X/actions/runs/47704500616) succeeded. Across 137 root/event keys: three Maia Elo policies 61 robust same-direction, 17 partial, 59 unresolved, no opposing determinations. Engine-only family 44 robust, 36 partial, 57 unresolved. Engine+Maia family 34 robust, 55 partial, 43 unresolved, 5 opposing directions across 3 roots. All six policies (including uniform) 0 robust, 89 partial, 43 unresolved, 5 conflicts. Policy families declared for post-hoc diagnostic; no claim of universality or causality. Artifact 16009992721 ZIP 57948585b5f1632f8725302ddc0b24efd810fca8a326853413b3eedaebe1c0ce; JSON e14def24a54fc2a2115ef05935d3ad6b3de9da0ac3caeb64f2ef2fc44bae6a8a. Downloaded both hashes/CRC verified.

[Regression 47704486161](https://github.com/WhoSia/C3X/actions/runs/47704486161) 248 Python + 18 JS passed. Earlier qualified-effects regression cancelled by newer pushes, superseded by this successful full regression. No Drive archival or deletions. Next: bounded opt-in research harness for adaptive probes and policy contrasts with native MCP acceptance; independent new source cohort and downstream uncertainty; claims need actual semantic/expert/learner evaluation. Do not promote the research default merely because the algebraic interval checks pass.
