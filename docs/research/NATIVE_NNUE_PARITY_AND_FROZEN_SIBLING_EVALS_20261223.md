# Native NNUE parity and frozen sibling evals — 2026-12-23

Claude, base main ab5d2b8d. Decision rules were committed before each run:
2a7d1647 (parity, E1–E5) and the following commit (E6, before any MultiPV 3
run). Both first executions completed without tool changes.

## Inputs

- Network `nn-5af11540bbfe.nnue`, 40,119,326 bytes, from the official
  `official-stockfish/networks` repository; SHA-256 equals the pinned
  5af11540…8929b. This closes the "no original network bytes" HOLD.
  The file is not committed.
- R82B/R82C native traces from the 2026-12-09 Drive archive
  (SHA-256 8b3da038…7611; member hashes equal `inspector.CATALOG`).
- Stockfish 16 at 68e1e9b3, x86-64-avx2, gcc; `bench` 2,593,605 nodes both
  unmodified and instrumented.

## 1. Full reconstruction equals the native engine

[test_nnue_archive_native.py](../../research/active/inspector/test_nnue_archive_native.py):
board → HalfKAv2_hm → transform/PSQT → FC0 → FC1 → FC2 + skip.

| Check | Result |
|---|---|
| Archived traces exact on all fields | 1061/1061 (B 706, C 355) |
| Index mutants M1 / M2 / M3 / M4 rejected on | 325 / 1061 / 1061 / 1061 traces |
| FC1 recovered from traces on 12-09 vs network bytes | 7/7 identified buckets identical |

Bucket 0, unidentified on 12-09 for lack of rows, is now read directly.

## 2. What the search actually reads for a root child

[capture_outer_native.py](../../research/active/inspector/capture_outer_native.py)
records each static eval where it is consumed. 44 standard `bench` roots,
Threads 1, Hash 16 MB, depth 14.

| Rule | MultiPV 1 | Verdict |
|---|---|---|
| E1 FEN + network rebuild native operands and value | 1119 distinct fresh rows, 0 mismatches; mutants broken 368/1119/1119/1119 | PASS |
| E2 fresh root children at depth 14 | median 0, maximum 0 (43 roots) | SUPPORTED |
| E3 evals inherited from iteration 1 | median 1.0, minimum 1.0 | SUPPORTED |
| E5 v2 receipts from iteration 1 | 36 match, 3 classical-eval HOLD, 5 no pair | descriptive |
| E6 (MultiPV 3) consumed value identical across PV lines | median 1.0; recomputed value 0.0 | SUPPORTED |

Mechanism: at iteration 1 each root child is evaluated once in qsearch and
the raw eval is stored in the TT. Later saves copy that eval forward, so the
search never re-evaluates the child. At iteration 1 `averageScore` is
-VALUE_INFINITE, hence optimism is -108 for the root mover (+108 for the
child's side to move) in every one of the 43 roots. The static term read at
depth 14 is therefore an iteration-1 number with iteration-1 optimism.

E4, all plies, MultiPV 1: of 872,382 TT evals, 453,133 differ from
`evaluate()` at that moment: optimism 340,750 (75.2%), optimism and rule50
52,591 (11.6%), rule50 39,006 (8.6%), inherited null-move negation 20,707
(4.6%), unmatched 79. This separates the causes left open on 12-17. Node
counts are not independent samples.

## 3. Self-correction (Claude, 2026-12-17)

H2 of that audit reported that 2,001 of 2,415 (depth, child) groups received
different `evaluate()` values across PV lines. That was the recomputed value.
The consumed value is the same on every line under these settings, so the
inference "capture both candidates in the same pvIdx loop" is unnecessary for
root children. The v2 gates stay: they reject recomputed or mixed receipts.

## 4. Limits (exploratory stress run, not preregistered)

| Hash / depth | Roots fully frozen | Lowest frozen share | Sibling pairs whose order flips if re-evaluated (median, max) | Same static-best child |
|---|---|---|---|---|
| 16 MB / 14 | 42/42 | 1.00 | 1.1%, 6.4% | 38/42 |
| 16 MB / 18 | 43/43 | 1.00 | 1.1%, 7.1% | 39/43 |
| 1 MB / 14 | 30/41 | 0.81 | 1.7%, 17.9% | 37/41 |
| 1 MB / 18 | 15/43 | 0.36 | 3.6%, 20% | 37/43 |

- The freeze depends on TT survival. Long searches with a small hash break it.
- NNUE-mode children only in this table; roots are exposed bench positions,
  not a sample of games. Threads > 1 and games with a warm TT are untested.
- `psq` and optimism are native observations, not rebuilt from the FEN.
- Reading a value is not evidence that it decided the move.

## Consequence and next action

Use iteration-1 receipts to explain the static term of root siblings: they
pass v2 and are the values later iterations read, provided the source row is
checked. Next discriminant: intervene. Refresh the frozen root-child evals at
each iteration (and, as a control, add a constant to all siblings) and test
whether best move, score or node count change. Without that, no causal claim.

## Reproduce

```sh
export PYTHONPATH=$PWD:$PWD/product:$PWD/research/active/inspector
export C3X_SF16_SRC=<sf16>/src C3X_SF16_NET=<net> C3X_R82_DIR=<archive>/inputs
python -m unittest -v test_nnue_archive_native
python research/active/inspector/capture_outer_native.py <sf16> <net> --output out.json [--multipv 3]
```
