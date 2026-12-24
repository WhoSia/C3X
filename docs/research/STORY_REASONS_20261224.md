# Reasons for quiet errors are not ready for the game story — 2026-12-24

Claude, base main 889f0097. Program target: Product. Nothing new to read yet. A
story still says of an error without a refuting move only where both lines end.

**Answer.** **HOLD**, and kept out of the product. In 24 master games only 30
errors had no refuting move, 40 were required. 12 of the 30 got a reason that
held to depth 20, but so did 3 of 17 random bans, more than the 10% allowed.

## Design

[story_reasons.py](../../research/active/dynamics/story_reasons.py), rules pushed
in 86bcd61d before any search on these games. A story reads its errors to depth
20, `why` works at 12 to 15. A reason counted only if the named move still
carries half of the gap at depths 18, 19 and 20.

| | Result | Needed |
|---|---|---|
| Used scenes (24 games, 75 scenes, 50 errors) | 30 | 40 |
| With a confirmed reason | 12, 40% [25, 58] | low end 20% |
| Random ban at the same place passes | 3 of 17, 18% | at most 10% |
| `why` prefers the played move | 0 | at most 5% |
| Extra time per game | 5 s | at most 90 s |
| Two games told twice | identical | |

## What it shows all the same (no rule was set for these)

- 14 of 17 reasons named at depths 12 to 15 still hold at 18 to 20. That is the
  first look at this question; 17 is few.
- 14 of the 30 errors are within the noise of `why`: they show only at greater
  depth. For a story, `why` would have to search as deep as the story does.

## Disclosures

The first launch stopped at a scene without the key "oversight"; one line was
fixed in 9f47c7f4 before any reason was computed, the rules did not change. The
late check has no noise band of its own, which may be why random bans pass; it
was not changed after the result.

## Next

The same question with `why` at depths 17 to 20, its noise measured there, and
about 60 fresh games. An hour and a half of searching.

Result file SHA-256
bc776a66e4c37cdd63bb1a4b6f9234d00ff3fc94aed7446d969cd52175dd76cd.
