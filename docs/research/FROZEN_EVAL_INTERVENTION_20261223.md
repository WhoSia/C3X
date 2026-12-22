# Intervening on the frozen root-child evals — 2026-12-23

Claude, base main c63d0b90. Follows
[the freeze finding](NATIVE_NNUE_PARITY_AND_FROZEN_SIBLING_EVALS_20261223.md):
SF16 reads each root child's static eval from iteration 1 at every later
iteration. Question: does that stale value matter?

**Update, same day.** The quality loss below did not replicate on 2400 fresh
roots with a neutral referee: [fresh-root test](FROZEN_EVAL_FRESH_ROOTS_20261223.md).

**Answer.** Replacing it changes the best move in 26% of roots, but adding
one internal unit to every sibling already does so in 20%. Giving the
refreshed doses to the wrong siblings has the same effect on that rate as
giving them to the right ones. No node-count effect was resolved. A small
quality loss appears under the original referee and is not confirmed when the
referee is swapped.

## Design

[freeze_intervention.py](../../research/active/inspector/freeze_intervention.py)
replaces the value where ply 1 consumes it and keeps the raw value in the TT.
576 roots (155 tournament families) from the hash-locked R82B/C archives,
FEN only; depth 14, Threads 1, Hash 16, MultiPV 1. Rules were committed before
the first engine run, and the [referee controls](../../research/active/inspector/freeze_referee.py)
before their searches. Intervals are 95%, resampling families.

| Gate | Result |
|---|---|
| Instrumented `bench` | 2,593,605 nodes |
| Clean engine = BASE = ZERO (343,633 zero writes), every depth 1–14 | 0 of 576 roots differ |
| TT returns the raw eval at ply 1 | 100% in ten arms; 84.1% in the leak mutant |
| +1 reaches the search (node count changes) | 82.6% of roots |

Dose at the last iteration, in internal units: median absolute common shift
52, median range across siblings 47.

## Results at depth 14

| Arm | Best move changed | Mean log2 node ratio |
|---|---|---|
| Refresh | 26.2% [23.0, 29.5] | +0.013 [-0.038, 0.066] |
| Common shift only | 26.0% | -0.021 |
| Sibling residual only | 23.1% | +0.016 |
| Refresh doses permuted (3 seeds) | 26.4 / 25.9 / 26.0% | +0.010 / -0.017 / +0.025 |
| +1 / -1 | 20.8 / 18.8% | -0.002 / -0.017 |

| Rule | Estimate | Verdict |
|---|---|---|
| H1 refresh minus ±1 | +6.4 points [3.5, 9.3] | SUPPORTED |
| H2 refresh minus permuted | +0.1 points [-2.8, 3.1] | EQUIVALENT (margin 5) |
| H3 node cost of refresh | +0.013 [-0.038, 0.066] | INCONCLUSIVE |
| H4 refresh move minus baseline move, depth 20 | -9.5 cp [-18.7, -1.4], 151 changed roots, median 0 | SUPPORTED as registered; see below |

## Is the quality loss real?

H4 had no control arm, and its referee is the engine that picked the baseline
move. The follow-up scored every arm over all 576 roots (0 if unchanged),
1,713 searches. Gates: 151/151 stored score pairs reproduced; random legal
moves score -322 cp.

| Rule | Mean cp per root | Verdict |
|---|---|---|
| R1 refresh minus ±1, original referee | -2.6 [-5.0, -0.4] | SUPPORTED |
| R2 refresh minus permuted, original referee | -1.6 [-3.2, -0.1] | SUPPORTED |
| R3 refresh, swapped referee (refreshing engine) | -2.0 [-4.3, +0.4] | NOT_CONFIRMED |
| R4 ±1, original referee | +0.1 [-1.2, 1.4] | INCONCLUSIVE |

By the committed rule H4 must not be quoted as "refreshing makes the engine
worse". R1 and R2 reuse the H4 roots, so they are controls, not a replication.
The swapped estimate has the same sign; the loss is unresolved, not refuted.

## Consequences

- **Explanations.** An iteration-1 receipt correctly states what the search
  read. It does not justify "this sibling was preferred because of its static
  eval": the owner of the refreshed dose did not affect how often the decision
  changed.
- **Noise floor.** At depth 14 a one-unit change flips about 20% of best moves
  here. A best-move flip count from any C3X intervention needs a
  minimal-perturbation arm and, for sibling claims, a permuted-dose arm.
  Flip counts reported without one are not evidence of specificity.

## Limits

One engine, one depth, one hash size; FEN-only roots without repetition
history; roots previously exposed to concept work. H2 concerns the change
rate, not which move is chosen. Only ply-1 static evals were changed, not
deeper TT evals. No multiplicity correction. Not an Elo result.

Tool errors: the first launch failed on a missing PYTHONPATH before any
engine ran. The first referee run stopped without printing a score, because a
forced checking move leaves no static eval and so no log; the reader was
fixed (bc4d1327) and the rules were unchanged. A six-root timing smoke ran
between preregistration and the full run.

## Next

Repeat R1 and R3 on fresh game roots with full history, as one preregistered
test sized for a 2 cp effect. Separately, add the minimal-perturbation arm to
existing native intervention harnesses.

## Reproduce

```sh
export PYTHONPATH=$PWD:$PWD/product:$PWD/research/active/inspector
python research/active/inspector/freeze_intervention.py <sf16> <net> <archive>/inputs --output r1.json
python research/active/inspector/freeze_referee.py <sf16> <net> r1.json --output r2.json
```

`freeze_referee.py` accepts only the sealed first result (SHA-256 3a72c4e9…ab18, on Drive).
