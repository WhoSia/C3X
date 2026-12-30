# The sixteen castling-rights worlds: validity, symmetry, transition graph and a synthetic static baseline — 2026-12-31

Base main `2c38eb9b`. Opens the `C3X 41` (2026-12-13) candidate "castling-rights 16
combinations: conditional strategy/evaluation" with the part that needs no engine:
the 16 masks as rule states, plus a static baseline.

**Answer.** All 16 masks (`0000`..`1111` over `KQkq`) are reachable from the start by
one fixed 8-ply line each; a position admits exactly the submasks of the flags whose
king and rook still stand on their home squares; every legal move clears exactly the
rights the orthodox rule says it must; and the 27-row FEN suite with its colour swaps
covers all 32 single-bit edges of the 4-cube. Colour swap with rank flip is the only
board symmetry; a file mirror is rejected by validity. With no Stockfish binary and
no NNUE weights in this environment the evaluation side is a hand-set pure-Python
baseline, so its rights deltas are synthetic, not engine values.

## What was built

- [castling_sixteen.py](../../research/active/rule_state/castling_sixteen.py): mask
  algebra (reuses `product/c3x_rights_factorial.rights`/`effects`), validity, colour
  swap, transition graph, clearing lines, FEN suite, cube coverage, static baseline,
  Mobius factorial, loss deltas, measurement and a CLI (`--output`).
- [test_castling_sixteen.py](../../research/active/rule_state/test_castling_sixteen.py):
  23 deterministic tests, run by `scripts/verify_local.py --mode smoke`.

## Validity, reachability, symmetry

| Check | Result |
|---|---|
| 16 mask FENs (`SPARSE` with each rights field): valid, 16 legal worlds each | 16 of 16 |
| Clearing lines from `START` (one 8-ply line per mask) end on that exact mask | 16 of 16 |
| python-chess 1.11.2 agrees: `is_valid`, legal-move set, `castling_xfen` | 25 valid rows, 0 disagreements |
| Two invalid rows (a flag without its rook) | `STATUS_BAD_CASTLING_RIGHTS`, as validity() says |
| Colour swap: legal sets, successor boards, static-eval sign | 39 positions, 1165 moves, 0 failures |
| Colour swap of `START` | `START` with black to move |
| File mirror `a<->h` of `SPARSE` | `available = '-'`, invalid: king on d1 |
| All 24 bit permutations are automorphisms of the 4-cube | 24 of 24 |

## Transition graph

A move's lost bits equal the rule before intersecting the current mask: a king move
or castling clears both flags of that side; a rook leaving its home square or a rook
captured on its home square clears that flag (`a1a8` clears `Q` and `q`). On
`r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1` (white to move): 16 nodes, 400 edges, monotone
(`after ⊆ before`); castling `e1g1`/`e1c1` is legal in exactly the 8 worlds holding
its flag. Over the suite and its colour swaps the single-bit loss edges are exactly
the 32 cube edges, and all 16 masks are reachable from `KQkq`.

## Static baseline (synthetic, no engine)

Material (100/320/330/500/900) + placement (pawns 5 cp per rank advanced; minor,
rook and queen centrality) + a hand-set rights term: per side `WING = (0, 12, 18)`
for one and both rights (diminishing return, so the `KQ` interaction is −6) plus 6 cp
per castling move legal for that side right now. Material and placement never read
the rights field: their delta across the 16 worlds is 0. The real SF16 network is
also rights-blind at input ([lattice](../../research/active/inspector/castling_lattice.py)
feature invariance); an engine's rights effect enters through search generating the
castling move ([mechanism](CASTLING_MECHANISM_20261223.md)).

The `SPARSE` 16-world table (white POV, cp) is
`0 18 18 30 -18 0 0 12 -18 0 0 12 -30 -12 -12 0`; Mobius anchored terms
`K 18, Q 18, KQ -6, k -18, q -18, kq 6`; marginal effects `+15, +15, -15, -15`;
`KQkq - none = 0` by symmetry. In a castled position (`available kq`) the `K`/`Q`
marginal effects are 0 and black `k` gets no "now" bonus because `Rf1` attacks f8.

| Coverage | 37 positions measured (sparse + 4 opening lines), 2 post-castling skipped |
|---|---|
| Loss events | 100: `ROOK_MOVE` 49, `KING_MOVE` 42, `CASTLING` 7, `ROOK_MOVE+ROOK_CAPTURE` 2 |
| Mean marginal effect (n) | `K` +9.545 (33), `Q` +9.545 (33), `k` -9.857 (35), `q` -9.514 (35) |
| Mean anchored term | `K` +12.545, `KQ` -6.000, `Q` +12.545, `k` -12.857, `kq` +6.000, `q` -12.514 |
| `rights_delta` equals the before-position counterfactual | 92 of 100 (8 moves also change another castling availability) |

| Event kind | n | mean Δ | mean rights_delta | mean counterfactual |
|---|---|---|---|---|
| `ROOK_MOVE` | 49 | -7.49 | -9.06 | -9.55 |
| `KING_MOVE` | 42 | -20.57 | -20.57 | -20.57 |
| `CASTLING` | 7 | -21.57 | -24.00 | -25.71 |
| `ROOK_MOVE+ROOK_CAPTURE` | 2 | +506.00 | +6.00 | +0.00 |

Loss events by lost flag set: `KQ` 25, `kq` 24, `Q` 20, `K` 13, `q` 9, `k` 7, `Qq` 1, `Kk` 1.

## Limits

- Every score is hand-set arithmetic on the pure-Python rule oracle: not Stockfish,
  not NNUE, no search, no game history. The coefficients are synthetic priors, so the
  measured rights deltas are mostly the synthetic term itself. An engine delta needs
  `C3X_CASTLING_ENGINE` through the existing factorial/edge-atlas/claim pipeline,
  which was not run here (no binary).
- 37 positions from five illustrative lines: no prevalence and no "when to castle"
  strategy claim; this is the conditional evaluation vector only.
- python-chess cross-check is version 1.11.2, the version CI pins.

Reproduce: `python3 research/active/rule_state/castling_sixteen.py --output /tmp/castling_sixteen.json`
and `python3 -m unittest discover -s research/active/rule_state -p "test_castling_sixteen.py" -v`.
