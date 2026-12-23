# Windows local workbench

C3X runs in the existing Documents/C3X Git checkout. It does not need the Drive data room, a web API, cloud credentials, or a running MCP server.

Open a new PowerShell (5.1 or later). For an existing checkout and venv:

```powershell
Set-Location -LiteralPath (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'C3X')
git status --short --branch
& .\.venv\Scripts\python.exe scripts\verify_local.py --mode smoke
```

If local changes exist, review them before updating; do not reset, clean, or overwrite. For a clean checkout on main, `git pull --ff-only` updates it. Do not reinstall dependencies on every run.

Smoke checks the layout, CLI and archived evidence fixture tests, and rule-only actual starting-position legal moves. Full adds the existing product Python and JavaScript regressions:

```powershell
& .\.venv\Scripts\python.exe scripts\verify_local.py --mode full
```

Native checks require an explicit existing compatible binary, no auto-download:

```powershell
& .\.venv\Scripts\python.exe scripts\verify_local.py --mode native --stockfish 'C:\path\to\stockfish.exe'
```

Replace the example path. Add `--evaluation-mode nnue --nnue-file PATH` for NNUE. The binary is not automatically source-certified. Native probe checks an actual engine response, not learner or scientific quality. Missing prerequisites fail explicitly. The check does not alter Git history or install packages.

If the venv is missing, from this checkout run `py -3.12 -m venv .venv` then `& .\.venv\Scripts\python.exe -m pip install chess==1.11.2`. Full tests may need `numpy`, `huggingface-hub`, Node.js and optional MCP SDK; install only as needed. Native engine and network remain user-supplied.

## Direct CLI

```powershell
$Fen = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
& .\.venv\Scripts\python.exe product\c3x_cli.py legal --fen $Fen
& .\.venv\Scripts\python.exe product\c3x_cli.py --help
```

Global flags (including --stockfish and --output) precede subcommands. Output files are new only; existing files are never overwritten. Use --history-file for known standard-start UCI history. Optional local browser and MCP are documented in the [assistant quickstart](../C3X_039_ASSISTANT_QUICKSTART_20261207.md) and [MCP contract](../C3X_AI_HARNESS.md). Offline study only.

Why is one candidate better than the other? `why` proposes the reply, the follow-up, a pawn break or castling from the two variations and names a move only if forbidding it closes at least half of the gap. If none does, it tries moves that come later in the two variations and two alternative replies together. About ten to thirty seconds per pair. It needs a Stockfish 16 built with `research/active/rule_state/build_castling_engine.py`; a stock engine is refused.

```powershell
& .\.venv\Scripts\python.exe product\c3x_cli.py --stockfish $CastlingEngine why --fen 'r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3' --candidate-a g8f6 --candidate-b f7f6
```

Does a comparison of two moves depend on a castling right? The same engine is needed. About a minute per position. Neither candidate may be a castling move.

```powershell
& .\.venv\Scripts\python.exe product\c3x_cli.py --stockfish $CastlingEngine castling --fen $Fen --candidate-a e2e4 --candidate-b d2d4
```

## Archived contrast evidence (no engine required)

The optional evidence command reads the exact pinned [contrast receipt ZIP](https://drive.google.com/file/d/1MN1OxZMDhs32y2Fcf8RuVwYvqBIFjr0F/view). Save it locally and pass its path explicitly; C3X neither downloads it nor executes its contents. The ZIP SHA-256 and embedded result SHA-256 must match the source catalog. No cloud API, Stockfish, or chess package is needed for this command.

```powershell
Set-Location -LiteralPath (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'C3X')
$Archive = 'C:\path\to\C3X-20261209-contrast-reason-82ed94c.zip'
& .\.venv\Scripts\python.exe product\c3x_cli.py evidence --archive $Archive --kind pawn-rook
& .\.venv\Scripts\python.exe product\c3x_cli.py evidence --archive $Archive --case e6d4c079
```

Use `--kind disagreement` for contradictory static-proxy/search directions, `--kind search-hold` for unavailable comparable search scores, or `--kind all` with `--offset` and `--limit`. A case prefix must uniquely identify one case. Output is structured JSON, optionally written with a global `--output` flag before the command. Archived scores are not new evaluations. Raw neural units are not centipawns; the viewer does not assert that a board fact caused an engine decision. Exact coalition results are available for 472 of the 576 archived cases by supplying both additional pinned receipts, [exact Shapley](https://drive.google.com/file/d/1FfyX7v5Dlh5H6QXMaxRPYtqtEo_8XzaY/view) and [order-two Shapley–Taylor](https://drive.google.com/file/d/1qryCMCQfHKidl-4Amr7GtSHiRVNFPTzd/view).

```powershell
& .\.venv\Scripts\python.exe product\c3x_cli.py evidence --archive $Archive --case e6d4c079 --exact-archive 'C:\path\to\exact.zip' --st-archive 'C:\path\to\wiring-st-stacks.zip'
```

The two optional flags must be supplied together with a unique case prefix. The viewer verifies all 472 joins and exact arithmetic identities, returns root-mover A-minus-B raw FC2 values as rational numbers, and preserves the separation of chess observations, neural arithmetic, and search evidence. Uncovered cases return HOLD_NO_FIXED_HEAD_RECEIPT. The extension requires no NumPy, engine, API, or research-code import. These are archived results, not new computation of attribution for arbitrary FENs.
