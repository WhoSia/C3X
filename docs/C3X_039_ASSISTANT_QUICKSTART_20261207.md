# C3X 0.39 — Stockfish Assistant
2026-12-07 KST. Product-first user direction: build a usable companion, import strong prior methods into working code, then improve completeness and science. Do not remove historical results or redefine a successful search as a validated explanation.

## Windows first-time checkout (PowerShell)

Run only when local work is needed. From a new PowerShell window, with Git and Python 3.12 already installed:

```powershell
$Documents = [Environment]::GetFolderPath('MyDocuments')
Set-Location -LiteralPath $Documents
$Root = Join-Path $Documents 'C3X'
if (-not (Test-Path -LiteralPath $Root)) {
    git clone https://github.com/WhoSia/C3X.git $Root
    if ($LASTEXITCODE -ne 0) { throw 'Clone failed' }
} elseif (-not (Test-Path -LiteralPath (Join-Path $Root '.git'))) {
    throw 'C3X exists but is not a Git checkout; do not overwrite it.'
}
Set-Location -LiteralPath $Root
py -3.12 -m venv .venv
if ($LASTEXITCODE -ne 0) { throw 'Virtual environment creation failed' }
& .\.venv\Scripts\python.exe -m pip install chess==1.11.2
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
git status --short --branch
git rev-parse HEAD
```

The base setup does not download Stockfish or any optional Maia/LLM model. Use the venv Python executable directly; no PowerShell execution-policy changes or venv activation are necessary. A private repository requires the user's normal Git authentication. For subsequent commands, start by setting the same Documents/C3X path. Do not reset, clean or overwrite a user's local checkout.

## Run locally
Python 3.12 recommended. From repository root:
```sh
python -m pip install chess==1.11.2
python product/c3x_local_web.py --stockfish /path/to/stockfish16 --evaluation-mode nnue --nnue-file /path/to/nn-5af11540bbfe.nnue
```
Open http://127.0.0.1:8765/assistant in a browser. Windows paths should be quoted. Stockfish16 and its exact NNUE are external dependencies, not bundled. Classical SF16 also works by omitting the evaluation and network flags. Existing server is loopback-only. No live integration, background screen capture, or automatic external game connection.

Optional Maia-3:
```sh
python -m pip install numpy huggingface-hub
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.8.0
git clone https://github.com/CSSLab/maia3.git
git -C maia3 checkout --detach 1e13597c42d4858b7cfd7cfdae01e297263364b2
python -m pip install ./maia3 --no-deps
python -c "from huggingface_hub import hf_hub_download; import shutil; shutil.copyfile(hf_hub_download(repo_id='UofTCSSLab/Maia3-5M',filename='maia3-5m.pt',revision='b6559de2398d7140b985f28fd2c19fb5e47ddabe'),'maia3-5m.pt')"
```
Add `--maia-checkpoint maia3-5m.pt` to server command. SHA-256 verified on load. Optional local Ollama: start your separately installed model server, then add `--ollama-model YOUR_INSTALLED_MODEL`; default loopback port11434. This adapter is implemented but actual LLM quality/inference is not yet verified; default Korean deterministic evidence works without it. Questions are used by the model or exported prompt; without it the default report is not an arbitrary-language question-answering system.

## Implemented product
- Dedicated FEN/completed PGN assistant, optional manual UCI candidate, question, skill band, search budget. PGN mainline history retained.
- Native unrestricted recommendation, MultiPV engine candidates, optional full legal Maia3-5M policy, union and per-candidate forced evaluation. Explicit PV-first-reply rescue from omissions. Separate node budgets and horizons; partial UCI evidence tree, NOT original Lc0 MCTS tree.
- Korean summary, candidate cards, per-reply SAN and replay, event evidence, delayed material differences, shared follow-up with attacked target at different observed times. Separate conditional facts from unmeasured replies. Root and forced-search evaluations can differ.
- Optional single-call local natural-language synthesis, explicit unverified draft and fallback. Prompt export, JSON export, no extra search on replay. Not a full implementation of TRACE-Chess recursive generator or claim-level natural language verifier.
- Prior art: Choudhury et al. arXiv:2611.36459v1 §§3.3–3.5,4.1; original Drive PDF 1DN_iJL7zBa-6xE-FPpo-pFyuTXTq83zM reopened. [Study note](https://app.notion.com/p/42eef561cf92818eac53c944c3b2ddcd). Existing C3X R86 Maia and R88 conditional plan, R87 timeline reused. No novelty or superiority claim.

## Initial actual native acceptance
CI [47686747694](https://github.com/WhoSia/C3X/actions/runs/47686747694), head b32b349c: 169 Python,18 JS tests; actual original SF16 NNUE and pinned Maia CPU + real Chromium. Two positions (FEN b5 and completed Morphy PGN ply21), 17 engine calls, 540320 reported node sum, six candidates, PV first reply present for all candidates, two analysis POSTs, no extra on replay, zero JS errors, JSON export and 20-ply PGN history preserved. Artifact 16003755979 ZIP SHA 74074a001b472e7ebeadd180c65e4b776d6cd3eacab90c334c6944a71c1c02cf. Model synthesis not exercised by this native test.
First b5 result missed shared later b4 despite all three reply paths containing it. Follow-up code addresses that gap and normalizes check suffix when same UCI has different SAN across branches; separate native re-test CI47686970085. No semantic perfection or user-study claim.

## Final native re-test
CI [47686970085](https://github.com/WhoSia/C3X/actions/runs/47686970085) SUCCESS at 706f9880. Same native fixture and 169 Python / 18 JS tests PASS; 17 searches, 540320 reported nodes, 6 candidate entries, 2 analysis POSTs, zero JS errors, no replay POSTs. Actual ...b5 explanation now identifies ...b4 attacking c3 knight after all three sampled first replies: h3/Qe1 at ply7, f3 at ply5; next knight movement in 3/3. O-O-O shared UCI now reported without claiming every branch gives check. Artifact16003263599, ZIP SHA256 22a535dcb59a7f46e4f118522dfdf146574a889f2b0a53dba942ea3b7356161a; local readback SHA/CRC exact, two screenshots, receipt, exported analysis. This is real application acceptance on two exposed cases, not broad explanation quality. Actual LLM inference, recursive synthesis, arbitrary-question quality and learner evaluation still unverified. Next product milestones: simple installer, general quiet-position coaching, local LLM actual integration and comparison with TRACE-style recursive generation, broader native acceptance.
