# Paper mainline, Stages 3 and 4: the numbers, what fails, and what is not claimed — 2026-12-24

> **Corrected the same day:** 12 to 16% of the named reasons in two samples are
> recaptures, which are true and say nothing ([count](BETTER_MOVE_20261224.md)). The 59% may
> not be printed before all four samples are counted without them. The control that
> was missing, an unrelated move as strong as the reason, is [there](STRONG_CONTROL_20261224.md): 6 of 90 against 34.
>
> **Recounted 2026-12-25:** the two largest samples without recaptures give 510 of 998
> separated comparisons, 51.1% [48.0, 54.2], against 58.4% as counted
> ([recount](RECAPTURE_RECOUNT_20261225.md)). The 59% of the Stage 0 snapshot is
> superseded; the online and tournament samples were not recounted.

Claude, base main 930b78d8. Paper mainline Stage 3, and Stage 4 in its reduced
form. Targets: Search and planning, Chess concepts. What a learner can read:
nothing new; this fixes what the paper may say about learners, which is nothing.

**Answer.** 31 counts that the reports claim come out equal when they are counted
again from the stored scores, without the product's code. Stage 3 has two open
points (below). Stage 4 is settled in its reduced form: no learner, and the text
for that is written here.

## Run it again

`python research/paper_mainline/reproduce.py FOLDER` with the ten result files of
the [manifest](../../research/paper_mainline/manifest.json), unpacked. It refuses a
file with another SHA-256, counts, and compares with the committed
[counts](../../research/paper_mainline/tables/COUNTS.md) and
[ablation](../../research/paper_mainline/tables/ABLATION.md). Seconds, no engine.
The searches take hours with the runners named in the manifest: the three largest
surveys each needed 31 to 38 minutes on two threads for their first part alone.
Both patched engines, built again today, have the hashes stored in the files.

Taken as stored, not counted again: 17.1's verdicts in the three older files,
which keep shares instead of centipawns; the exact results of the endings; the pairs within noise of two samples. Test intervals are Wilson; the
reports used the bootstrap, so ends differ by a few points.

## What each part of the evidence carries

| Taken away | What remains | What is lost |
|---|---|---|
| The test itself: name the proposed move always | 134 of 294 right in the solved ending, 46% | the method; with it 126 of 127 |
| "At every depth": the last depth is enough | 121 of 153 explained instead of 100 | 23 of 305 random moves would be named, not 3 |
| "Half": two thirds may stay | 111 of 153 | 9 random moves instead of 3; the ending does not change |
| "Half": only a third may stay | 84 of 153 | coverage, not correctness |
| The noise band on the change | 102 of 153 | almost nothing here: half at every depth already asks for more |
| The ban: compare two lines | 111 of 250 pairs, not 133 | 65% instead of 87% kept by the second engine ([test](PAPER_CHEAPER_RULES_20261224.md)) |
| One move: forbid a whole aim | 65 of 73 | the control explains 33 |
| The solved ending | all of the rest | the only check that asks no engine for the truth |
| The second engine | all of the rest | the answer to "a quirk of one engine" |
| Later moves and second replies | 331 of 556 | 106 reasons, the weaker kind: 13% of these silences also get one from random moves |

The rows on the rule were chosen after the results. They show that the numbers
do not hang on the exact threshold, and that asking at every depth does.

## Failures that stand in the paper

Numbers and sources by id in the [ledger](PAPER_STAGE0_EVIDENCE_LEDGER_20261224.md).
The ledger's table of 28 failed rows goes into the supplement whole.

| What was tried | Result | Id |
|---|---|---|
| Reasons for quiet errors in game stories | HOLD: 30 scenes, 40 needed; 3 of 17 random bans pass, 10% allowed | F1 |
| Reply and follow-up forbidden together | INCONCLUSIVE: 48, control 36 | F2 |
| Saying that a move stops something | HOLD: two solved cases | F3 |
| Forbidding whole aims | INCONCLUSIVE; the control names a reason too often | F4 |
| Castling and pawn breaks as sources | castling 1 of 80, breaks add none | F5 |
| "Good because it prevents the reply" | INCONCLUSIVE: +13 points [-2, 26] | F6 |
| Stockfish 18 and 19 | not run, networks out of reach | F7 |
| Agreement with two annotators | HOLD: its control failed | F8 |
| Sentences about the end of a line | 8 of 47 wrong in the published games; a losing move withdrawn | F10 |
| First count of coverage | 56 of 80, withdrawn for 50 | D1 |
| "Right" in the ending | 111 of 205, not all, if the move must come at once | [test](PAPER_CHEAPER_RULES_20261224.md) |

## Where the positions come from

| Sample | Read before by C3X? |
|---|---|
| Online blitz, one week | yes, the same file served six studies |
| Tournaments since 1990; Bundesliga 1980 to 2009; national events; Canada and Croatia 1992 to 1995 | no, each read once for the test named |
| Pawn endings | four sets by number, none searched twice |

None of the older exposed cohorts (B/C, July, September) is in the paper. Pairs
are compared at equal depth and equal width only. One internal unit added to an
evaluation changes 17 to 20% of best moves at depth 14 (S12); that is why the
paper speaks of gaps beyond a measured band and never of a changed best move.

## Stage 4: no learner

Chosen: the reduced form, by the user's decision of 2026-12-23. Text for the
paper's limits, to be used as it stands:

> No human learner took part. The explanations were tested against a solved
> ending, against a second engine and on games not used before. Whether they help
> anyone to understand or to play better was not tested, and nothing here should
> be read as evidence that they do.

| Check in place of a learner | In the bundle |
|---|---|
| Solved ending | yes |
| Second engine | yes, first pass, second pass, both rules |
| Fresh positions, rules fixed before | yes, 477 pairs of the last test |
| Two annotators | no: held, and it concerns scenes, not reasons. If mentioned, "agreement with two annotators", never "learners" |

Words that may not carry a claim: teaches, helps to learn, improves
understanding, instructive, players will see. In their place: tested reason,
holds in a second engine, true in the solved ending, fits the played mistakes.

## Exit gates

| Gate | State |
|---|---|
| Tables from one command | yes |
| Every number of the paper equal to the bundle | no paper yet; the check of the draft is Stage 5 |
| Intervals tested at 0 of 0, 0 of n, n of n | yes |
| Ablation and failure tables | yes |
| `verify_local.py --mode full` | in the ledger section of this session |
| Noise floor measured again | **open**: the ban against its own repeat is new (149 of 169); the 17 to 20% is quoted, not repeated |
| Numbers that cannot be made again | **open**: the three kinds "taken as stored" above |
| Stage 4: choice recorded, three of four checks, limits written | yes |

## Next

Stage 5: a first draft for XAI 2027 (due 2027-02-01), after the user has said how
much of the text an agent may write
([outlets](PAPER_TARGET_VENUES_20261224.md)). Then ten questions from a reader
who has not seen the work being done.
