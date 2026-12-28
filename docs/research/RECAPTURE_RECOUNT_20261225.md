# How many differences have a reason once recaptures no longer count — 2026-12-25

Preregistered 2026-12-25 in 203ce9f1 ([recapture_recount.py](../../research/active/rule_state/recapture_recount.py)) before this rerun; parent commit 4e4c4ba7 (rerun recorded on main c5a683f8).
Target: Search and planning. It corrects a published number: one checked move
explained 57 to 68% of separated comparisons, 59% over four samples, and 6 to 16% of
those reasons were recaptures, true but empty ([count](BETTER_MOVE_20261224.md)).
A learner loses a sentence such as "because of Qxd7, which takes back".

**Answer.** Without recaptures one checked move explains 510 of 998 separated comparisons in
the two largest samples, **51.1%** [48.0, 54.2], against 583 of 998, 58.4% [55.3, 61.4]
as published. Per sample: Bundesliga 52.5% (was 59.5%), national championships and clubs
49.3% (was 57.0%). Of the 583 named pairs, 84 had a recapture as the first explanation
tried; 11 of those found another reason among the same four families, and 73 are silent
now. Both published counts came back exactly, so the gate holds. The 59% may no longer
be printed.

## Test

[recapture_recount.py](../../research/active/rule_state/recapture_recount.py), rules and code
pushed in 203ce9f1 before any search. It calls the code of the two studies themselves —
[fresh_silences.py](../../research/active/rule_state/fresh_silences.py) for Bundesliga
(1,120 pairs) and [why_strong.py](../../research/active/rule_state/why_strong.py) for
national events (800 pairs) — with the same selection, sources, depths 12 to 15 and
silence test, and changes one thing: a NAMED pair whose reason is a recapture
(`c3x_reason_check.recapture`) is asked for its other proposals that are none.

Sources: rozim/ChessData `aaadf90e` (Bundesliga/`bl*.pgn`, 18 files;
Chessopolis.com `ITALY`, `IRISH`, `SWEDEN-A` with the SHA-256 of `why_strong.FILES`).
Engine: Stockfish 16 built from the pinned `sf_16` source (68e1e9b3) with the edits of
[build_castling_engine.py](../../research/active/rule_state/build_castling_engine.py) and the network
`nn-5af11540bbfe.nnue` (SHA-256 5af11540…); bench 2,593,605 and the capability probe pass.
The run machine had no gcc or make, so the same edits were compiled with zig c++ 0.17.1;
the old counts came back identically. Rows were run in four parallel single-thread sessions
and resumed from a per-row checkpoint; the recount, selection and analysis are the
repository's own functions (Bundesliga 28.1 min, national 22.6 min of clock time).

| Sample | Pairs | Explained before | Explained without recaptures | Share, Wilson 95% | Before |
|---|---|---|---|---|---|
| Bundesliga | 1,120 | 331 of 556 | 292 of 556 | 52.5% [48.4, 56.6] | 59.5% [55.4, 63.5] |
| National championships and clubs | 800 | 252 of 442 | 218 of 442 | 49.3% [44.7, 54.0] | 57.0% [52.4, 61.5] |
| Both | 1,920 | 583 of 998 | 510 of 998 | **51.1% [48.0, 54.2]** | 58.4% [55.3, 61.4] |

By group, both samples together:

| Group | Before | Without recaptures |
|---|---|---|
| ERROR (played move trails the best by 30–300 cp) | 296 of 453, 65.3% [60.8, 69.6] | 261 of 453, 57.6% [53.0, 62.1] |
| CLOSE (played best, leads the second by 15–300 cp) | 287 of 545, 52.7% [48.5, 56.8] | 249 of 545, 45.7% [41.6, 49.9] |

| Of 998 separated pairs | Both | Bundesliga | National |
|---|---|---|---|
| Explained before | 583 | 331 | 252 |
| First explanation a recapture | 84 | 43 | 41 |
| Another reason among the four families found instead | 11 | 4 | 7 |
| Explained without recaptures | 510 | 292 | 218 |
| Silent now | 73 | 39 | 34 |

The remaining rows are unchanged: NOISE 563 and 356, HOLD 1 and 2.
Gates: `reproduced` is true in both result files — the old rule gives NAMED 331 and SILENT 225
for Bundesliga, 252 and 190 for national, the published counts.

Result files, full rows with case, group, old and new verdict and the named move:
[recapture_recount_bundesliga_20261225.json](../../research/active/rule_state/recapture_recount_bundesliga_20261225.json)
SHA-256 `eccfae5eb2a5766324b048c70d18b9dd4cf3112ffebc593e9082d650d30aa4be`;
[recapture_recount_national_20261225.json](../../research/active/rule_state/recapture_recount_national_20261225.json)
SHA-256 `dd804506205eaefdabf3e20be2afa7fe7c5d02929111967d378dc288c6ad53e7`.

## What it means

- The 59% of the [Stage 0 ledger](PAPER_STAGE0_EVIDENCE_LEDGER_20261224.md) is replaced:
  on the two largest samples, 998 of the 1,151 comparisons, one forbidden move explains
  about half of clear differences, 51%. The two smaller samples were not recounted:
  online blitz (50 of 80, 62.5%) needs a private file that is not kept here, and tournaments
  since 1990 (50 of 73, 68.5%) had 3 of 50 recapture-only in the first two families
  ([count](BETTER_MOVE_20261224.md)), leaving at most 47 of 73. Counting those two as they
  stand, the four-sample figure would be at most 607 of 1,151, 52.7%.
- The product does not change: `why` and `story` already refuse a recapture as a reason
  ([BETTER_MOVE](BETTER_MOVE_20261224.md)). What changes is the share a paper may print.
- The 73 pairs that lost their reason may still get a weaker one from a later move or two
  replies ([FRESH_SILENCES](FRESH_SILENCES_20261224.md)); this recount did not look for it.

## Limits

- Only the two samples with public sources were recounted (998 of 1,151 pairs, 86.7%);
  the online and tournament samples keep their old numbers with the single known exception.
- "Another reason" is limited to the four families of `c3x_reason_check.proposals`; later
  moves and two replies are not tried, and no new kind of empty reason is checked.
- Same searches as the original studies: Stockfish 16 without game history, depths 12 to
  15, one position per game, Wilson intervals that treat pairs as independent.
- A recapture is `c3x_reason_check.recapture`: a capture on the square of the capture
  played immediately before it.

## Reading

Three of the 73 new silences and one rescued pair were read against their positions:
`0020d689…`, national ERROR, named only 24.fxe5, the pawn taking back the knight that had
just taken on e5; `0857d7f7…`, Bundesliga ERROR, named only 50.gxf4, taking back the pawn
that had taken on f4; `04167aa3…`, Bundesliga CLOSE, first named the recapture 15.Bxd4,
but the follow-up dxc4 at ply 2 of the better line still explains the pair, so it stays
named. No learner text is changed.
