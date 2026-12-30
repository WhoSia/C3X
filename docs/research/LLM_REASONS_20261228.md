# Grading a language model's "because X" with the ban test — 2026-12-28

Claude, base main 962d45a, rules pushed in c270e3f before the sample's searches and before
any model answer. Target: Search and planning, for the XAI 2027 paper: can the ban test act
as a checker of LLM chess commentary? Sentence a learner (or an evaluator) can now read:

> ACT-Eval critical200-030, `r1b1k2r/3n1pp1/p2p3p/qppPp1b1/P3P3/1P3N1Q/2PNBPPP/R3K2R b KQkq - 3 15`.
> "Nf6 moves the d7-knight out of the way and uncovers the c8-bishop against the h3-queen,
> threatening Bxh3." **Forbid ...Bxh3 and the advantage of Nf6 over Bxd2+ falls below half at
> every depth, beyond noise: the reason holds.**
>
> ACT-Eval critical200-000. "The passive Qf8 does nothing against White's attack on the pinned
> f6-knight, so Nxf6 breaks up Black's kingside, ..." **Forbid Nxf6 and the gap stays about
> where it was: the reason does not hold.** The engine's own reason is the follow-up ...Nf5+.

**Answer.** Yes, it sorts model reasons into confirmed and refuted ones. Without the
engine's lines the model's named move closes the gap in 10 of 30 pairs (33% [19, 51]) and
leaves it standing in 18 (60% [42, 75]). With the two lines in the prompt, 16 of 30 (53%
[36, 70]) and 13. A random legal reply named nothing: 0 of 30 [0, 11]. Every answer could be
graded (0 malformed). Reading fixed in advance: **USABLE**; lines **no measurable
difference** (+20 points, paired bootstrap [0, 40], which does not lie above 0); control OK.

## Test

[llm_reasons.py](../../research/active/rule_state/llm_reasons.py). Positions: ACT-Eval
critical200 (Hebbar et al. 2026, github.com/hebbarashwin/act_eval at 4ffa8b37), Lichess
games of January 2013; each position holds the engine-best move and a Maia-2 predicted human
move. Of the 100 pairs, `c3x_reason_check.check` (SF16 with the ban, depths 12–15, eight-clock
noise band) separated 86, 12 were within noise, 2 HOLD; the first 30 separated pairs form
the sample. Gates: bench 2,593,605, capability probe, first three reports repeated
identically: all PASS.

The model answered every pair twice, BLIND (FEN and the two moves) and LINES (plus the
engine's two depth-15 lines, no scores), once per condition, with no tools. It named one
move as the reason; that move was forbidden below the root and judged by the paper's rule.

| Of 30 pairs | BLIND | LINES |
|---|---|---|
| Reason confirmed (EXPLAINS) | 10 | 16 |
| Refuted (no resolved effect) | 18 | 13 |
| Contributes only | 2 | 1 |
| Same move as the engine's first explaining option | 4 | 12 |
| Confirmed, but not that option | 6 | 4 |
| Confirmed where the four families found none | 2 | 1 |
| Named piece not on its from-square at the root | 2 | 5 |

None of the confirmed reasons is a recapture. The engine's own families explained 17 of the
30 pairs. Both conditions confirmed in 8 pairs, LINES alone in 8, BLIND alone in 2.

## Reading

- The test grades free-text reasons without an annotator: every one of 60 claims got a
  verdict, and a random reply never passed.
- Given the lines, the model mostly picked a move from them (12 of 16 confirmed are the
  engine's own option); it still named a move that does not carry the gap in 13 of 30.
  Reading the line was not enough to find the reason, which is the paper's title.
- Without lines the model found five reasons outside the engine's line families
  (critical200-022 ...Rxb1, -024 ...dxc3+, -042 ...Rxf4, -056 Qxd4, -066 Nxg5), so a
  refuted share is not "the model is wrong about chess": it is wrong about this engine's gap.

## Limits

One engine, one general-purpose LLM assistant, one prompt, one answer per condition, 30
positions from casual online play. The model is recorded by the author outside the
repository. The verdict is about the engine's gap, not chess truth or a human annotator. A
refuted reason can still be a true idea the engine does not weigh at depths 12–15. The LINES
condition shows the model which moves are in the line, so its higher rate is partly copying.
Exposure: one timing run on critical200-000 preceded the rules commit and is disclosed in
its docstring.

Files (SHA-256): [engine_result.json](../../research/active/rule_state/llm_reasons_20261228/engine_result.json)
`3606354b…`, [prompts.json](../../research/active/rule_state/llm_reasons_20261228/prompts.json)
`2b684048…`, [answers.json](../../research/active/rule_state/llm_reasons_20261228/answers.json)
`24915b10…`, [grade_result.json](../../research/active/rule_state/llm_reasons_20261228/grade_result.json)
`36c96409…`. Engine SHA-256 `320769e0…` (SF16 with the ban, network nn-5af11540bbfe).
