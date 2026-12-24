# What a mistake runs into, and what the better move does about it — 2026-12-24

Claude, base main 6918dc6a. Target: Product. What a learner can read now in `story`:

> 25.Rb1 runs into **...Nxd3**. After 25.Bf1 the bishop has left d3 and cannot be taken.
> 26.Bc1 allows **...Bd4**. After 26.h3 the pawn hits the knight on g4: no time for it, hxg4.
> 12...Nc4 runs into **g4**. After 12...h5 the pawn guards g4 and takes there.

**Correction first: an eighth of our "reasons" were recaptures.** The survey below
passed every rule fixed in advance, and then its sentences were read. "Nxd7 runs
into Qxd7, which takes an unguarded knight" is the rest of a trade. Without the
recapture one side wins a piece for nothing, so forbidding it closes any gap. The
random control, the strong control, Stockfish 17.1 and the exact endings all let it
through, because it is *true*; it is only empty. Counted again on older samples:

| Sample | Explained as reported | Only by a recapture |
|---|---|---|
| Two rules, 250 pairs | 133 | 16 |
| Tournaments, 73 pairs (first two families) | 48 | 3 |
| National events, one told reason for each of 252 | 252 | 41 |

In the national sample only the told reason is stored, so 41 is an upper bound.
The shares of 57 to 68% in the ledger are therefore too high, by 6 to 16% of
their value here; the national sample falls from 57% to between 48 and 57%. The
online and Bundesliga files keep no positions or lines here to count; the paper may
not print 59% until they are counted. `why`, `story` and the new module no longer call a
recapture a reason.

## What was built

[c3x_better_move.py](../../product/c3x_better_move.py), columns 3 and 6 of the
[guide](../reference/COMMENTARY_GUIDE.md):

1. Candidates: the opponent's four best replies to the mistake, and his best
   replies to the other good moves, "what he wants anyway".
2. Each is forbidden and both moves are searched again.
3. The rules of chess say what the better move does about it: guards the square,
   closes the way, takes the piece, moves the target away, or makes a threat that
   leaves no time. A guard that stood there after the mistake too is not mentioned.

`story` uses it where a mistake had no named refutation. Where two lines end alike
and nothing is found, it now says so instead of reciting both.

## Survey

[better_move_survey.py](../../research/active/dynamics/better_move_survey.py),
rules pushed in 8a627db1, one change of the module in 6918dc6a, both before the
run. 160 played mistakes of British tournaments; 114 separated.

| Of 114 | As registered | Without recaptures (after reading) |
|---|---|---|
| The first reply explains | 65 | |
| One of the tried replies explains | 73, 64% [55, 72] | 67, 59% [50, 67] |
| And the board shows what the better move does | 53, 46% [38, 56] | 48, 42% [33, 51] |
| As many untested replies: one explains | 7, 6% [3, 12] | 7 |
| Stockfish 17.1 confirms the told reply | 43 of 55, 78% [66, 87] | 37 of 46, 80% [67, 89] |

Verdicts as registered: **TRUST** and **USEFUL**. The limits also hold for the right column.
Gates pass: both `bench` numbers, both engines can forbid, three pairs repeated.

## What reading showed besides

- 24 of 67 texts have only the first half, such as "17...Bh6 allows d5". What d5
  *does* is missing. Another session registered exactly this
  ([refutation_words.py](../../research/active/dynamics/refutation_words.py)).
- "Runs into" was said of quiet replies; now only of captures, checks and named motifs.
- Playing on "naturally", the side that erred moving at depth 5, was tried by hand on
  24 pairs: it falls as often after the better move (6 and 6). Dropped.

## Limits

One engine family. That the better move stops a reply is a fact of the board, not a
proof that this is why it is better. Masters' mistakes of 50 to 300 cp only. Nobody has
judged the sentences but their author.
Result file SHA-256 5478d7de80f19c3ef4832f083abb9bb5ba85594d7828d112ccce211aa467a818.

## Against exact truth

[better_move_truth.py](../../research/active/rule_state/better_move_truth.py), rules
pushed in dd8b2eb4 before any search of these pairs. King and pawn against king, 120
new pairs, 109 used; which replies are reasons is known for every legal reply.

| | |
|---|---|
| Pairs with a true reply: found by the new module | 61 of 72, 85% |
| Found by the engine's first reply alone | 38 of 72, 53% |
| Gain | +32 points [22, 43], **BETTER** |
| Told replies that are true | 61 of 64, 95% [87, 98], **UNCLEAR** (90% was asked) |
| Chance: true among all legal replies | 83 of 740, 11% |

Two of the three errors compare b8=R with b8=B, one a winning move with a slower
engine line. The sentences are those of an endgame book, for `8/8/8/1K6/4k3/8/2P5/8 w`:
"Kc6 allows Kd4; after Kc5 the king guards d4 and the other king cannot get there."
In 46 of 64 the board shows no such fact, and only the first half is said.
Result file SHA-256 136088cc6c2e4813b3f4c2bbe014d590e542168e5cb4e113d80087d22bb49e1e.

## Lesson for the method

Read thirty sentences before believing a share. This is now step 6 of the guide's
working order, and it comes before the product step.
