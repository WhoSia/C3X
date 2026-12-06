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

Results use `c3x-harness-evidence-v1` for analysis. Preserve engine provenance,
root-mover score perspective, recommendation vs forced score, candidate lines,
sampled/legal reply counts, material changes and geometric attack witnesses.
Frames and local LLM drafts are deliberately excluded. Evidence is not a proof
of engine causal mechanisms, strategy intent or human learning.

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
starts a real stdio subprocess, negotiates a session, lists tools and calls
both tools with success and invalid-input checks. This does not validate
real Stockfish on MCP or any particular AI host. Native engine/MCP acceptance,
host tool-use quality, latency, and explanation/learner outcomes are separate
gates. Use for offline analysis, not active competitive games.

## Next research

Question-conditioned evidence selection; targeted counterfactual reply
queries under a shared search budget; stable evidence IDs and claim grounding;
compare PV-only, structured single-call, and recursive synthesis under matched
engine and model budgets. Keep Maia optional and compare against engine-only
baselines. Preserve the research and product tracks and follow AGENTS.md.
