# What happens to the refuting reply after the better move — 2026-12-23

Claude, base main 1775aab6. Program target: Chess concepts (prevention). A
learner can now read a second half to the sentence: "f6 is worse because of d4;
**after Nf6 the same d4 costs White 70 cp**", or "cannot be played".

**Answer.** When a reply explains why B is worse, the better move A has dealt
with that reply in 48 of 62 cases, 77% [66, 87]: 24 times it is no longer
possible, 24 times it costs the opponent at least 50 cp at every depth. In 11 the
reply is still good and only its result differs. **MOSTLY.**

But that is not what makes it an explanation. Among replies that do *not*
explain the gap the share is 59 of 91, 65%. The difference, +13 points [-2, 26],
is **INCONCLUSIVE**. A different move often changes what the best reply is,
whether or not that reply is the reason.

## Design

[prevented_reply.py](../../research/active/rule_state/prevented_reply.py), rules
pushed in 1775aab6 before any search after the better move. 153 comparisons of
the two surveys, SF16, depths 12–15. The stored random reply counts as
"prevented by A" in 1 of 62 (limit 10%); first ten pairs repeated identically.

| After the better move the reply is | Explains (62) | Does not (91) |
|---|---|---|
| impossible | 24 | 24 |
| possible, costs 50 cp or more | 24 | 35 |
| still good | 11 | 15 |
| depths disagree | 3 | 17 |

## Consequences

- `why` states the fate of an explaining reply, measured in that position
  ([c3x_reason_check.py](../../product/c3x_reason_check.py), `fate`). It is a fact
  about this comparison and needs no average.
- The text does not say "A is good *because* it prevents d4". The study does not
  support that step.

## Limits

One engine, no history. "Impossible" is often trivial: the piece that would
have been captured has moved. Preventing a plan of several moves is another
question.
