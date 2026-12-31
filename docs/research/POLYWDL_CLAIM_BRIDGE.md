# PolyWDL evidence bridge and claim guard extensions (`c3x-polywdl-bridge-v1`)

Status: implemented module contract (Q261, 2026-12-31). Clean-room consumer; no
PolyWDL source is copied and no engine or network is called at guard time.

## What the bridge reads (read-only)

`product/c3x_polywdl_bridge.py` accepts either evidence source for one FEN:

| Input | Track (`primary_track`) | Meaning |
|---|---|---|
| Polyglot `.bin` (16-byte `>QHHI`: key, move, weight, learn) | `master_frequency` | Book move frequency only. `cp`, `u`, `delta_u`, `delta_cp` are always `null`. |
| `polywdl.eval_shard.v1` record, `source: "pinned_sf"` | `pinned_sf` | Pinned Stockfish search (`engine_name/version/sha256`, `depth`, `multipv`, `nodes`). |
| `polywdl.eval_shard.v1` record, `source: "lichess_cloud"` | `lichess_cloud` | Cloud eval prior; `eval_wdl` is `null`, `u` is computed from `cp` (SF19 material WDL). |

`source_track` is accepted as an alias of `source`; when both appear and differ
the record is rejected (`SOURCE_FIELD_CONFLICT`). Missing source
(`SOURCE_TRACK_MISSING`), unknown source (`SOURCE_TRACK_UNKNOWN`) and two
different tracks for the same position (`MIXED_SOURCE_TRACKS`) are rejected,
never filled in.

## Structured context (`c3x-polywdl-bridge-v1`)

```
schema, bridge_version, fen, polyglot_key, evidence_status (ok|empty|rejected),
primary_track, tracks[], book{in_book, entries[], total_weight, entropy_bits,
top_share} | null, eval{source_track, depth, multipv, nodes, engine_name,
engine_version, pov, candidates[], near_alternatives, best_move, entropy_bits,
legal_moves, full_legal_coverage} | null, candidates[], near_alternatives,
entropy_bits, warnings[], rejected[], context_sha256
```

- `candidates[]`: ordered by expected score `u`; each has `move`, `san`, `cp`,
  `mate`, `eval_wdl`, `u`, `u_source`, `source_track`, `delta_u`, `delta_cp`.
- `delta_u = u_max - u_i`, `delta_cp = cp_max - cp_i` (0 at the top move).
- `near_alternatives` counts candidates inside the PolyWDL retention box
  `delta_u <= 5.0 AND delta_cp <= 150` (the top move included). A value of 2 or
  more means a near alternative exists.
- `entropy_bits` is the Shannon entropy of the softmax candidate distribution
  (tau = 1.0) for eval records, or of book weight shares for the book.
- `full_legal_coverage` is true only when the record's PV count covers every
  legal move; uniqueness is never promoted to `SUPPORTED` without it.
- Book validation rejects non-multiple-of-16 length, empty bytes, weight 0,
  `learn != 0`, key order violations, within-key weight order violations,
  weight sums over 65,535 and illegal book moves (`BOOK_*` reasons). Classic
  king-to-rook castling encodings (`e1h1`/`e1a1`) resolve to `e1g1`/`e1c1`.
- `context_sha256` is the SHA-256 of the canonical JSON context without itself.

## Claim guard integration (`guard_explanation(..., polywdl=ctx)`)

