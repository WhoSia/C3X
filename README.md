# C3X — Counterfactual Contrastive Chess eXplanation

**Local-first chess analysis and reverse-engineering workbench.** Development line 0.39; scientific and learner claims remain independently gated.

C3X makes engine decisions inspectable through legal replay, conditional analysis, structured evidence, and optional language synthesis. It is a completed-game and offline study tool, not live-game assistance. Stockfish is the engine of record; no paid API, cloud model, or MCP host is required.

## Start here

| Goal | Entry point |
| --- | --- |
| Local Windows setup and integrated checks | [Windows runbook](docs/user/WINDOWS.md) |
| Direct CLI | `python product/c3x_cli.py --help` |
| Browser (optional, loopback only) | `python product/c3x_local_web.py --stockfish PATH` |
| AI host (optional) | [MCP / harness contract](docs/C3X_AI_HARNESS.md) |
| Resume research | [Current working state](docs/research/CURRENT_STATE.md) · [Research intent](docs/reference/RESEARCH_INTENT.md) |
| Development and architecture | [Architecture](docs/architecture/ARCHITECTURE.md) · [AGENTS](AGENTS.md) |
| Research and historical evidence | [Research index](docs/RESEARCH_INDEX.md) |

Base dependency: Python 3.12 and `chess==1.11.2`. Engine-dependent operations additionally need an existing compatible local Stockfish binary. Pinned scientific source: Stockfish 16, commit `68e1e9b3811e16cad014b590d7443b9063b3eb52`; NNUE mode requires its pinned network. Classical mode is supported. Optional Maia, Ollama and MCP dependencies are separate.

```sh
python product/c3x_cli.py legal --fen "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
python scripts/verify_local.py --mode smoke
```

## One application, several adapters

CLI, loopback web and MCP use the same application composition and engine-session boundary. The CLI exposes legal moves, analysis, comparisons, reply probes, conditional plans and completed-game study. No server must be running for CLI use. Browser and language synthesis remain optional. Engine evidence and generated explanation are separate.

## Repository navigation

| Area | Ownership |
| --- | --- |
| `product/` | Application, domain operations, engine adapters and user-facing transports; existing colocated regression tests |
| `research/active/` | New experiments, reusable research pipelines, explicit inputs and results contracts |
| `research/replay/` | Explicitly classified historical replay material when migration is verified |
| `scripts/` | Local operational entry points and repository checks |
| `docs/architecture/`, `docs/user/`, `docs/research/`, `docs/reference/` | Current architecture, instructions, research and source maps |
| `harness/`, `tools/`, other historical trees | Legacy/reusable donor code, pending dependency-aware migration; no new experimental files |
| `patches/`, `upstream/` | Version-pinned source overlays and upstream identities |
| `evidence/`, `frozen/`, `receipts/` | Small immutable provenance and frozen records |

The placement checker prevents growth in legacy paths and proliferation of workflow files. Existing historical paths are not automatically dead. See [custody](docs/CUSTODY.md) and [governance](GOVERNANCE.md).

## Product and reverse engineering

Build cohesive working capabilities first, with correctness tests and explicit limits. Research then tests mechanisms, transfer and strategic value. Unknown semantics do not block a working factual tool. Human concepts are explanatory coordinates, not assumed NNUE components. Study actual upstream source, weights, activations, search state and counterfactuals; keep implementation behavior distinct from causal and educational claims.

[Canonical research notebook](https://app.notion.com/p/3c4ef561cf92817ab76bcab15e7d1faf) · [Independent review](https://app.notion.com/p/425ef561cf928191be10d1f82d7e322a) · [Drive data room](https://drive.google.com/drive/folders/1eWHPdlKM1Jlesec7Iu87LlHbuNER0b95).

[Pre-reorganization README and research history](https://github.com/WhoSia/C3X/blob/b6a43cd1522d56d9ee3326ff466a669d8b3ad22e/README.md). Old reports retain their original scientific authority. No bot-authored commits, destructive checkout reset, or large binary dumping.
