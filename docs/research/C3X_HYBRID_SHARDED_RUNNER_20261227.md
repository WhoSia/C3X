# C3X hybrid sharded runner: laptop shards, repo-pushed results, cloud aggregation — 2026-12-27

Target: data width for the silent-refutation line (Chess concepts). Entry code lives in
[`research/active/sharded_runner/`](../../research/active/sharded_runner/README.md): a PowerShell 5.1
entry point, a Python core, an offline aggregator, a G1 data manifest template and tests. The runner is
repo-native: the checkout is the only install step, and finished shard files go back to this repository
through `-PublishResults`.

## 1. What runs where

| Side | Holds | Work |
| --- | --- | --- |
| Laptop (Windows, PowerShell 5.1, free CPU/GPU engines) | `$env:USERPROFILE\Documents\C3X` checkout, `.venv`, engines under `$env:LOCALAPPDATA\Programs\LucasChessR\bin\OS\win32\Engines` | run one shard, write `results/<stem>.jsonl` + `<stem>_summary.json`, push those two files |
| Cloud (this workspace) | same repo, `results/` files | run `c3x_shard_aggregate.py`, read `AGGREGATE_BRIEF.md`, update statistics and the paper (v4 to v5), run CI |

The two sides meet only through small files in `research/active/sharded_runner/results/`. Raw logs stay
in the gitignored `tmp/shard_runner/` folder on the laptop and are deleted by `-Cleanup`.

## 2. Two modes, kept apart

| | `g1_strict` | `exploratory_unpatched` |
| --- | --- | --- |
| Engine | patched Stockfish 16 (bench 2,593,605) + patched Stockfish 17.1 (bench 2,015,154; historical typo, official sf_17.1 bench is 2,030,154), both SHA-256 pinned | unpatched engines from LucasChessR: `SF19`, `SF-dev-20261226`, `Komodo-Dragon`, `Lc0-dnnl` |
| Gate | bench or hash mismatch stops before game 1, exit 2, no row written | engine bench equal to a G1 pin is refused (keeps patched engines out of this mode) |
| Per-game work | `refutation_words.refutation` + `.ask` on patched SF16; silent rows re-asked with `c3x_game_story.deepen` + `c3x_reply_purpose.purpose` on patched SF17.1 | one candidate position per game (`refutation_words.candidates`, first by hash), deep comparison at `-MaxDepth` with `-MovetimeMs` cap, single-depth label |
| Row tag | `mode: "g1_strict"` | `mode: "exploratory_unpatched"`, plus actual `uci_name`, `sha256`, `bench` on every row |
| Role | the sealed G1 test only | widening data; never enters G1 statistics |

Facts checked against the repository on 2026-12-27:

- The G1 engines are not in `patches/`. The patched SF16 is built by
  `research/active/rule_state/build_castling_engine.py` (programmatic edits, `C3X_BLOCK_MOVES` switch) from
  Stockfish `sf_16` 68e1e9b3 with network `nn-5af11540bbfe.nnue`; `research/paper_mainline/manifest.json`
  records its binary SHA-256 `320769e0d1d29e95200fb8d0d295a9241de1377fd9e8d08dd4e3a755fdea9fee`, used as the
  default `-Sf16Sha256`. The patched SF17.1 comes from `build_reason_engine_171.py` on `sf_17.1` 03e27488;
  no binary hash for it is recorded in the repo, so `g1_strict` requires `-Sf17Sha256` and fails closed
  without it. `patches/stockfish16/*.patch` belongs to the R23 to R39 trace family and is unrelated.
- `g1_strict` also needs a fresh 2011-2019 closed round-robin PGN and the 360-game Corus 2004-2010
  exclusion hash list. Neither is in this tree. `C3X_SHARD_MANIFEST_TEMPLATE.json` lists candidate events
  with `verified: false`, `games: null`, `sha256: null`, and the core always drops Corus/Wijk aan Zee
  2004-2010 games by header.
- Exploratory engines present on the laptop (from the 2026-12-27 engine listing): Stockfish 19, Stockfish
  dev-20261226-2ff5946d, Lc0 v0.33.0-rc0 (dnnl and onnx-dml), Maia 1100 to 2200 tiers, Komodo Dragon,
  Komodo 13.02 and older Stockfish builds. The PS1 registry exposes `SF19`, `SF-dev-20261226`,
  `Komodo-Dragon` and `Lc0-dnnl`; `-EnginePath` and `-EngineArg` cover anything else.
- Exploratory rows cannot run the half-gap forbid test: the patched-engine switch `C3X_BLOCK_MOVES` is
  what makes `M.oversight` and `P.purpose` work. Exploratory rows record a plain deep gap, so they widen
  positions and cross-engine agreement without touching the G1 word rate.

## 3. Token-saving rules (about 90% less chat and token traffic)

1. Never paste raw JSONL or engine logs into chat. The laptop prints a 3-line summary after a run and the
   files land in `results/` through git.
2. `-DryRun` prints counts, exclusions, selected game ids and engine probe data (a few dozen lines) and
   starts no search.
3. The cloud side reads `<stem>_summary.json` (a few KB) and `AGGREGATE_BRIEF.md` (under 25 lines), then
   runs `c3x_shard_aggregate.py` offline in about a second.
4. Shorten engine time per position with `-MovetimeMs`; use `-Resume` after interruption so finished
   `game_id`s are skipped.
5. `-Cleanup` removes `tmp/shard_runner/` and `__pycache__` under the runner folder after publishing;
   `-Cleanup` alone (without `-PgnPath`) does only the cleanup.

## 4. Copy-paste commands (PowerShell 5.1, from any prompt)

```powershell
# 1. go to the checkout, update, and dry-run one shard (no engine search)
Set-Location (Join-Path $env:USERPROFILE 'Documents\C3X'); git pull --ff-only; & .\research\active\sharded_runner\C3X_SHARD_RUNNER.ps1 -Mode exploratory -EngineId SF19 -PgnPath '<path>\games_2011_2019.pgn' -ShardIndex 0 -ShardCount 4 -DryRun
```

```powershell
# 2. exploratory shard (swap EngineId for SF-dev-20261226 or Lc0-dnnl), resume, aggregate, publish, clean
& .\research\active\sharded_runner\C3X_SHARD_RUNNER.ps1 -Mode exploratory -EngineId SF19 -PgnPath '<path>\games_2011_2019.pgn' -ShardIndex 0 -ShardCount 4 -Resume -Aggregate -PublishResults -Cleanup
```

```powershell
# 3. g1_strict blocks (only after patched SF16/17.1 binaries, their SHA-256 pins and the fresh PGN exist)
& .\research\active\sharded_runner\C3X_SHARD_RUNNER.ps1 -Mode g1_strict -Sf16Path '<path>\sf16-patched.exe' -Sf17Path '<path>\sf17.1-patched.exe' -Sf17Sha256 '<64-hex>' -PgnPath '<path>\games_2011_2019.pgn' -BlockStart 1 -BlockEnd 3 -Resume -PublishResults -Aggregate -Cleanup
```

Cleanup only:

```powershell
& .\research\active\sharded_runner\C3X_SHARD_RUNNER.ps1 -Cleanup
```

`-PublishResults` runs `git add` on the two result files only, commits as
`WhoSia <71053804+WhoSia@users.noreply.github.com>` with no AI trailers, checks
`scripts/check_commit_identity.py` and pushes `HEAD:main`.

## 5. What the aggregator decides

| Check | Result |
| --- | --- |
| Mode mixing across files or against a summary sidecar | `FAIL_MODE_MIX` / `FAIL_SCHEMA`, exit 1, statistics withheld |
| Duplicates (game_id for G1; game_id + engine_id for exploratory) | best row kept once, repeats counted and listed |
| Missing cap (G1 F5) | `missing_share > 0.05` gives `HOLD_F5`, exit 1 |
| G1 interim at 360 games | row parsing, engine bench pin, duplicate game IDs, PGN metadata, block size; efficacy look withheld (G1 section 5) |
| G1 final at 720 games | adds sample size: refutations >= 150 and silent rows vs the 84 stop rule; the sealed G1 result stays with the paper loop |
| Exploratory | Wilson 95% intervals (mistake share overall and per engine), engine agreement on shared `(game_id, fen)` positions, Top-K novel positions absent from the stored diagnostic FENs |

## 6. Verification in this commit

- `test_c3x_shard_core.py` (15), `test_c3x_shard_aggregate.py` (13), `test_c3x_shard_ps1.py` (11):
  39 unit tests, offline, no engine and no network.
- PowerShell 5.1 static lint inside `test_c3x_shard_ps1.py`: ASCII only, no `??`, `&&`, `||`, ternary
  chains, `ForEach-Object -Parallel`, `-AsHashtable`, `$PSStyle`, `Join-String`, `utf8NoBOM`, `::new(`;
  balanced delimiters; no user name or hardcoded user path; all contracted flags present.
- `code-rigor.py check` on the four Python files: 0 errors, 0 warnings.
- `slop_gate.py --mode paper --strict` on this file and the runner README: 0 errors, 0 warnings.
- `scripts/verify_local.py --mode smoke` includes the new test files; CI workflow `repository-hygiene`
  runs it on push.

## 7. Not yet confirmed and next steps

1. Download the 2011-2019 round-robin PGNs, fill the manifest (event, file SHA-256, game count) and build
   the 360-game Corus exclusion file (`game_ids` / `move_hashes`).
2. Build patched SF16 and SF17.1 with the two builders, record both binary SHA-256 values, then run
   `g1_strict` in blocks 1 to 3, aggregate at 360 for the integrity check only, and continue to 720.
3. Run exploratory shards with `SF19` and `SF-dev-20261226` on the same fresh PGN and compare engine
   agreement; `Lc0-dnnl` and Komodo need a first live check of their UCI root-move replies on the laptop.
4. A live run of `C3X_SHARD_RUNNER.ps1` on Windows has not happened in this Linux session; the PS1 was
   verified statically and the Python core by unit tests.
