# Seeing the lines helps the model name a reason that holds (LLM reasons v2)

2026-12-30 (Claude). Program target: Search and planning, for the paper (XAI 2027 Sect. 6.8).
Preregistration [9502bf88](https://github.com/WhoSia/C3X/commit/9502bf88) (`research/active/rule_state/llm_reasons_v2.py`,
seal `llm_reasons_v2_SEAL.txt`), prompts and delivery addendum [6cdab6fd](https://github.com/WhoSia/C3X/commit/6cdab6fd),
answers stored before grading [4899de72](https://github.com/WhoSia/C3X/commit/4899de72).
Result files: `research/active/rule_state/llm_reasons_v2_20261230/`.

**New sentence.** A model shown Stockfish's two lines names a reason that the ban test confirms more
often than without them, and nearly all of the gain is the engine's own reason picked out of the
lines. "The commentary says Ke2 lets ...Rxd5 win the bishop; forbid ...Rxd5 and the advantage of
Rd1 goes, so the reason holds" is now a sentence a reader is more likely to get with the lines than
without, but not a reason the engine had not already found.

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
  McNemar p = 0.0386 < 0.05 with LINES-only > BLIND-only: the preregistered reading is **"lines help"**.
  LINES - BLIND +14.3 points, paired bootstrap [3.6, 26.8] (10,000, seed fixed in the rule file).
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

v1 said "no measurable difference" on 30 pairs (+20.0 [0.0, 40.0], power 0.37 for that effect). v2
had power 0.70 and finds a smaller effect, +14.3, above zero. That is not a contradiction: v1's
interval contained it.

## What the paper can say (Sect. 6.8)

"On 56 further pairs, preregistered after the first 30, the engine's lines raised the share of model
reasons the ban confirms from 19 to 27 (exact McNemar p = 0.039; +14.3 points [3.6, 26.8]); 7 of the
10 gains are the engine's own option read from the lines, and confirmed reasons outside the engine's
options did not increase (11 and 10)." The v1 sentence "no measurable difference" stays as the
first-sample result.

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
