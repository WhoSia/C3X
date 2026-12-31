## Paper mainline (user direction, 2026-12-24)

- The next high-value work is one paper, not another dated micro-report.
  Read [docs/reference/PAPER_MAINLINE_WORKFLOW.md](../../reference/PAPER_MAINLINE_WORKFLOW.md)
  and advance its stages in order: 0 claim inventory -> 1 mainline and derivative
  sketches -> 2 venue match -> 3 evidence bundle and re-verification -> 4 human
  evidence or honest scope reduction -> 5 draft, independent red-team, revision.
- Every new experimental unit names the mainline claim or stage it serves; a
  result that serves no claim is recorded in CURRENT_STATE and not started.
- One mainline paper plus at most three derivative sketches. Do not open a fourth.
- No paper claim without a report in docs/research, a receipt and a reproduce
  command. HOLD, INCONCLUSIVE and withdrawn results stay in the paper as failure
  cases; never delete them.
- A human learner study is not run without the user's explicit approval (user
  direction, 2026-12-23: no learner is being recruited). Default is an honest
  scope reduction with engine-verifiable benchmarks.
- Submission is the user's act. An agent prepares the manuscript and the
  submission checklist; it never submits, emails editors or creates accounts.
- The mainline report and the workflow live in Git; the Notion ledger gets one
  section per session as above; Drive holds large evidence. Do not add a new
  parallel paper register.

## Paper loop (paper mainline Stage 5, one bounded pass)

- Every paper pass runs in order: draft -> verify_numbers.py (exit 0) -> M37 three-role review -> revise with a response table -> paper_gate.py --stage submission --strict and slop_gate.py --mode paper --strict (0 errors) -> owner approval. Read docs/reference/PAPER_LOOP_PROTOCOL.md before starting a pass.
- A number enters a draft only after verify_numbers.py recomputes it from stored result files; a sentence with a share carries its interval and sample. Stored evidence is copied under the loop folder with SHA-256 and the commit it came from.
- The three review roles (statistics/evidence inspector, falsification sceptic, editor/reproducibility auditor) are separate inputs. No merged verdict sentence; use LIRA/JEV axes and the M8 non-compensatory order (P0 -> Pareto -> Minimax Regret -> VOI).
- Stop the loop after max_rounds (default 3) or when the same issue signature returns in round 2. On a stop, set the verdict to NEEDS_EXPERIMENT and list the experiment in GAP_LIST; do not open another revision round.
- A post-hoc diagnosis stays exploratory. It adds no product sentence and no learner claim. Submission, mail and release stay owner actions.

## Paper-research dual track (user direction, 2026-12-27)

- "실험이 곧 우리 지식이다": a paper-active lab never freezes experiments while writing. Writing and research run as two parallel tracks, and every paper revision round carries one follow-up experiment (or one declared scope reduction). Read docs/reference/PAPER_RESEARCH_DUAL_TRACK.md before the next paper pass.
- Every adversarial review tackle (single-sample, missing control, aliased window, scope gap, citation recency or bias) closes either as a preregistered follow-up experiment ticket (EXP-NEXT) with data, endpoint, stopping rule and falsification conditions, or as an explicit scope downgrade in the response table. Prose alone never closes a tackle.
- Each round emits, in order: review tackle -> sealed preregistered experiment (SHA-256 recorded before the first count) -> measured result with raw receipts -> revision vN to vN+1 with verify_numbers.py exit 0, paper_gate.py 0 errors, slop_gate.py 0 errors and citation_recency_gate.py recorded.
- A refuted hypothesis, a failed threshold check or an unexpected range stays in the paper, the ledger and the receipt; never retune a threshold or definition after seeing the result. Same-sample reanalysis is exploratory (post-hoc) and is not a confirmation.
- When an experiment cannot run here (missing engine, compiler, corpus or people), record what is missing, do not imitate its output, and run a sealed non-engine follow-up experiment on the stored evidence instead. A sealed preregistration is never edited after its hash is recorded.
- Before submission run the local citation recency and bias gate (citation_recency_gate.py, or paper_gate.py --citation-gate): reference count, median age, author concentration, self-citation, venue diversity and the counter-evidence tracker. Never upload an unpublished manuscript to a commercial AI detector or a paid service.
