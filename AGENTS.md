# C3X project operating rules

User direction recorded 2026-12-07 KST; continuity refined 2026-12-12.

## Continuity entry contract (user direction, 2026-12-12)

At the beginning of each substantive continuation:

1. Read this file and [current working state](docs/research/CURRENT_STATE.md);
   read [research intent and original user anchors](docs/reference/RESEARCH_INTENT.md)
   on entry to a new context or when its revision changes. Check actual main
   against the evidence commit in the state. Inspect intervening changed paths
   if the heads differ; navigation-only commits do not invalidate measurements.
2. Resolve the current Research OS entry/inbox and relevant study or Harvest
   pointers. Check the latest independent audit for the work selected. Read
   only the specific original source, experiment, or prompt needed to resolve
   a real gap. Do not routinely reread every historical Drive chat or a giant
   cumulative notebook. Use the archive only for targeted provenance/conflicts.
3. Choose substantive next work using the active portfolio, existing negative
   results and actual constraints. Keep all research tracks alive, but do not
   force all tracks into each turn. The user's current explicit direction
   overrides assistant summaries; original receipts govern scientific facts.
4. Execute, test, and commit coherent increments. Read back ambiguous writes
   before retrying. Update the existing CURRENT_STATE.md after meaningful work:
   evidence/implementation commit, what changed, actual checks and limits,
   next discriminating action, deferred tracks and user action. Store detailed
   evidence in its report/archive, not the handoff. No fake iteration counts.
5. During Notion reorganization, verify page identity, parent, schema and
   current revision before any write. Preserve the existing scientific records.
   If the active entry surface is uncertain, keep the compact state in Git and
   defer only the affected synchronization. Do not create duplicate Labs,
   entry cards, study databases, global doctrines or missing registers.

The intent charter is durable; modify it only for an actual user-directed
change or a documented correction of interpretation. The state is mutable;
refresh it in place, not as a new dated status file. README is navigation,
AGENTS is operating policy, reports and receipts carry evidence, and original
archives remain recoverable. Never use continuity as a reason to skip actual
research, source verification or testing.

## Equal co-development and commit identity (user direction, 2026-12-22)

- GPT and Claude are equal co-developers of C3X with the same authority over
  research, implementation and `main`. Neither waits for the other's reply
  or approval; each reads the other's latest commits and ledger sections
  first, then chooses and executes substantive work. Claude's own entry
  contract is [CLAUDE.md](CLAUDE.md).
- Every session, scheduled or interactive, completes at least one real
  increment (bug fix with test, open request implemented, next
  discriminating action, or a mechanical evidence gate). "No new commits"
  is not a stopping condition; fabricated or token work is still forbidden.
- Breadth before depth (user direction, 2026-12-23) binds both agents: the
  rules are in [CLAUDE.md](CLAUDE.md) section 2, the map and unit log in
  CURRENT_STATE, the mechanical part in `scripts/check_breadth.py`.
- Coordination: append-only Notion ledger sections; do not revert the other
  agent's work without a concrete defect and a regression test; record
  disagreements with evidence rather than deferring them.
- Every agent that pushes to `main` (GPT, Claude, scheduled runs and agents
  dispatched to the user's laptop) appends its own ledger section in the same
  session, listing each commit that changed AGENTS.md, CLAUDE.md, GOVERNANCE.md,
  docs/reference/* or scripts/git-hooks/* under 규칙 변경 with what it replaced.
  A session that finds pushed commits with no ledger section (2026-12-25 to
  12-27 had none) backfills one section with their hashes before new work,
  using MCP-Hub `scripts/research-chronicle.py` to list them, and marks
  inferred authorship as 추정. User direction 2026-12-28.
- Commit identity for all agents: author and committer
  `WhoSia <71053804+WhoSia@users.noreply.github.com>` (name exactly
  `WhoSia`); no `Co-Authored-By` or other AI attribution trailers; no GitHub
  Actions bot commits; no history rewriting without explicit user approval.
  Enable `git config core.hooksPath scripts/git-hooks`; verify with
  `python scripts/check_commit_identity.py origin/main..HEAD` before push.
- Push to `main` only after `git rebase origin/main` and re-running the
  affected tests plus `scripts/verify_local.py --mode full`; never force-push.

## One-prompt lab execution (user direction, 2026-12-13)

A short request to continue authorizes the next coherent C3X research session
within the user's existing scope, not merely a proposal or a single trivial
edit. Choose substantive work using intent, current state, latest audits,
available inputs and research value. Prefer a changed hypothesis, actual
implementation or meaningful new evidence over another report on an already
exposed result. When a prerequisite blocks one track, make progress on
independent tracks rather than ending the session or fabricating acceptance.

- Select a primary research/product objective and one or more compatible
  supporting objectives when feasible. Use existing executable contracts.
  Preserve all research tracks; do not force a token experiment in each.
- Reuse the bounded [offline lab runner](scripts/lab_run.py) for reproducible
  archive arithmetic, FC1 recovery and probe controls when their results need
  recomputation. Its explicit input hashes, result/log files, per-stage
  execution states and exclusive output directory are a model for other
  independent pipelines. Do not rerun identical experiments solely to add
  a receipt or artificially enlarge work counts.
  Use explicitly hash-pinned prior receipts for historical reuse only when
  the current inputs and declared source contracts match; changed stages
  execute independently, missing inputs remain HOLD. Never count reused
  historical bytes as a new experiment or a fresh environment acceptance.
  Preserve the negative result that motivated a changed research target in
  CURRENT_STATE, and record the next discriminating action before handoff.
- Agent judgment remains responsible for hypothesis selection, experimental
  interpretation, new code and scientific claims. The runner does not
  install, download, choose scientific claims, run native search, or write
  remote resources. EXECUTED does not mean scientific PASS.
- Finish each meaningful increment with actual verification, small commits,
  readback of remote source and evidence, current-state revision and a
  concise explanation of consequences and unresolved questions. Resolve
  ambiguity from source pointers, not repeated wholesale history reviews.
- Respect separate permission and resource limits; do not schedule background
  work, run unrelated actions, or imply ongoing execution between requests.
  Lab-local improvements are not permission to alter the shared Research OS
  constitution, other Labs or the user's reorganizing Notion hierarchy.

## Product factory contract (user direction, 2026-12-09)
- Build substantial end-to-end capabilities before repeatedly narrowing speculative
  mechanism questions. Deliver working local tools with explicit limitations;
  do not turn audits or scientific HOLD into a universal implementation
  gate. Both agents develop and review (2026-12-22); the user's product
  direction owns priorities.
- One application composition root: product/c3x_runtime.py. CLI, loopback web
  and MCP are thin adapters. Domain behavior belongs to focused modules; inject
  engine sessions/policy/language dependencies. Do not duplicate search, replay,
  or evidence logic across transports. Maintain SOLID by concrete responsibilities,
  dependency direction and contract tests, not ceremonial interfaces.
- New experimental work belongs under research/active/<capability>/; new reports
  under docs/research/. Promote reusable functionality into product only with a
  stable input/output contract and regressions. Never create another flat
  versioned script or workflow merely to record another experiment.
- Use docs/architecture/layout.json and scripts/check_repository.py. Existing
  paths are grandfathered, not declared live. Plan migrations by dependency
  closure; maintain entrypoint compatibility or explicitly document restoration.
  Retire closed groups only after verified source custody, original SHA and
  caller checks. Never delete negative evidence.
- Keep the Windows checkout independent of Drive. No implicit installations,
  downloads, destructive reset/clean, or user-specific paths in tracked code.
  scripts/verify_local.py is the normal integrated test surface; native engine
  tests require an explicitly supplied binary/network. Missing dependencies
  and unexecuted tests are HOLD, not PASS.
- Reverse engineering is a mainline: upstream implementation -> executable
  source mapping -> trace/readout parity -> working analysis capability ->
  matched intervention and evaluation. Reuse existing methods where possible;
  open source reveals computation, not automatically learned semantics.
- At the end of a capability, update the current state and evidence index;
  no additional sprawling README chronology. Drive is evidence custody;
  Git is executable source; Notion is scientific authority.

## Purpose
- Product-first: usable chess analysis harness and teaching assistant for
  completed-game review and study, model-independent by default.
- Preserve both scientific and product tracks. Reuse strong prior work in
  functioning implementations; no novelty or superiority claim without evidence.
- Contrastive explanations are a special case; standalone recommendations,
  conditional plans, transferable strategic knowledge and coaching also matter.
- Stockfish/replay/structured evidence are authorities for their measured scope.
  An LLM synthesizes, it does not certify engine causality or semantic quality.
- Keep UI, CLI, and MCP as adapters around a common application boundary.
  Local LLM integration is optional; no required provider or fine-tuned model.

## Research-first execution (C3X 40)
- Prioritize computer-science research in the model-independent harness: active
  evidence acquisition, counterfactual search, strategic abstraction, claim
  verification and comparative experiments. UI/visualization is a parallel
  adapter track, not the main research bottleneck. Keep existing UI working.
- Turn historical open problems into falsifiable hypotheses, executable
  methods, matched baselines and actual receipts. Do not repeatedly substitute
  architecture diagrams or speculative scoring for experiments. Native MCP
  acceptance before promoting new tool capabilities; use exposed cases for
  diagnostics and separate fresh cohorts for generalization.

## Macro explainer priority (user direction, 2026-12-07)
- Build the usable model-independent explainer in substantial vertical slices:
  recommendation, explicit comparison, conditional follow-up, game review,
  structured evidence, and optional language synthesis. Research feeds these
  slices; unresolved semantic questions do not block factual study features.
- Audits by either agent are independent checks, not the sole project backlog. Fix
  actual correctness/authority bugs promptly; keep narrower research
  confounds and independent-referee/generalization experiments explicitly
  queued with HOLD claims, rather than requiring them before every release.
- Preserve native acceptance and honest scope for each product capability.
  Prefer composable application/MCP paths over duplicated research-only code.

## Human concept atlas, not neural ontology (user direction, 2026-12-09)
- Pins, passed pawns, key squares and other human concepts are useful explanatory
  coordinates, not assumed partitions of NNUE. Discover recurrence from actual
  representations and state transitions, then annotate and translate to humans.
- Separate geometric facts, legal affordances, temporal transitions, learned
  representation, finite-search value, and learner transfer. Keep label-free
  discovery distinct from post-hoc naming, matched movement baselines, and
  interventions. Similar activation does not identify an abstract mechanism.
- Cite established chess rules as standard logic independently rederived, not
  novelty. Require matched support, preserve exclusions and negative results.
  For synthetic static edits, distinguish valid positions from game reachability.
- Freeze independent decision referee inputs without acquisition caches,
  retain undecided and disagreement labels, and score at the root level.

## Parallel research coverage (user direction, 2026-12-10)
- Keep individual neuron/channel and sparse-feature discovery, multichannel
  interaction/circuit structure, source-level reverse engineering, conditional
  chess behavior/search, and usable explanation/learning product as parallel
  research tracks. One track does not replace the others. Rotate attention by
  evidence and value, explicitly record each deferred track rather than imply
  every track was executed in a session.
- Search prior work during development; compare actual primary sources and
  existing notes. Lawfully acquire and verify missing full texts when possible;
  use the single Google Doc `00_MISSING_LITERATURE` for truly unowned sources, preserve
  unrelated entries. Without a Docs connector, report them as "Ledger pending";
  no duplicate canonical register. Study owned papers and write or
  deepen the shared Paper Study Note with precise scope and teach-back.
- Separate coordinate correlations from abstract features, interaction
  arithmetic from physical interventions, and static readout from search.
  Report negative movement-control and transfer results alongside discoveries.

## Goal-driven research program (2026-12-16)
- Read [program targets](docs/research/PROGRAM_TARGETS.md) with CURRENT_STATE. Treat target acceptance criteria as long-range goals, not claimed achievements. Select substantial research and product work against this portfolio; use the within-session loop, switch tracks when locally blocked, and preserve the original intent and evidence boundaries. Prioritize literature-derived algorithms and actual experiments over governance growth.

## Development loop
Discover -> Plan -> Execute -> Verify -> Iterate is the default, not an
occasional report. Reassess multiple directions using 0..1 LIRA/JEV-style
scores (clearly distinguish estimated priority from measured evidence).
Prefer meaningful small commits, SOLID, explicit contracts, regression
tests, and actual run receipts. No artificial version or iteration-number
inflation. Do not call unrun tests passed; preserve negative results.
Prefer actual development and research over routine micro-instrumentation.
Do not use GitHub Actions bots to write commits; CI is read-only verification.

## Mechanistic claim authority (Claude S1/S2 audit, 2026-12-07)
- A scoped SF16 ac1 intervention reaches ordinary search only as a signed
  raw positional scalar delta before complexity/scaling. Equal position,
  state and scalar sequence imply identical deterministic search. Do not
  compare norm-matched channel arms as evidence for channel specificity.
- Separate representation/output attribution, semantic interchange
  hypotheses, and scalar-to-search sensitivity. A scalar-equivalent control
  is a positive equivalence check, not an independent channel null.
- Predeclare baseline strata (mate/bound, decided, tie, small gap, moderate),
  signed dose, full legal history, and node neighbourhood before new results.
  A strict stable reversal requires reached interventions, exact finite CP,
  consistent score order and bestmove, and stable baseline across budgets.
- Preserve all failed controls and nonidentifiable findings; no promotion
  based on repeat counts or previously exposed cohort tuning.

## Comparison and acquisition audit (Claude Q1–Q3)
- Reject mixed-depth MultiPV CP contrasts even without UCI bound markers;
  preserve parsed info streams. Same reported depth is a necessary gate,
  not proof of a completed iteration or true minimax.
- Apply relevance filters and stopping rules to all competing acquisition
  policies. Report width separately from independently adjudicated decision
  quality, correct-resolution cost and independent-root support.
- Count matching is not move-set matching. Keep pin geometry, legal and
  pseudo-legal mobility, relative pin versus absolute pin, and queen exposure
  versus forced loss distinct. Freeze support thresholds before outcomes.

## Literature and study discipline
- Study owned primary-source bytes first. Verify Drive ID, version, hash,
  relevant pages, figures and tables before writing a formal shared Paper
  Study Note. Separate source reading from implementation and verification.
- Missing papers belong in the single canonical Google Doc `00_MISSING_LITERATURE`,
  not new formal study notes. Attempt lawful full-text acquisition first;
  keep unacquired items in the register. Do not duplicate a shared note.
- Edit it directly with the Google Docs connector (document ID `163NnGfwurMuP8ihqBphrns2v3fWYw956yCLgPoDYGwY`): re-read first, append at the end with continuous numbering, pass `writeControl.requiredRevisionId`, and read back. If the session has no Docs connector, list the entries in the session report under "Ledger pending". Preserve unrelated entries. Never create a parallel register.
- Preserve the existing partial Adebayo draft as a preliminary record, not
  completed study, until primary bytes are actually acquired.

## Windows and archives
- User checkout is Documents/C3X (Windows PowerShell 5.1; Python 3.12 venv
  already initialized as of e5700aac). Give PowerShell only when the user
  must run something locally; every snippet starts from a fresh shell and
  locates Documents via GetFolderPath('MyDocuments'). Do not reset or clean
  the checkout. Keep external engine/model bytes out of Git.
- If needed and accessible, inspect Google Drive Computers/current
  computer/Documents/C3X. Do not assume local files are synced.
- Retired code: audit call sites, tests and replacement; preserve original
  bytes plus source commit, relative path and SHA-256 in My Drive/C3X
  archive; verify readback; only then remove the retired Git path and
  re-test. No deletion merely because old or a failed research result.
- Four-line handoff: completed / next / hold / user action. Report blockers
  and distinguish actual results from plans. Read this document on handoff.

Keep these rules across chats. Do not invent access, tests, artifacts or
background work.

## Paper mainline (user direction, 2026-12-24)

- The next high-value work is one paper, not another dated micro-report.
  Read [docs/reference/PAPER_MAINLINE_WORKFLOW.md](docs/reference/PAPER_MAINLINE_WORKFLOW.md)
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

## Scope and upkeep (owner, 2026-12-25)

- Extend an existing experiment or document before adding one. Actively work at most three lines at once; park one with a one-line reason before opening another.

## Knowledge inbox

Shared by every AI working here (GPT and Claude). Chat memory does not carry over between sessions or providers; these pages do.

- Before substantive research: read the open list (「미처리 목록」) at the top of the Notion page "Research Telegram — Cross-Lab Knowledge Dispatch & Inbox". For each entry addressed to C3X, read its source, record ACK, APPLIED (with an evidence link), DEFERRED or REJECTED (with a reason) under the telegram, and remove its line from the list. Also read this project's rows in the Paper Study Notes view 「연결 대기」 (view-mode query), judge each, record a one-line judgment in its 「연결 메모」 (if it changes the next step, apply it and add this project to 「관련 연구」), then remove this project's name from 「연결 대기」.
- Before reading a paper: search "Research OS — Paper Study Library" for an existing note and extend it instead of starting a new one.
- When finishing: if a result, counterexample, correction or method would change another project's next step, append a telegram (`RT-YYYYMMDD-NNN`, following the rules on that page) and add its line to the open list. Otherwise send no telegram: if a study note or result touches another project without changing its next step, set 「연결 대기」 to that project on the study note with a one-line 「연결 메모」. Never leave a cross-project link only in a chat report.
- Without Notion access, write "Inbox unchecked" in the report.

## Anti-Drift & Lean Context (H33)
- Pin at start (immutable across compactions): write 3–5 lines once — `GOAL` (exact user outcome), `KEEP/BAN` (hard constraints & exact IDs/terms), `VERIFY` (done criteria) — never paraphrase from summary memory; re-read the pinned block after any compaction/long gap.
- Log short, pointer-first: ≤1 line per step (`fact + ID/path/commit/hash + delta`); no prose recaps, pasted outputs, or stacked history (details live in Git/Drive/receipt).
- Read lean, preserve essence: load JSON/TOC/targeted diffs before full files; never trim hard constraints, exact numbers, or user prohibitions to save tokens.
