# P10 — History-aware conditional plan coach
2026-12-01 KST. Product milestone inside research 0.34 ACTIVE. User direction: macro capabilities before further micro-tuning.

## Implementation
P10 connects existing P4 recursive strategy-tree construction to the P8/P9 completed-game review. New /api/review/plan requires a validated full history and a distinct legal candidate pair. Each root uses Stockfish classical depth 8, top-two opponent responses, one engine-selected own response, then another top-two opponent layer and own response. Up to four leaves per candidate. Legal replay verifies trace identity, and terminal paths are retained separately. No change to legacy FEN-only strategy/mirror gating.
- Goal observations: center attack-square coverage, simple material balance, minor-piece geometric activity (attacked squares excluding own occupancy). Baseline is immediately after the first opponent response, not the original board. Only nonterminal five-ply paths are included in comparative goal counts. Material preservation is nondecrease, other goals require strict increase. These are proxies, not a goal optimizer or opportunity cost.
- UI question tabs: repeated observations across first-response branches, goal differences, replayable individual reply paths, and limitations. Answers are deterministic evidence-linked templates, not free-form chat. Plan evidence cached in the browser under ply and ordered candidate-pair identity, not reused for a different pair. Markdown export includes plan evidence.
- No online playing-site integration, human utility proof, independent referee, exhaustive reply coverage, or original-engine causal claim.

## Validation
[CI 46665941464](https://github.com/WhoSia/C3X/actions/runs/46665941464), job 142707768830, tested head 5aabf24d2897ddf1f532bebabeea4072b34f5403, SUCCESS. 44 unit tests (4 review, 5 P9, 5 P10, 4 scout, 26 local web), JS syntax and actual pinned native Stockfish + Chromium acceptance. Existing 33-ply Morphy review retained: 32 comparable, one only-legal, 30 finite, seven quiet eligible, two reserved, six automatic cards, 97 scan calls excluding additional card/scout/plan work. Browser confirmed new P10 question tabs, selected-pair identity, history preservation, legal replay and export. Zero browser JS errors.

Native browser plan fixture 1...e5 vs 1...d5, one preceding half-move. Four complete nonterminal five-ply leaves per candidate; first-response coverage 2/29 vs 2/31, so no full-support inference. Goal observations: central 4/4 vs 3/4, material 4/4 vs 4/4, geometric minor mobility 4/4 vs 2/4. Both roots made 3 opponent queries + 6 own-response queries, 18 queries total. This is an exposed product fixture, not evidence that e5 is objectively better, not a statistically independent cohort, not actual long-term intent or calibrated robustness.
Unit contracts: history preservation through engine calls, swap symmetry under simulated engine, terminal paths excluded from goal success, incremental baseline, altered trace rejection, invalid candidate fail-before-search.

## Custody
Artifact 15497336022, ZIP 997836 bytes, SHA-256 ce06350fd9394c581f0d5364e5bb37b9e9b06662c9d86892cbcd79a75990a395, seven ZIP members CRC verified locally; p10-plan-coach.json SHA-256 9a93223d3c5e8c2d0337ac2594414e5737a42ce98e60ca936ebdb23a8ced839d. Remote Drive custody not verified.

## Next
Product P11: completed-game study workspace, review sessions and selected-position questions grounded in existing evidence. Expand explanation synthesis beyond template responses, but preserve typed source attribution and abstention. Longer-term strategic plan assessment, full reply coverage, independent engine comparison, Claude A1/A3 reproduction, and actual learner evaluation remain open. No promotion of research 0.34 or scientific HOLD gates.
