# Windows local workbench

C3X runs in the existing Documents/C3X Git checkout. It does not need the Drive data room, a web API, cloud credentials, or a running MCP server.

Open a new PowerShell (5.1 or later). For an existing checkout and venv:

```powershell
Set-Location -LiteralPath (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'C3X')
git status --short --branch
& .\.venv\Scripts\python.exe scripts\verify_local.py --mode smoke
```

If local changes exist, review them before updating; do not reset, clean, or overwrite. For a clean checkout on main, `git pull --ff-only` updates it. Do not reinstall dependencies on every run.

Smoke checks the layout, CLI fixture tests and rule-only actual starting-position legal moves. Full adds the existing product Python and JavaScript regressions:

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
