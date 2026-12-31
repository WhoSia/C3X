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

New claims are extracted only when a `polywdl` context is supplied; the legacy
behaviour without it is unchanged.

| Claim kind | Trigger examples | Rules |
|---|---|---|
| `superlative_claim` scope `unique` | 유일한 수, only move | `near_alternatives >= 2` or `entropy_bits > 1.0` -> `REFUTED` (`NEAR_ALTERNATIVE_EXISTS` / `HIGH_ENTROPY_ALTERNATIVE`). Otherwise `SUPPORTED` only with `full_legal_coverage`; else `OVERCLAIMED` -> hedge. |
| `superlative_claim` scope `best` | 최선수, 최선의 수, 최고의 수, 완벽한 수, best move, perfect move | Subject not the top candidate -> `REFUTED` (`NOT_TOP_CANDIDATE`). Near alternative exists -> `OVERCLAIMED` -> hedge. Otherwise `SUPPORTED`. |
| `superlative_claim` scope `theory` | 이론상 정석, 정석, theory | Requires book evidence. No book -> `UNVERIFIABLE` label. Out of book -> `REFUTED` (`OUT_OF_BOOK_THEORY`). Move not in book -> `REFUTED` (`MOVE_NOT_IN_BOOK`). In book -> `SUPPORTED` with share. |
| `engine_backing` | 엔진이 지지/추천/확인, Stockfish가 지지, engine supports | `source_track == pinned_sf` -> `SUPPORTED`. `lichess_cloud` or `master_frequency` -> `REFUTED` (`TRACK_CONFUSION`). Rejected context -> `REFUTED` (`REJECTED_POLYWDL_EVIDENCE`). |

- Each superlative claim records `scope` and `domain` (`opening_theory`,
  `middlegame_tactic`, `middlegame_strategy`, `general`), separating opening
  book theory from middlegame obligation claims.
- Hedges are fixed strings only: `최선수/최선의 수/최고의 수 -> 유력한 후보`,
  `완벽한 수 -> 추천 후보`, `유일한 수 -> 추천수`. No new chess fact is added.
- Guard result gains `polywdl_context_sha256` (additive) when `polywdl` is passed.
- Fail-closed: missing or malformed context keeps the sentence labeled
  (`NO_POLYWDL_CONTEXT`, `NO_ENGINE_EVAL_EVIDENCE`, `SUBJECT_NOT_EVALUATED`).

## Classical commentary taxonomy (`c3x-commentary-taxonomy-v1`)

`product/c3x_commentary_taxonomy.py` is a clean-room comparison checklist over
nine concept categories: `material`, `king_safety`, `development`,
`center_control`, `pawn_structure`, `piece_activity`, `prophylaxis`,
`tactical_motif`, `book_exit_transition`. Classical attributions are names and
years only (Mason 1894, Steinitz 1889, Lasker 1910/1917, Capablanca 1921,
Znosko-Borovsky 1922); no text is quoted. `classify_agreement(category,
evidence)` returns `agree` / `disagree` / `unverified`; `audit_commentary(text,
evidence)` flags disagreeing categories. Category -> why_ladder tier is an
explanation-order annotation (`tier_is_evidence_level = False`) and never an
R25 evidence grade.

## Honest limits

- Book weights are frequency, not evaluation; `master_frequency` can never
  support "best move" or "the engine says".
- `lichess_cloud` is a cloud prior, not a pinned engine run; near-alternative
  checks work on its cp, but engine-backing wording is refused.
- Thresholds (5.0 u, 150 cp, 1.0 bit) mirror PolyWDL's retention box; they are
  a documented convention, not a claim of accuracy.
- Pattern extraction is conservative; unmatched sentences stay `UNVERIFIABLE`
  and labeled. Residual error rate remains unmeasured (`null`).

## Negative controls covered by tests

`test_c3x_polywdl_bridge.py`: malformed/mixed books, missing/unknown/conflicting/
mixed source tracks, illegal PV moves, out-of-book positions, castling alias.
`test_c3x_claim_guard_polywdl.py`: near-alternative overclaim (hedge/refute),
track confusion on cloud and book tracks, rejected mixed context, theory without
book, book-only best claim, determinism and input immutability.
`test_c3x_commentary_taxonomy.py`: every category agree/disagree/unverified.
