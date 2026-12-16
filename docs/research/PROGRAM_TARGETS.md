# C3X — Research program targets

Established 2026-12-16 following the user's explicit direction to set ambitious
goals, choose work autonomously within each requested session, learn from prior
research, and investigate good/bad bishops as one example. These are proposed
program targets, not achieved results or a release commitment. The original
intent charter remains authoritative; CURRENT_STATE is the operational snapshot.

## North star

Turn superhuman chess knowledge into reproducible machine-level discoveries,
conditional chess theory, and human-transferrable explanations through a
model-independent, local-first research and education harness. Neither a good
probe nor a beautiful explanation is sufficient on its own.

## Target capabilities and discriminating outcomes

| Capability | Target and measurable acceptance | First open discriminant |
|---|---|---|
| Exact computation | Bit-exact transform, PSQT, FC1/FC2 and final evaluation for every eligible pinned-engine archive row; independent native fixtures and explicit missing scopes | Recover exact SF16 net, compare full refresh and incremental updates |
| Mechanistic features | Screen at least 20 distinct hypotheses across at least 5 concept families, then obtain fresh family-held-out evidence for any promoted feature; report effect, uncertainty, intervention and matched controls | Bishop/pawn geometry versus representation and matched occupancy baseline; keep nulls |
| Circuits | Locate context-dependent interacting feature groups, explain raw readout contribution, and test matched interventions and search mediation separately | Compare observed nonlinear interactions with geometry and wiring-only nulls |
| Chess concepts | Build an extensible actor-resolved atlas covering at least 12 concepts, each with multiple mechanistic dimensions, counterexamples, temporal/legal tests and held-out evaluations | Bishop obstruction/activation, mobility, pawn-color structure; then pin, passed pawn, outpost |
| Search and planning | Connect exact source events to alternative and conditional plans; measure candidate-selection accuracy, calibration, uncertainty, nodes and evidence cost versus PV-only and uniform baselines | MultiPV same-width matrices, independent referee, skill handoff with explicit frontier mass |
| Human transfer | Compare explanation/teaching against engine PV, conventional commentary and no-explanation baselines with pre/post and unseen transfer tasks, by skill band, subject to ethical consent and appropriate study design | Offline Maia as behavior proxy, not a replacement for actual learner validation |
| Product | One local composition root, CLI/Web/MCP parity for supported contracts; completed-game recommendation, comparison, conditional plan and review; reproducible fixtures, explicit unknowns and no unsupported causal claims | Promote validated kernels through existing application seams |

Counts are planning breadth targets, never a substitute for evidence quality.
Do not force a positive result or invent a concept to meet a quota. A valid
negative result can close a hypothesis. Specify exact engine/model, corpus,
metrics and uncertainty before confirmatory studies. No ungrounded deadline.

## Goal-driven within-session loop

1. Resolve CURRENT_STATE and this target portfolio; select one high-value
   primary objective and compatible supporting objective. Estimate 0..1 priority
   from scientific leverage, product utility, feasibility and information gain;
   do not represent these estimates as measured success probabilities.
2. Reuse existing C3X code, negative results and literature. Read the specific
   primary sections that bear on the new question. Compare at least one viable
   alternative or null. Use MCP-Hub or specialized connectors only where their
   actual capabilities add evidence; public inputs only for public tools.
3. Execute a meaningful implementation or experiment, verify exact source,
   outcomes and boundary cases; iterate on a discovered flaw or discriminant
   rather than on routine status text. If resources block one track, switch to
   another independent target with executable inputs.
4. Commit coherent source/test increments and update CURRENT_STATE in place.
   Keep research geometry/measurement separate from neural estimation, search
   and natural-language synthesis. Prefer dependency injection at the existing
   boundary, small modules, no duplication or ceremonial SOLID abstractions.
5. Continue while there is a feasible substantial next action within the active
   request and tool/time budget. Stop with actual results, explicit HOLD and
   the next discriminating action. No background execution or autonomous future
   calls are implied.

## Current concept seed: bishops

A same-color own pawn count is not the same as actual ray obstruction,
mobility, legal freedom, strategic utility, or learned representation. SF16
classical evaluate.cpp lines 455-473 already separates same-color pawn count,
blocked center files, bishop placement relative to pawn chain, enemy pawn
x-rays and long diagonals. This is prior art and a useful baseline, not proof
that modern NNUE implements the same terms.

The new bishop_geometry module exposes actor-level geometric dimensions, not
a binary good/bad label. The next experiment must join candidate/history and
actual B/C activations with existing inspector.load and legal oracle, compare
matched bishop/position/pawn features versus activation probes with train-only
tuning, split families, and keep missing or cross-bucket cases explicit. Do
not assume probe decoding, output contribution, strategic value, and teaching
transfer are the same. Use fresh families for confirmation; B/C exposed.
