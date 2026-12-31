# Claim guard replay on stored model reasons (2026-12-31)

**New sentence:** on stored coach sentences the guard would strip 84 of 172,
and most of those removals are not shown to be model errors: they judge a move
that comes later in the line against the position on the board now.

Real case (critical200-022): "Rb1 allows Rxb1 Kxb1 and a pawn ending ..." is
marked `NOT_A_CAPTURE` because no rook is on b1 before Rb1 is played.

| set : condition | sentences | SUPPORTED | REFUTED | OVERCLAIMED | UNVERIFIABLE |
|---|---|---|---|---|---|
| v1 : BLIND | 30 | 3 | 21 | 0 | 6 |
| v1 : LINES | 30 | 2 | 19 | 0 | 9 |
| v2 : BLIND | 56 | 14 | 23 | 0 | 19 |
| v2 : LINES | 56 | 14 | 21 | 1 | 20 |

- Post-hoc, exploratory: of 101 refuted claims, 55 reject a SAN move as illegal
  at the root; 53 of those are legal one or two plies later. Legal later does
  not make the sentence true; it shows the refutation is not established.
- `TRACK_CONFUSION` 0 is structural: no cloud or book record exists for these
  positions, so it could not occur. It is not a measured rate.
- Taxonomy tags were counted with empty evidence, so no `disagree` is possible.
- Only English model sentences; engine-report fields were not supplied.

**Consequence:** do not treat guard `REFUTED` as a model error rate, and do not
strip multi-move commentary on it, until claims are bound to the ply they speak
about. **Also found:** `guard_explanation` does not compare the context's
position with the report's; callers must.

Reproduce: `python research/active/rule_state/polywdl_guard_replay.py`
(rules frozen in its docstring before the first run; no engine, no model call).
