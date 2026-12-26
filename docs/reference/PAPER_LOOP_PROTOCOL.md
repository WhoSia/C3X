# Paper Loop Protocol (Stage 5.1)

Applies to every paper pass in this repository. It extends the Stage 5 workflow and does not replace AGENTS.md or CLAUDE.md.

## Artifacts in the loop folder
- paper_v1.md, review_round1.md, paper_v2.md, response_to_reviewers.md, review_round2.md
- evidence/ (result JSON and source reports copied from a named commit, plus SHA256SUMS)
- verify_numbers.py, verified_numbers.json, verify_numbers_v1_report.json, verify_numbers_v2_report.json
- claims.json, bib_allowlist.json
- paper_loop_state.json

## Gates (all must hold before owner approval)
1. verify_numbers.py --paper paper_v2.md exits 0 and prints all checks passed.
2. paper_gate.py paper_v2.md --claims claims.json --bib-allowlist bib_allowlist.json --stage submission --strict reports 0 errors and 0 warnings.
3. slop_gate.py --mode paper --strict reports 0 errors and 0 warnings for every loop markdown file.
4. Every issue id in review_round1.md appears in response_to_reviewers.md with a fix location or a rejection reason.
5. review_round2.md states SUBMIT_READY or NEEDS_EXPERIMENT and carries a GAP_LIST with experiment, cost and priority.

## Review roles (M37, separate inputs)
- A statistics and evidence inspector: recompute shares and intervals, check denominators, selection bias, multiplicity, independence assumptions and leakage.
- B falsification sceptic: give 5 to 8 hardest attacks, including an implementation-artifact attack and an out-of-sample attack.
- C editor and reproducibility auditor: run paper_gate.py and slop_gate.py, check citations in bib_allowlist.json, reproduction commands, limitations and failure rows.

Do not blend the three roles into one sentence. Do not use a single weighted score. Use LIRA/JEV axes S, U, F, I (0 to 1 ordinal, or null) with a non-compensatory P0 constraint, then M8 order: P0 -> Pareto -> Minimax Regret -> VOI.

## Stop rules
- max_rounds defaults to 3. Exceeding it stops the loop with verdict NEEDS_EXPERIMENT.
- A normalized issue signature that appears in both round 1 and round 2 stops the loop and sets NEEDS_EXPERIMENT; the repeat is evidence that the gap needs an experiment, not another edit.
- A post-hoc analysis is labelled exploratory (post-hoc) and stays separate from preregistered claims.
- Same-sample reuse is not a confirmation. A second engine that picks another refutation does not confirm the first.
- An exploratory result adds no product sentence and no learner claim.
- Submission, mail and release are owner actions.

## State file (paper_loop_state.json)
Fields: stage, round, max_rounds, issues_round1, issues_round2, repeated_signatures, gates (verify, paper_gate, slop_gate), verdict (SUBMIT_READY, NEEDS_EXPERIMENT, STOPPED_MAX_ROUNDS, STOPPED_REPEATED_ISSUE), gap_list.

## Commit rules
One commit per artifact group: (1) protocol and loop runner with tests, (2) evidence copies and SHA256SUMS, (3) verify_numbers.py and reports, (4) paper_v1 and review_round1, (5) paper_v2, response and review_round2. Author = Committer WhoSia, no AI trailer, fast-forward push only.
