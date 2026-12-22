# Refreshing frozen root evals: fresh roots, neutral referee — 2026-12-23

Claude, base main 53ea8ff2. Confirmatory follow-up to the
[frozen-eval intervention](FROZEN_EVAL_INTERVENTION_20261223.md), whose
quality loss was SUPPORTED under one referee and NOT_CONFIRMED under another.

**Answer.** The loss does not appear on new roots. Refreshing the stale evals
changes 22.6% of best moves, but the average quality change relative to a
one-unit perturbation is +0.06 cp per root, 95% interval [-1.02, 1.08], under
an engine that produced neither move. The earlier -2.6 cp must not be quoted
as a property of refreshing.

## Design

[freeze_fresh.py](../../research/active/inspector/freeze_fresh.py), rules
committed and pushed in 9dddaf0f before any search on these roots. 2400 games
from one week of TWIC (913 White players = bootstrap families), one position
per game chosen by hash, full move history in every search, no overlap with
the R82 roots. Arms at depth 14 in SF16; moves scored at depth 20 by three
referees. The primary one is Stockfish 17.1 with its own networks. The sample
size targeted 2 cp.

| Gate | Result |
|---|---|
| Benches: SF16 clean and instrumented, SF17.1 | 2,593,605 (both), 2,030,154 |
| Clean = BASE = ZERO at every depth | 0 of 300 roots differ |
| TT returns the raw eval at ply 1 | 100% in every arm; 83.0% in the leak mutant |
| +1 changes the node count | 87.1% of roots |
| Random legal move, referees C / A / B | -312 / -317 / -318 cp, intervals below -267 |
| Excluded roots | 0 of 2400 |

## Results (cp per root, unchanged moves count 0)

| Rule | Estimate | Verdict |
|---|---|---|
| P refresh minus ±1, Stockfish 17.1 | +0.06 [-1.02, 1.08] | BELOW_2CP |
| R1 the same, SF16 that chose the baseline | +0.35 [-0.75, 1.38] | BELOW_2CP |
| R3 refresh alone, refreshing SF16 | -0.25 [-1.61, 1.03] | BELOW_2CP |
| Q change rate, refresh minus permuted doses | -1.0 points [-2.6, 0.7] | EQUIVALENT (margin 5) |

Best move changed: refresh 22.6%, permuted 23.6%, +1 19.5%, -1 16.9%.

Descriptive scale: taking the engine's own depth-12 move instead of its
depth-14 move costs 3.1 cp [1.8, 4.3] under the same neutral referee, so this
test does resolve a two-ply loss of depth.

## Consequences

- H4, R1 and R2 of the first report did not replicate. Both SF16 referees now
  agree with the neutral one.
- The flip floor replicates on new roots: one internal unit changes 17–20% of
  best moves at depth 14. Permuted doses again do as much as the right ones.
- Most of these flips exchange moves that a deeper, different engine rates
  equal on average. A flip is weak evidence that something important changed.
- Bare FEN instead of full history changes 10 of 2400 best moves (0.4%), all
  with halfmove clock above 0. History is a small effect here, not zero.

## Limits

An average below 2 cp does not exclude losses in particular positions. Games
are mostly online blitz from one week; the first cohort came from tournament
broadcasts, so a population difference cannot be excluded. The file was used
by earlier C3X work on other questions. Depth 14, Threads 1, Hash 16; not Elo.
R1, R3 and Q are secondary, without multiplicity correction. The Stockfish
17.1 referee shares lineage with SF16. The 0–300 cp and decided strata of P
all have intervals containing 0.

Tool error: the first launch stopped while building Stockfish 17.1 (its
network script was not copied); no root had been searched. The rules did not
change. A pipeline smoke before preregistration used exposed R82 roots only.

## Next

Close this question for SF16 at depth 14. Use the floor: add ±1 and permuted
arms to the existing native NNUE channel interventions before any of their
flip counts is quoted again.

The game file is licensed for personal use. Only aggregates and rows with
hashed positions and player names are archived on Drive.
