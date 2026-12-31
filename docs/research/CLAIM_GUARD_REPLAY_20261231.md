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

## Follow-up: ply binding and pin square

Comparison preregistered in `research/active/rule_state/guard_before_after.py`,
result in `guard_before_after_result.json`. Same 172 sentences. "Before" is the
guard at c333dbf0; the tables above describe that version.

| Set | | SUPPORTED | REFUTED | OVERCLAIMED | UNVERIFIABLE: unmeasured | UNVERIFIABLE: other |
|---|---|---|---|---|---|---|
| v1 BLIND (30) | before | 3 | 21 | 0 | 0 | 6 |
| | after | 15 | 5 | 0 | 1 | 9 |
| v1 LINES (30) | before | 2 | 19 | 0 | 1 | 8 |
| | after | 9 | 5 | 0 | 3 | 13 |
| v2 BLIND (56) | before | 14 | 23 | 0 | 2 | 17 |
| | after | 24 | 11 | 0 | 2 | 19 |
| v2 LINES (56) | before | 14 | 21 | 1 | 1 | 19 |
| | after | 24 | 6 | 1 | 1 | 24 |
| All (172) | before | 33 | 84 | 1 | 4 | 50 |
| | after | 72 | 27 | 1 | 7 | 65 |

Changed sentences: 39 REFUTED to SUPPORTED, 18 REFUTED to UNVERIFIABLE. Refuted
claims fell from 101 to 28; 21 claims are now `PLY_UNBOUND`.

**Unmeasured.** None of the 172 sentences has an engine evaluation. SUPPORTED
means only that the board predicates hold, not that the reason is good. The
"unmeasured" column counts sentences with a claim that needs engine evidence.

**Pins.** The first report named one false positive. There were three with the
same cause: the first square of the sentence (often a move) was read as the
pinned square. Two are now SUPPORTED and one is `RELATIVE_PIN`.

**What the fix gives up.** A move that fits no ply after an earlier move is no
longer refuted, because a skipped reply or a threat looks the same. Some of
these are real inventions: in "Ke2 ..., so Black grabs the pawn with Bxg2" the
f3 knight blocks g2, and the guard now says only UNVERIFIABLE.

**Not checked.** The 27 sentences still REFUTED were not all read by hand. Some
look like keyword misattribution ("e4 takes the center" read as a capture). The
rules were designed on these sentences, so the numbers are not held out.

`polywdl_guard_replay.py` now gives the "after" verdicts; its stored result is
the c333dbf0 run.

## Follow-up 2: the 27 refuted sentences, read, and one illegal capture

Labels by Claude, one pass, not independent
([labels](../../research/active/rule_state/guard_refuted_labels_20261231.json)).

| label of a REFUTED sentence | n |
|---|---|
| guard false positive | 19 |
| ambiguous (half-open file called open, a plan stated as effect) | 7 |
| hallucination (`Rhe1` "opens the e-file", two pawns stay) | 1 |

False positives by cause: 9 read the idiom "takes" as a capture, 9 judged the
claim on the wrong move or ply, 1 did not count a rook move as development.

**Rule added.** `ILLEGAL_CAPTURE_IN_LINE`: the side to move "captures" a piece
that no piece of that type can legally take. Threats by the other side, quiet moves
and new alternatives are left UNVERIFIABLE.

| 172 sentences | SUPPORTED | REFUTED | OVERCLAIMED | UNVERIFIABLE (unmeasured) |
|---|---|---|---|---|
| before (ff92d420) | 72 | 27 | 1 | 72 (7) |
| after | 72 | 28 | 1 | 71 (7) |

One sentence moved (`Ke2 ... Bxg2`). The 19 false positives are unchanged and
none was added. The first run changed nothing (HOLD): the stored sentence has
"while ..., so ...", which counted as a contrast; the condition was narrowed
after seeing that, with the same PASS criteria
([result](../../research/active/rule_state/guard_label_check_result.json)).

**Limits.** The rule was designed on the only invented capture here, so it says
nothing about how many it catches elsewhere. Invented quiet moves stay
UNVERIFIABLE. No sentence has an engine evaluation.
