# C3X 41 — Counterexample-driven Chess Theory Learning

2026-12-08 KST. Research-only continuation of 0.39. User direction: semi-BYOI-style use of existing engines and models to create independent chess theory and learning technology. Keep practical analysis and theory discovery alive together.

## Prior state and literature
The prior head dddafae6 records actual ray geometry integration and negative bidirectional NNUE diagnostics: factorized geometry did not beat coarse labels at predicting fc2, and reverse nullspace decoding did not beat rule+raw. Do not equate geometry with learned mechanisms.

[Gaessler & Piezunka (2023)](https://doi.org/10.1002/smj.3512), [owned original](https://drive.google.com/file/d/1mG5O_TPLpi3MtdvDQenh04Xrf-plJ5G9/view), [shared study note](https://app.notion.com/p/42fef561cf9281a68207cc6e142f13b7), SHA256 0747ee6c751b4a795a324b7e38f9953a0e568bc1f5d7e043fcab996897790f6e. Table 4 model 3: access x opponent blunder coefficient -0.028 (SE .013). Historical regional access, not individual training assignment; not evidence for a modern Maia tutor. Separate recognition of human mistakes, best-response robustness, and learning transfer.

## Method
For a finite set H of candidate explanations and a set X of evidence-backed question cases, every hypothesis predicts a categorical answer or null (unknown). For each x, form E_x containing unordered hypothesis pairs with two known, different answers. For a set S of examples, f(S)=|union E_x|. f is monotone submodular: marginal gain is the cardinality of the new elements not yet covered, so it cannot increase with S. Under unit costs and a cardinality budget k, greedy gives the standard 1-(1-1/k)^k lower bound relative to the finite optimum (k>=1). This is about formal pair coverage, not actual learning gain. Exact subset enumeration is available for <=20 cases. Unresolved pairs remain explicit, including pairs that no available example separates. A null is not a negative example.

In chess, candidate hypotheses might concern absolute pin, legal mobility, a later capture, and a goal that persists through alternate replies. Source-backed legal replay and scoped finite-engine receipts must independently establish the prediction/observed labels. Do not treat a hypothesized mechanism as a fact, and do not claim that differing UCI sets across unrelated boards have identical semantic meaning.

## Actual diagnostic
- [selector](../harness/c3x_contrast_curriculum.mjs) introduced at f8da46e0850e6725816555e8966758e110a5ed95.
- [extended regression](../harness/c3x_contrast_curriculum_diagnostic.mjs) at 99352ed95c5d9116e9a2123aca9deb9f534ec7da.
- Reproduction: node harness/c3x_contrast_curriculum_diagnostic.mjs
- Executed in JavaScript tool runtime; first 4096 matrices of 4 hypotheses x 3 binary examples, k=2, independent subset oracle matched every exact result; greedy no losses on this restricted family. Eight edge checks including unknowns, zero budget/gain, deterministic tie and invalid inputs.
- Extended 6 hypotheses x 3 binary examples with last hypothesis fixed to zero per case (row complementation leaves pair differences unchanged): 32768 matrices, independent oracle agrees on all, greedy loses on 900 matrices, worst observed ratio 11/12. Example rows 110000, 101000, 111000. Greedy chooses 111000 and 110000, distinguishes 11/15; exact chooses 110000 and 101000, distinguishes 12/15. H4-H6 remain inseparable.
- No native engine, browser, human participants, or learner outcome measured in this stage. No product promotion or version bump.

## URA pilot and next
RT-20261207-007 is nonbinding. Baseline was already exposed to the URA pointer in prior chat, no blinded B0. A10/A14/A16: same two-example budget, independent enumeration, synthetic vs real learning explicitly separated. These are retrospective observations, not a primary prospective paired receipt. Future: build a new bank of completed-game position pairs using exact legal ray data, then compare random, Maia-frequency, greedy and exact examples at the same number of examples and equal search budget. Keep geometry, observed effect and explanatory hypothesis separate. Evaluate on fresh positions and human-move recognition before learner claims. Theoretical or application success does not require better NNUE decoding.
