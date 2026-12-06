# Origin recovery and prior-art implementation — 2026-12-07 KST

Research-first C3X 40 continuation. No version bump or causal/learner gate promotion. Existing 0.39 native assistant and opt-in MCP contract remain unchanged.

## Historical backflow (reviewed actual repository records)
- 0.1–0.3 founding contrastive question, early BRPP/LDF/PAG lineage recovered from [early rival inheritance](../c3x/ontology/c3x-012-early-rival-inheritance.md), [0.32 proposal](C3X_032_CONDITIONAL_PLAN_AFFORDANCE_PROPOSAL_20261128.md) and historical context. LDF_01 external replication failed; structural legal options were not validated human concepts. Raw early transcripts/corpora not exhaustively recovered this turn.
- [I10-P3 ECL](EXPLANATION_I10_P3_EVIDENCE_COMPILED_LIGHTWEIGHT_CHESS_JUDGMENT_20261013.md), actual c3x_explain/evidence_compiler.py and ecl_tiny_selector.py: source-scoped warrant and typed atom selection; tiny selector proxy labels, not human utility. Retain authority firewall and no automatic causal wording.
- [P0-F](C3X_026_P0F_LEGAL_OPPORTUNITY_WITNESSES_20261018.md), [P2-A negative](C3X_027_P2A_CAPTURE_OPPORTUNITY_NEGATIVE_AND_MISSING_LITERATURE_20261019.md): raw capture availability insufficient; prior sampled legal support cannot certify universal affordance. P2-A requests actual moved-piece capture witness including en passant.
- [P24](C3X_029_P24_BETTER_IS_NOT_ONE_METRIC_20261102.md) and [P26](C3X_029_P26_AFFORDANCE_VALUE_GAP_FORMAL_COUNTERMODEL_20261102.md): separate factuality, discrimination, transport, learner transfer, cost. Existence of a legal action satisfying a predicate does not imply greater minimax utility.
- 0.30–0.37: P2 predictor prospective negative, R42–44 local conditional history rescue and R82B/C learned feature search prediction negative remain distinct; no semantic bridge from native causal evidence. [R65](C3X_034_MACRO_OPPORTUNITY_PORTFOLIOS_ACTIVATION_20261130.md) joint affordable portfolios, not scalar count. Prior exposed R64/R65 already investigated restricted goal cost; the new diagnostic below is a continuation, not a first-ever result.
- [R87](C3X_038_R87_P25_GENERAL_EXPLANATION_RESULTS_20261207.md), R88 and current policy work: time-resolved evidence and history-aware comparison; no single PV or recurrence claim as strategic proof.

## Exact legal shallow affordance + temporal forecast
Source product/c3x_legal_affordances.py c2f6e4ff; tests 937a3d52; audit 214fdb21; [CI 47707909364](https://github.com/WhoSia/C3X/actions/runs/47707909364) at 4a9cbd46 SUCCESS. Reacquired pinned TWIC1673 source and exact 16-root cohort (SHA256 8b18adcb7f3cd0d83972fef0f900bfb167caf31184d536d7359332569f142d16), verified prior policy receipt SHA256 8b50f0f252c20d083f6acce1fba9dee2ff2f8e085c1f72e82b8878b781086ea6, reconstructed full supplied history, replayed all 135 selected adaptive lines. No new engine calls. 32 candidate branches, 1163 legal first replies, 44669 legal own actions. Terminal candidates/replies treated separately. Exact one-action witness, not plan value. Field strict_recapture specifically means capture of the opponent's immediately moved piece (actual victim square including en passant), not necessarily a recapture of a previous capturing move. Check-not-immediately-capturable only concerns the moved piece destination, not every checking piece or overall safety.

| Event | Universal candidate branches /32 | Available /135 selected | Realized /135 | Available not realized |
| --- | ---: | ---: | ---: | ---: |
| Capture | 23 | 122 | 52 | 70 |
| Moved-piece capture | 0 | 60 | 19 | 41 |
| Check | 2 | 88 | 8 | 80 |
| Promotion | 0 | 0 | 0 | 0 |
| Narrow check-not-immediately-capturable | 0 | 11 | 3 | 8 |

Exact candidate-specific legal reply support permits full Maia1800 mass for shallow affordances (not deeper event probabilities). Across 16 candidate pairs, witness-mass absolute difference >=.25: capture3, moved-piece capture7, check5, promotion0, narrow check3. No explanation relevance inference. 

Equal acquired prefix forecast (plies 0/2/4) on 110 complete paths, 13 metrics x 2 signs = 2860 correlated feature/sign rows. Predict final-two direction at plies6/8. Frozen endpoint-at4 vs conservative sign persistence at2&4. Endpoint precision .587601, recall .652695, balanced accuracy .796062 (TP218 FP153 FN116 TN2373); persistence .652174/.359281/.666972 (TP120 FP64 FN214 TN2462). Negative for overall predictive advantage of this particular persistence heuristic; no human quality result, no claim against all temporal models.

Artifact16011579642 ZIP SHA256 5d78c588b5d5414de4576f067381f93ef1568b1f25a62dce3c511f33d5a7f01a, JSON acee8e9dc11504cc37a8d61f058977859afbfc50086c360ad0956486dc2dd1fb; downloaded ZIP/JSON hashes and CRC verified.

## Queen donor components
Bhaskar, Cheng, Chen, *Language Models that Play Chess and Explain Their Moves* arXiv:2610.03695v1, original HTML https://arxiv.org/html/2610.03695v1, section 3.2 and Appendix D inspected. Implemented small original four-stage programmatic board QA (product/c3x_board_qa.py 19c9fa9d, tests 47f295f6): static/dynamic current/future, exact replay, piece identity and legal action sets. 320 generated QA items in same exposed audit: 64 static current,96 dynamic current,64 static future,96 dynamic future. Self verification only, not independent LLM accuracy or training. No Queen encoder/decoder, iterative distillation, model weights or dataset reproduction.

Appendix D motivates bottom-up tree comparisons. product/c3x_value_backup.py 4c0d8423 + tests 07a7b64a propagates finite reported score intervals through min/max, unknown unsearched edges [0,1], 10pp expected-score comparison margin. Uses python-chess SF16 WDL expected score, not the original paper's exact judge or real win probability. Mate scores withheld from numeric comparison, bounds retained. It is an adaptation, not exact reproduction.

## Actual restricted plan-value diagnostic
[CI 47708135820](https://github.com/WhoSia/C3X/actions/runs/47708135820) at da5a59df SUCCESS; native script e76af2eb. Same prior 16 exposed roots; independently selected per-candidate top engine reply plus top Maia1800 reply from frozen receipt, deduplicated. For each legal nonterminal pair, unrestricted own 40k search then 40k restricted to all legal moved-piece capture or check witnesses if unrestricted first move is not in that set. Reuse unrestricted receipt when it already satisfies the predicate. Same after-pair position and requested nodes; compare finite SF16 expected-score intervals with margin .10. 45 pairs,79 new engine calls,3,162,365 reported nodes.

| Event | Unavailable | Available | Unrestricted first action satisfies | Restricted calls | Unrestricted ahead >=10pp | Otherwise unresolved |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Moved-piece capture |28|17|9|8|2|15|
| Check |17|28|2|26|13|15|

No claim of exact constrained minimax value. E.g. exposed 67da18f1 e3e2/b6b7: c4d5 unrestricted +291cp vs restricted f3f7 check -170cp; score report finite. Both retained-reply tree comparison directions appeared once each over 16 roots at margin .10, 14 unresolved; accounting for unsampled replies all16 unresolved. Thus cannot elevate partial tree comparisons to all-reply preference. Existing R64/R65 restrictions and negatives preserved.

Artifact16012620932 ZIP SHA256 6fbaa0e18e7a75667b1c675fd46cd05a9d1bf547eef7451cee57bd466ee1e292, JSON b1f16abb367a320fefa3c7998108add940783e1493e850adba5ede7c19ca6175, downloaded hashes/CRC verified.

## Cui donor reconstruction
Cui, Ling, Ng, *Communicating Chess Strategies in Natural Language*, Findings EMNLP 2026 DOI 10.18653/2026.findings-emnlp.1560, https://aclanthology.org/2026.findings-emnlp.1560.pdf, sections 4.1/5, figures3/5 and metric section6.1 inspected. product/c3x_strategy_reconstruction.py 35980bfc + tests37b468e1: construct own engine best-response partial strategy with top-k opponent replies; evaluate a supplied solver by screening opponent replies, rolling out one solver move per reply, selecting lowest reported player score, repeating. Adapted root-locked completed-game study (not paper's puzzle corpus, LLM or human study). Native experiment 0e1f15f8, workflow ecdb8e23, [CI 47708378593](https://github.com/WhoSia/C3X/actions/runs/47708378593) in progress when this record written. Fixed initial candidate, 5-ply horizon, k=3, actual Maia1800 deterministic fallback, compare no guidance vs principal subset vs full partial structured guide; common cached search oracle within each candidate, sigmoid .00368*cp per paper, mate/terminal convention explicit. Not exhaustive exploitability; point reports may include UCI bounds, recorded as such. No text generation or human transfer.

[Regression 47708359749](https://github.com/WhoSia/C3X/actions/runs/47708359749) passed 271 Python +18 JS. Prior cancelled regression superseded. No new MCP tools, Drive upload, code deletion, causal or learner promotion.

### Native reconstruction result (observed)

CI 47708378593 SUCCESS at ecdb8e23. Two exposed root positions, four fixed candidate moves, 48 structured guide entries, 113 actual Stockfish calls and 4,523,122 reported nodes; 31 Maia calls. Shared deterministic caches across conditions within each candidate; not separate equal-budget executions. The three settings share the first move and evaluator branching k=3; guidance differs in size and construction cost.

| Condition | Mean final reported player score | Improved/worse versus baseline (point reports) | Guided selected own actions |
| --- | ---: | ---: | ---: |
| No guidance | .533087 | — | 0 |
| Principal subset | .546304 | 1 / 2 (1 tied) | 3 |
| Partial tree | .566884 | 4 / 0 | 8 |

Each condition has one final UCI-bound report (same b7b6 candidate); do NOT claim four established value improvements or interpret these as confidence bounds. Among three unbounded final-score cases partial-tree point differences are approximately +.07982, +.00052, +.00136. Tiny differences are not meaningful proof of better moves. Four candidates nested in two exposed positions; same engine guides and judges, so this is a plumbing/behavioral proxy, not independent transfer, not a matched-size guidance comparison, and not a natural-language reproduction of Cui. Greedy sampled opponent path can change with solver, not exhaustive exploitability. Need fixed evaluation sets / independent referee and source-disjoint game families; use exactly the same solver with no guidance / concepts / PV / structured tree / natural language at explicit budgets.

Artifact16012267354 ZIP SHA256 c8a7034e77ab24f6bad4cf5bd56e4694c5afa020743c92d5baca6c9c39480618, JSON 7c49641d375540a7c89980f8de82efd8496b7839dcc55b58a93157157963f169; both downloaded hashes and ZIP CRC verified.

## Next decisions

Recover R65 joint affordable opportunity portfolios on current policy-specific legal support, rather than relabel individual capture/check events as strategy. Use already frozen evidence for diagnostics; prospective independent games for confirmation. Reuse ECL typed claim authority and Queen QA to evaluate actual model realization; Cui downstream reconstruction should compare equally furnished structured and text conditions, with separate factuality and human transfer gates. Native internal-source causal intervention remains a separate Track A research program. No automatic version/gate promotion.
