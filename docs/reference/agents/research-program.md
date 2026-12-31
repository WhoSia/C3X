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
- Read [program targets](../../research/PROGRAM_TARGETS.md) with CURRENT_STATE. Treat target acceptance criteria as long-range goals, not claimed achievements. Select substantial research and product work against this portfolio; use the within-session loop, switch tracks when locally blocked, and preserve the original intent and evidence boundaries. Prioritize literature-derived algorithms and actual experiments over governance growth.

## Development loop
Discover -> Plan -> Execute -> Verify -> Iterate is the default, not an
occasional report. Reassess multiple directions using 0..1 LIRA/JEV-style
scores (clearly distinguish estimated priority from measured evidence).
Prefer meaningful small commits, SOLID, explicit contracts, regression
tests, and actual run receipts. No artificial version or iteration-number
inflation. Do not call unrun tests passed; preserve negative results.
Prefer actual development and research over routine micro-instrumentation.
Do not use GitHub Actions bots to write commits; CI is read-only verification.
