# Channel interventions against a noise floor — 2026-12-23

Claude, base main 8a713969. Re-adjudicates the best-move changes reported for
the [scoped ac1 interventions](../C3X_SCOPED_SEARCH_AND_PORTFOLIOS_20261207.md)
of 2026-12-07.

**Answer.** The historical counts (joint 5/26, full 2/26, matched 1/22) cannot
be told from a one-unit nudge. On 300 further roots the same interventions do
flip more moves than the nudge, by 8–11 points. But the dose borrowed from an
unrelated root flips about as many. The excess reflects the size of the shift,
not the channel content that chose it.

## Design

[channel_flip_floor.py](../../research/active/inspector/channel_flip_floor.py),
rules pushed in f4c6165d before the run. An ac1 replacement equals a shift of
one child's positional output by a signed raw amount D, so each arm is run as
that shift with the original search harness: SF16, two candidate moves,
MultiPV 2, full history. 315 R82B roots, 108 tournament families; the 15 sealed
roots are judged separately. Controls: ±16 raw (one internal unit), -D, and D
taken from another root. 30k, 40k and 50k nodes.

| Gate | Result |
|---|---|
| Patched `bench` | 2,593,605 |
| Sealed 2026-12-07 searches reproduced | 15/15 base, 116/116 arms |
| Zero dose equals the untouched search | 0 of 315 roots differ |
| Hook fires for all arms of a direction or none | 0 split |

## Best move changed at 40k nodes, reached directions

| Dose | 15 sealed roots | 300 main roots |
|---|---|---|
| +1 / -1 unit | 0/26, 2/26 | 42/581, 43/581 (7.3%) |
| joint | 5/26 | 103/581 (17.7%) |
| full | 2/26 | 86/581 (14.8%) |
| matched | 1/22 | 85/551 (15.4%) |
| borrowed joint / full / matched | 1/26, 1/26, 3/22 | 15.1 / 14.8 / 14.9% |
| negated joint / full / matched | 2/26, 2/26, 2/22 | 15.0 / 17.7 / 15.2% |

Sealed roots, exact one-sided test against ±1: joint p = .16, full .38,
matched .50. All NOT_DISTINGUISHABLE.

Main roots, difference in percentage points, 95% family bootstrap:

| Rule | joint | full | matched |
|---|---|---|---|
| FLOOR, minus ±1 | +10.5 [7.2, 13.9] ABOVE_FLOOR | +7.6 [4.8, 10.6] ABOVE_FLOOR | +7.9 [5.0, 10.7] ABOVE_FLOOR |
| STABLE, same at all three budgets | +2.7 [1.0, 4.8] ABOVE_FLOOR | +1.4 [0.0, 2.9] NOT_ABOVE_FLOOR | +2.9 [1.1, 4.9] ABOVE_FLOOR |
| OWNER, minus borrowed dose | +2.7 [-0.9, 6.7] INCONCLUSIVE | +0.2 [-3.1, 3.5] EQUIVALENT | +0.7 [-2.8, 4.4] EQUIVALENT |
| SIGN, minus negated dose | +2.7 [-0.9, 6.4] INCONCLUSIVE | -2.9 [-6.9, 1.1] INCONCLUSIVE | +0.4 [-3.3, 4.0] EQUIVALENT |

NOT_ABOVE_FLOOR means the interval ends below five points, not that the
effect is zero.

Descriptive: only 3–5% of channel arms change the move at all three budgets.
The untouched best move itself differs across budgets in 45 of 300 roots.

## Consequences

- The 2026-12-07 counts are withdrawn as evidence that these interventions
  moved decisions beyond noise. The receipts are unchanged and reproducible.
- "Larger static shifts flip more moves" is supported here. "This channel
  design flips moves that an arbitrary dose of similar size would not" is not.
- The floor is smaller here (7%) than for a nudge of every sibling (17–20%):
  one position is touched, not all. A floor must be measured per harness.
- Counts at one node budget overstate lasting changes about three to five times.

## Limits

Exposed roots, one engine, two candidates only. Borrowed doses match the size
distribution, not each root's size. No multiplicity correction. Joint OWNER
stays open; at 2.7 points it would need roughly four times the roots. Exploratory:
the full exchange gives fewer stable flips than its negation (-3.3 points
[-5.4, -1.1]); this was seen after the results and is not a finding.
