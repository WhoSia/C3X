# Sharded runner (repo-native, push-type)

Runs a slice of games on a local machine and pushes small result files back to this repository, so the
cloud side reads a summary instead of a raw log. The checkout is the only install step.

| File | Role |
| --- | --- |
| `C3X_SHARD_RUNNER.ps1` | Windows PowerShell 5.1 entry point: picks Python, resolves engines, calls the core, publishes and cleans |
| `c3x_shard_core.py` | Shard selection, PGN reading, engine probe and pin gate, per-game rows, summary JSON |
| `c3x_shard_aggregate.py` | Offline stdlib aggregator: mode check, duplicates, F5 missing cap, G1 interim integrity, exploratory statistics |
| `C3X_SHARD_MANIFEST_TEMPLATE.json` | G1 data manifest template (2011-2019 candidates, exclusion method, engine pins); every unverified field is `null` |
| `results/` | Published shard JSONL files and their `_summary.json` sidecars |
| `test_c3x_shard_*.py` | Offline unit tests (synthetic shards, no engine needed) |

## Modes

- `g1_strict` (`-Mode g1_strict`): patched Stockfish 16 (bench 2,593,605) and patched Stockfish 17.1
  (bench 2,030,154) only, SHA-256 pinned. Any bench or hash mismatch stops before game 1 with exit 2
  and writes no row. One refutation per game through `refutation_words.refutation`, `.ask` on the
  patched SF16, then `c3x_game_story.deepen` + `c3x_reply_purpose.purpose` on SF17.1 for silent rows.
  Bench alone cannot tell a patched build from a stock one (the block is silent when unset: stock
  Stockfish 16 also benches 2,593,605), so both binaries must also pass the move-block probe
  `c3x_reason_check.capability`; otherwise the run stops with `CANNOT_FORBID`.
- `exploratory` (row tag `exploratory_unpatched`): unpatched engines from
  `$env:LOCALAPPDATA\Programs\LucasChessR\bin\OS\win32\Engines` (`SF19`, `SF-dev-20261226`,
  `Komodo-Dragon`, `Lc0-dnnl`). Each row stamps the actual UCI name, binary SHA-256 and bench. An
  engine whose bench equals a G1 pin is refused in this mode. These rows never enter G1 statistics.

## Usage (from the C3X checkout on Windows)

```powershell
# 1. dry run: counts, exclusions, selected games, engine probe, output names (no search)
& .\research\active\sharded_runner\C3X_SHARD_RUNNER.ps1 -Mode exploratory -EngineId SF19 -PgnPath '<path>\games.pgn' -ShardIndex 0 -ShardCount 4 -DryRun

# 2. run one shard with resume, then aggregate
& .\research\active\sharded_runner\C3X_SHARD_RUNNER.ps1 -Mode exploratory -EngineId SF19 -PgnPath '<path>\games.pgn' -ShardIndex 0 -ShardCount 4 -Resume -Aggregate

# 3. publish the two result files (git add + commit + push to main) and clean temp folders
& .\research\active\sharded_runner\C3X_SHARD_RUNNER.ps1 -Mode exploratory -EngineId SF19 -PgnPath '<path>\games.pgn' -ShardIndex 0 -ShardCount 4 -Resume -PublishResults -Cleanup
```

Block selection for G1 uses `-BlockStart 1 -BlockEnd 3` (1-based 60-game blocks, at most 12).

## Outputs

- `results/<mode>_shard_<nn>_of_<mm>[_<engine>].jsonl` or `results/<mode>_blocks_<aa>-<bb>[_<engine>].jsonl`
- `results/<stem>_summary.json` (a few KB: counts, missing share, engine stamps, gate record)
- `results/AGGREGATE_REPORT.json`, `results/AGGREGATE_BRIEF.md` after aggregation
- `tmp/shard_runner/<stem>.log` raw line log (gitignored, removed by `-Cleanup`)

## Scope limits

- `g1_strict` needs the patched engines and a fresh 2011-2019 PGN, neither of which is in this tree.
  The sealed protocol is `G1_PREREGISTRATION.md` in the paper loop.
- Exploratory rows use one candidate position per game (same depth-10 candidate rule and hash order
  as `refutation_words.candidates`) and a capped deep comparison; they carry a single-depth label
  (`MISTAKE` / `INACCURACY` / `SOUND`), not the G1 half-gap word.
- No network access, no downloads, no installs.
