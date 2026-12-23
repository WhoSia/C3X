# A checked sentence: "this depends on being able to castle" — 2026-12-23

Claude, base main f8d8ca66. Product follow-up of the
[castling mechanism](CASTLING_MECHANISM_20261223.md), tested on new positions.

**Answer.** The check works on fresh positions. In 96 measurable positions, 18
of 286 castling rights shift a comparison of two non-castling moves beyond
noise. Blocking the castling move leaves 2.5% of the shift [-4.9, 11.1].
Blocking a different castling right leaves 97% [79, 111]. The sentence is
issued for 17 of the 18 and never for the wrong wing (0 of 17).

## What was built

[c3x_castling_claim.py](../../product/c3x_castling_claim.py), CLI operation
`castling`. For each castling right in the position it compares three worlds
over depths 14–18: as it is, without the right, and with the castling move
blocked. "This comparison depends on White castling kingside" is written only
if removing the right shifts the gap beyond measured noise at every depth and
blocking the move removes the shift. Otherwise the reason for withholding is
given. It needs a modified Stockfish 16
([builder](../../research/active/rule_state/build_castling_engine.py)); a stock
engine is detected by perft and refused.

The noise band differs from the earlier ladder: the free search is limited to
non-castling moves, so positions where castling is best can be measured, and
positions with fewer than four rights are supported.

## Test

[castling_claim_fresh.py](../../research/active/rule_state/castling_claim_fresh.py),
rules pushed in 18720f25 before any search. 120 positions from games not used
by the earlier ladder: around the first castling (four rights) and around the
second (one side already castled).

| Gate | Result |
|---|---|
| `bench`; perft with nothing, K, KQ blocked | 2,593,605; 43 / 42 / 41 |
| Five positions repeated | identical |

| Rule | Result | Verdict |
|---|---|---|
| V clock placebos that pass the first stage | 0 of 288 | BAND_VALID |
| N shift kept when its castling move is blocked | 2.5% [-4.9, 11.1], 18 edges, 17 positions | REPLICATED |
| W shift kept when another right is blocked | 96.6% [78.7, 111.0], 17 edges, 16 positions | BLOCK_IS_SPECIFIC |

| Position | Measured | Rights | Beyond noise | Sentence issued |
|---|---|---|---|---|
| before first castling | 23 of 30 | 92 | 6 | 5 |
| two plies earlier | 26 of 30 | 104 | 4 | 4 |
| before second castling | 21 of 30 | 40 | 3 | 3 |
| two plies earlier | 26 of 30 | 50 | 5 | 5 |

## Consequences

- The mechanism result was not an artefact of one exposed set or of any engine
  edit disturbing large shifts: the wrong-wing control was missing before.
- The sentence is rare (6% of rights). Its absence means "not shown beyond
  noise", not "castling does not matter".
- None of the 18 reverses a preference beyond noise. The sentence speaks of
  the size of the difference, not of a changed best move.

## Limits

SF16 only, depths 14–18, no game history, one week of mostly online blitz.
18 edges are few; W rests on 17. 24 of 120 positions could not be measured.
The check takes about a minute per position. It does not say why castling
helps or that a person should castle.

Disclosures: the preregistration commit carried one failing test fixture,
fixed in a9dd593b before any result was seen. The first run was killed by
an environment restart after all 120 positions but before anything was saved;
only measured/held status lines were seen. It was repeated from the start with a checkpoint
(95c897b2), rules and positions unchanged.

## Next

The same check in the comparison report for other options that can be blocked
in the engine, such as a specific pawn break.
