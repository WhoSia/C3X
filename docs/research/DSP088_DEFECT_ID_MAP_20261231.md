# DSP-088 defect ID map: issue #6 list and the C3X round 1 report

2026-12-31. Resolves the F-17 and F-18 collision between two defect lists for the same
manuscript (`XAI2027_DRAFT9_REV2_LNCS_ANON.tex`, sha256 `cea175de…29ee`).

## One ID set

The shared ID set is the issue #6 comment list in WhoSia/dispatch-hub: round 1 comment
8221998887 (F-01 and F-02 FATAL, F-03 to F-12 MAJOR, F-13 to F-16 MINOR) and round 2
comment 8223712843 (F-17 and F-18 MAJOR). Counts: 2 FATAL, 12 MAJOR, 4 MINOR.
`WhoSia/dispatch-hub` `reports/adversarial_loop_20261230/LOOP_STATE.json` and ticket
DSP-088 use these numbers; a bare F-nn in this repository means this list.

The C3X round 1 report files (`docs/research/adversarial_loop_20261230/`: FALSIFY_REPORT.md,
FALSIFY_LEDGER.json, LOOP_STATE.json, EXPERIMENT_QUEUE.json, CONTEXT_LOADED.json;
formerly under `reports/`) reorganised the same round 1 review into 0 FATAL, 10 MAJOR,
8 MINOR and numbered it F-01 to F-18. Those rows are written C3X-Fnn here. The digits
are the only thing the two lists share: C3X-F01 to C3X-F18 name different findings,
and severities differ too (for example C3X-F01 and C3X-F02 are MAJOR there, FATAL in
the issue #6 list).

## The collision

| ID | issue #6 list (shared) | C3X report list |
|---|---|---|
| F-17 | round 2, MAJOR: 7 of the 10 gains copy the engine candidate (answer leakage); candidate-free 11 against 10, p = 1.0 | C3X-F17, MINOR: the 225-pair silence denominator is stale after the recount (264) |
| F-18 | round 2, MAJOR: n = 30 (p = 0.11) to n = 56 (p = 0.039) sequential look; one flipped pair moves p to 0.065 | C3X-F18, MINOR: 133 misses exceed the 97 non-local reasons, so at least 36 misses are local |

## Crosswalk: issue #6 ID to C3X report row

| issue #6 | sev | finding | C3X row |
|---|---|---|---|
| F-01 | FATAL | 205 of 223 "true" is scored by the same ban definition as the test | C3X-F01 (part) |
| F-02 | FATAL | 510 of 998 has no calibrated null | C3X-F02, C3X-F08 (part) |
| F-03 | MAJOR | 97 of 223 persistent reasons not local; 223 of 444 candidates (50.2%) | C3X-F01 (part), C3X-F18 (part) |
| F-04 | MAJOR | two-line rule equivalence threshold undefined; unmatched compute | C3X-F09 (part) |
| F-05 | MAJOR | Corollary 1 converse not shown (gap > 0 does not imply local) | C3X-F09 (part) |
| F-06 | MAJOR | Proposition 1 and Corollary 1 are two-outcome; all real-game results use centipawns | C3X-F09 (part) |
| F-07 | MAJOR | a ban can make a stalemate the original game never reaches | none |
| F-08 | MAJOR | self-agreement 149 of 169 (0.88); flip rate unmeasured | C3X-F05 |
| F-09 | MAJOR | retention 99 of 114 is conditional on the same preferred move | C3X-F03 |
| F-10 | MAJOR | motivating example is one position; Table 1 archived; b3 at depth 12 only | C3X-F10 |
| F-11 | MAJOR | §6.8 grades the named move only (Turpin gap); model and prompt undisclosed | C3X-F06 |
| F-12 | MAJOR | bishop-pair numbers sit only in Limitations | none |
| F-13 | MINOR | "stands even if smaller" contradicts "holds only if" | none |
| F-14 | MINOR | denominator 687 to 655 to 676; 11 unclear undefined | none |
| F-15 | MINOR | 71 of 1,008 printed with 90 of 1,008's 8.9% | C3X-F04 |
| F-16 | MINOR | rule strengthened after sample 1; anon commits unresolved | C3X-F11 |
| F-17 | MAJOR | round 2: 7 of 10 gains copy the engine candidate; candidate-free 11 against 10, p = 1.0 | none (collides with C3X-F17) |
| F-18 | MAJOR | round 2: n = 30 to n = 56 sequential look; one pair moves p to 0.065 or 0.092 | none (collides with C3X-F18) |

## C3X report rows with no issue #6 counterpart

| C3X row | sev | finding |
|---|---|---|
| C3X-F07 | MAJOR | Wilson intervals treat every comparison as independent (clustering) |
| C3X-F12 | MINOR | reproduce.py manifest pins no strong-control, LLM or mistake-run file |
| C3X-F13 | MINOR | 33 unnamed pairs: 160 pairs, 147 separated and 138 named leave 9 or 22 |
| C3X-F14 | MINOR | Wilson interval ends for 149/169, 99/135 and 60/103 recomputed by 0.01 |
| C3X-F15 | MINOR | Fig. 1 FEN halfmove clock "4 17" against the rerun recipe "0 17" |
| C3X-F16 | MINOR | "six strong engines from three families" counts two builds per family |
| C3X-F17 | MINOR | 225-pair silence denominator is stale after the recount (264) |
| C3X-F18 | MINOR | 133 misses exceed the 97 non-local reasons (at least 36 local misses) |

## Rules of use

1. A bare F-nn is the issue #6 list. Write C3X-Fnn for the C3X report rows; never cite
   a C3X row as a bare F-nn.
2. Severity follows the issue #6 list when a finding sits in both lists; they disagree
   on F-01/F-02 (FATAL there, MAJOR here) and number several shared findings
   differently (F-15 against C3X-F04, F-16 against C3X-F11, F-09 against C3X-F03).
3. The issue #6 list stays at F-01 to F-18 (2 FATAL, 12 MAJOR, 4 MINOR). C3X-only
   rows remain report-only and are not renumbered into it.
