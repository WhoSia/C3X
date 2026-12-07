# C3X — model-independent AI harness

The host AI supplies conversational reasoning; C3X supplies local Stockfish
search, optional human-move policy, legally replayed variations, structured
observations, and explicit uncertainty. No fine-tuned language model or API key
is required. The existing local browser remains supported.

## Entry points

| Adapter | Role |
| --- | --- |
| `product/c3x_local_web.py` | Existing browser and local HTTP |
| `product/c3x_harness.py` | Compact evidence contract around the application port |
| `product/c3x_mcp.py` | Optional local stdio MCP tool server |
| `product/c3x_assistant_llm.py` | Optional local language synthesis for the browser |

MCP uses the official Python SDK v1 maintenance line (`mcp>=1.28,<2`).
See https://py.sdk.modelcontextprotocol.io/v1/ and
https://py.sdk.modelcontextprotocol.io/migration/. This is a compatibility choice,
not a claim that v1 is the newest SDK. The base browser does not need MCP.

## Tool contract

- `legal_moves(fen, history?)`: exact legal UCI/SAN moves, no engine search.
- `analyze_position(fen, history?, manual?, elo=1800, nodes=40000, question="")`:
  offline study or completed-game position; manual is a legal UCI alternative.
  Use 40000 or 120000 nodes per root search; total work is separately reported.
  Optional Maia profile requires configured model files.
- `probe_reply(fen, candidate, reply, history?, nodes=40000)`: validate both
  UCI moves before acquiring the engine and search only the specified reply
  from the position after the candidate. The returned score is reoriented
  to the original side to move (including mate signs and score bounds).
  The result is `c3x-reply-probe-v1`, with requested/reported nodes and one
  engine search; the requested node count is not a hard cap.

- `compare_moves(fen, candidate_a, candidate_b, history?, nodes=40000)`: two selected legal UCI candidates; same analysis core and equal requested node budgets, no all-root scout. CP difference requires comparable same-depth finite reports.
- `study_game(pgn, side="both", max_lessons=3)`: one declared completed standard-start PGN, up to 200 plies, side white/black/both, 1–6 lessons. 10k node scout and forced candidate checks, 40k detailed comparison. Retain exact history, separate scout and detailed comparison status, and index observed study themes. Next tool arguments are proposals, not executed searches.
- `study_plan(fen, candidate, history?)`: existing two-opponent-layer tree for one legal UCI candidate, top two opponent choices and one engine response per branch, at most four leaves/nine depth-8 searches. No hard node or time cap. Reports legal coverage at visited nodes and observed common-horizon effects.

Results use `c3x-harness-evidence-v1` for analysis. Preserve engine provenance,
root-mover score perspective, recommendation vs forced score, candidate lines,
sampled/legal reply counts, material changes and geometric attack witnesses.
Frames and local LLM drafts are deliberately excluded. The harness calls the
application's evidence-only method, without language synthesis even when a
local language model is configured for the browser. Evidence is not a proof
of engine causal mechanisms, strategy intent or human learning.

Candidate records and probe reports carry `sha256:` evidence identifiers
computed over canonical JSON and study context. They identify the actual
content, not just the move: changed provenance, position, history or evidence
can produce a new ID. They do not provide persistent retrieval or independent
validation. `history_supplied` distinguishes unknown history from an explicitly
supplied standard-start history; do not pass an empty history to a non-starting
FEN when prior moves are unknown. A probe uses null history when not supplied.

A host can first call `analyze_position`, inspect sampled continuations and
then use `probe_reply` when a particular legal reply is missing. This is an
explicit targeted exploration primitive, not yet an automatic search policy or
cross-call session budget. Scores from independent constrained and unconstrained
searches need not match.

## Opt-in research tools

Add `--research` to the stdio server arguments to expose two additional tools.
The default six-tool contract is available without the research flag.

- `adaptive_reply(fen, candidate, reply, history?)`: 40k forced search,
  then 40k post-pair search only if the path is short and nonterminal. The
  selected receipt preserves its search-root score and mate-distance origin;
  all attempts remain available. Maximum requested 80k nodes per call.
- `compare_policies(fen, candidate_a, candidate_b, history?, elo=1800)`:
  two explicit, distinct, legal nonterminal candidates; independent engine
  top-two and optional human-policy top-two response menus. Adaptive searches,
  eight-ply directional effects, full legal uniform and human-model mass
  bounds, synthetic engine rank conditional policy, and policy sensitivity.
  Maximum four sampled replies per candidate and 720k requested nodes per
  call (two 40k screens plus eight possible 80k probes). With no human model
  the menu and actual requested work can be smaller.

Unknown and short continuations remain unresolved probability mass. Only
one selected PV per reply; model probabilities are not measured human
frequencies. The bounds are algebraic for the finite observation model,
not confidence intervals, game-theoretic bounds, or causal explanations.
Terminal candidate positions are rejected for this particular contrast tool.
No cross-call budget, persistent evidence retrieval, or arbitrary file access.

Native opt-in acceptance with pinned Stockfish16 NNUE and Maia3-5M CPU:
[CI 47705993115](https://github.com/WhoSia/C3X/actions/runs/47705993115)
passed default and opt-in discovery, invalid request rejection, three adaptive
probes, two candidate-pair contrasts, legal SAN/UCI replay and recomputed
mass intervals. 27 calls, 1,080,830 reported nodes. No particular external
AI host or Windows runtime tested. Research-only, not default promotion.

## Local integration

For a desktop MCP host supporting stdio, configure its command as the absolute
path to the C3X venv Python, with arguments containing the absolute path to
`product/c3x_mcp.py`, `--stockfish`, and an actual compatible local binary path.
For pinned NNUE mode also supply `--evaluation-mode nnue --nnue-file` and the
compatible network file. Install `product/requirements-mcp.txt` in the venv
only when using this adapter. See the existing Windows Quickstart for checkout
and Python setup. No server port, tunneling, hosted account integration or
arbitrary file/network tool is supplied by this adapter.

Host-specific settings differ; do not assume a cloud-hosted AI can launch local
stdio. The user need not install or configure MCP during development until
local end-to-end testing is necessary.

## Verification gates

Domain tests use an explicit fixture engine. The optional SDK regression
starts a real stdio subprocess, negotiates a session, lists tools and tests analysis, comparison, probe and invalid-input contracts. The fixture regression alone does not validate real Stockfish.
Native Stockfish16 NNUE over MCP is verified on exposed positions and completed-game study;
see [native diagnostic and conditional-plan robustness results](C3X_NATIVE_MCP_PLAN_ROBUSTNESS_20261207.md).
Host tool-use quality, Windows runtime, latency across environments, and
explanation/learner outcomes are separate gates. Use for offline analysis, not active competitive games.

## Next research

Further automatic question-conditioned evidence selection; shared cross-call search
budgets; persistent evidence lookup and claim grounding;
compare PV-only, structured single-call, and recursive synthesis under matched
engine and model budgets. Keep Maia optional and compare against engine-only
baselines. Preserve the research and product tracks and follow AGENTS.md.
