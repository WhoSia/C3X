# With the lines the model mostly names the engine's own option (LLM reasons v2)

2026-12-30 (Claude). Program target: Search and planning, for the paper (XAI 2027 Sect. 6.8).
Preregistration [9502bf88](https://github.com/WhoSia/C3X/commit/9502bf88) (`research/active/rule_state/llm_reasons_v2.py`,
seal `llm_reasons_v2_SEAL.txt`), prompts and delivery addendum [6cdab6fd](https://github.com/WhoSia/C3X/commit/6cdab6fd),
answers stored before grading [4899de72](https://github.com/WhoSia/C3X/commit/4899de72).
Result files: `research/active/rule_state/llm_reasons_v2_20261230/`.

**What the 56 pairs show.** Shown Stockfish's two lines, the model more often names the engine's
own first explaining option (17 of 27 confirmations, against 8 of 19 without the lines). Confirmed
reasons that are not the engine's option did not rise: 11 without the lines against 10 with them
(exact McNemar p = 1.0). The overall difference is 27 against 19 of 56 (+14.3 points, exact
McNemar p = 0.0386), but 7 of the 10 gains copy the engine candidate and one flipped pair moves
p to 0.065--0.092. That descriptive count does not establish a statistically robust gain of LINES
over BLIND. The commentary sentence "because ...Rxd5, forbid it and the advantage goes" is what the
model says more often with the lines, but it is not a reason the engine had not already found.

**Position.** critical200-070, White to move, `3r1k1r/p4ppp/8/R2Bp3/4b3/4PN2/3K1PPP/7R w - - 3 20`,
Rd1 better than Ke2. Blind, the model named ...Bxg2 (refuted: forbidding it leaves the gap). With the
lines it named ...Rxd5, the engine's own reply option, and the ban confirmed it.

## Result (56 fresh pairs, all preregistered gates passed)

| | BLIND | LINES |
|---|---|---|
| Ban test confirms the named move (EXPLAINS) | 19 of 56, 33.9% [22.9, 47.0] | 27 of 56, 48.2% [35.7, 61.0] |
| Refuted (NO_RESOLVED_EFFECT) | 33, 58.9% [45.9, 70.8] | 18, 32.1% [21.4, 45.2] |
| Moves the gap, not by half (CONTRIBUTES) | 4 | 11 |
| Ungraded (malformed or incomplete) | 0 | 0 |
| Confirmed and the engine's own first option | 8 | 17 |
| Confirmed, not the engine's own option | 11 | 10 |
| Confirmed recaptures | 5 | 3 |

- **Primary endpoint:** both confirmed 17, BLIND only 2, LINES only 10, neither 27. Exact two-sided
  McNemar p = 0.0386 with LINES-only > BLIND-only, so the rule as preregistered returns "lines help".
  LINES - BLIND +14.3 points, paired bootstrap [3.6, 26.8] (10,000, seed fixed in the rule file).
  The confound below is why this is reported as a count and not as a claim that the lines help.
- **Gates:** bench 2,593,605; capability probe 1799/1840/43 as expected; first three pairs graded twice
  identical. The ban engine's SHA-256 (`320769e0…`) is the same as v1's. Usable (56 of 56 graded per
  condition; 46 EXPLAINS and 51 refuted pooled). Random-reply control 0 of 56 [0.0, 6.4] (limit 7).
- **Exploratory, v1 exposed:** v1 + v2 pooled (86 pairs) BLIND only 4, LINES only 18, McNemar
  p = 0.0043, +16.3 points. Recaptures removed from both conditions (not preregistered as an endpoint):
  14 against 24 confirmed, BLIND only 2, LINES only 12, p = 0.013.
- **Where the gain comes from (descriptive, preregistered field `same_move`):** of the 10 pairs only
  LINES got right, 7 named the engine's own first explaining option, which stands in the lines. Counting
  only confirmed reasons that are not the engine's option, BLIND has 11 and LINES 10. The lines did not
  help the model find reasons beyond the engine's own families; they helped it pick the right move out
  of them.
- **Named piece not on its square** (root or after the worse move): BLIND 1, LINES 4 claims.
- **Confounding and sensitivity (K-1 recheck, 2026-12-31).** The same 56 rows were recounted for
  `WhoSia/dispatch-hub` DSP-088 Round 3 (K-1). An engine candidate exists in 32 of 56 pairs (57.1%),
  and its SAN stands in 32 of 32 LINES prompts. The `same_move` field by cell: both_ok 17 (BLIND 7,
  LINES 10), gain_only 10 (LINES 7), loss_only 2 (BLIND 1), both_wrong 27. Counting only confirmed
  reasons that are not the candidate gives BLIND 11, LINES 10, cells (7, 3, 4, 42), exact McNemar
  p = 1.0, -1.8 points. Dropping the 7 candidate gains only gives g = 3, l = 2, p = 1.0; dropping
  the candidate loss too gives g = 3, l = 1, p = 0.625. One flipped pair moves the headline p to
  0.0654 (gain 10 to 9) or 0.0923 (loss 2 to 3); both, 0.1460. A two-look Bonferroni threshold for
  v1 and v2 is 0.025, which 0.0386 does not pass. v2 shares no pair and no game with v1 (pair_id 0,
  game 0; v1 29 games, v2 47 games). Game-level cluster bootstrap over the 47 games (20,000
  resamples, seed 20261230) gives 95% interval [3.4, 26.2] points (paired iid, same seed
  [3.6, 25.0]).

v1 said "no measurable difference" on 30 pairs (+20.0 [0.0, 40.0], power 0.37 for that effect). v2
had power 0.70 and returns a nominal p = 0.0386 at +14.3. That is not a contradiction: v1's
interval contained it.

## What the paper can say (Sect. 6.8)

"On 56 further pairs the model confirmed 27 reasons with the engine's two lines and 19 without
them (exact McNemar p = 0.039; +14.3 points, game-cluster 95% interval [3.4, 26.2]). Seven of the
10 gains are the engine's own first explaining option, read from the lines: confirmed reasons
that are not the engine's option did not increase (11 without the lines, 10 with; p = 1.0), and
one flipped pair moves p to 0.065. The lines raise naming of the engine's candidate (8 of 19 to
17 of 27); the number of confirmed reasons outside it stays at 11 and 10. The v1 sentence "no measurable difference"
stays as the first-sample result." The earlier draft sentence ("the engine's lines raised the
share of model reasons the ban confirms from 19 to 27") is withdrawn as a positive claim.

## Limits

One engine, one model family, one prompt, casual online games of January 2013; the answering sessions
are the same model family as the author of this report (recorded outside the repository). The test
grades a reason against this engine's gap, not chess truth or an annotator. No learner is tested.
The LINES session read its prompt file in two parts because the first read was cut off
(`DEVIATIONS.md`). The 56 pairs come from the same file as v1; a second source would need Maia-2 pairs.

## Reproduce

```
python research/active/rule_state/llm_reasons_v2.py grade \
  research/active/rule_state/llm_reasons_20261228/engine_result.json \
  research/active/rule_state/llm_reasons_v2_20261230/answers.json ENGINE \
  --output grade_result.json --jobs 4
```
ENGINE: `research/active/rule_state/build_castling_engine.py` on sf_16 (68e1e9b3) with
nn-5af11540bbfe.nnue. Tests: `python -m pytest research/active/rule_state/test_castling_llm_reasons_v2.py`.
