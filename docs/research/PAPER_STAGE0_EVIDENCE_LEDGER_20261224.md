# Paper mainline, Stage 0: what the 47 reports support — 2026-12-24

Claude, base main daf471ed. Paper mainline Stage 0
([workflow](../reference/PAPER_MAINLINE_WORKFLOW.md)). Target: all seven, none
promoted. What a learner can read: nothing new; two shares told too well are
corrected.

**Answer.** All 47 dated reports are in one [ledger](../../research/paper_mainline/claim_ledger.json):
67 claims, five of them candidates for the paper. Every number, interval,
control and label is matched against its report by a
[script](../../scripts/paper_mainline/check_claim_ledger.py). Of 16
contradictions 12 are settled by a later report and four stay open.

## What the inventory found

1. **A fourth sample was left out.** "One checked move is the reason in 60 to 68%
   of clear differences" came from three samples. The
   [purposes test](WHY_STRONG_20261224.md) holds a fourth, with the same families:
   252 of 442, 57.0% [52.4, 61.5]. No report states that share. All four:

   | Sample | Explained | Share, Wilson 95% |
   |---|---|---|
   | Online blitz | 50 of 80 | 62.5% [51.5, 72.3] |
   | Tournaments since 1990 | 50 of 73 | 68.5% [57.1, 78.0] |
   | Bundesliga | 331 of 556 | 59.5% [55.4, 63.5] |
   | National championships and clubs | 252 of 442 | 57.0% [52.4, 61.5] |
   | All | 683 of 1151 | 59.3% [56.5, 62.1] |

   The spread is no more than chance (chi-squared 3.9 on 3 degrees of freedom). The
   paper must say 59%, not "up to 68%".
2. **"45% within noise" is one end of a range.** 68 of 150, 356 of 800 and 563 of
   1120 give 45.3%, 44.5% and 50.3%.
3. **Two reports name the wrong preregistration commit.**
   [KPK](KPK_TRUTH_20261223.md) cites 932da487, [prevention](PREVENTED_REPLY_20261223.md)
   cites 1775aab6. Both are the commits before; neither holds any code of the
   test. The rules are in caaea94d and d19be28d. Both precede the results, and
   the rule texts have not changed since, so the verdicts stand. A reader who
   followed the citation would have found no rules.
4. **The 137 of 138 includes the controls.** 11 of the named moves were random
   ones that happened to be right. Without them the reply and the follow-up are
   right 126 of 127 times and 126 of 134 true ones are found. The registered
   count is unchanged; the paper should show both.
5. **Two core shares have no interval of their own**: 106 of 225 and 133 of 252
   are unions of parts that were tested separately. The share in P3 was reported
   without a verdict rule. The [recount](../../research/paper_mainline/tables/COUNTS.md)
   gives 47.1% [40.7, 53.6] and 52.8% [46.6, 58.9].

The table in 1 and the numbers in 4 are arithmetic on printed counts, made after
the ledger was filled: exploratory.

## Corrections to the planning papers

- The [diagnosis](PAPER_MAINLINE_DIAGNOSIS_20261224.md) says the 133 statements
  are of three kinds. They are of two; STOPS is not among them.
- It and the workflow quote 932da487 for KPK (see 3), and "ADD" where the
  reports say ADDS. The workflow calls quiet errors "eliminated"; the report says HOLD.
- `paper/` is closed to new files by the layout policy. A draft needs
  `docs/research/` or an explicit approval of the path.

## Exit gate

| Gate | State |
|---|---|
| 47 of 47 reports mapped | yes; one has no measurement |
| Core rows match their reports by machine | yes, 5 of 5 |
| Repeats, contradictions and withdrawals listed | yes; open ones give a reason |
| At most five core candidates | five |
| `verify_local.py --mode full` | pass: product 443, inspector 161, rule state 109, solved endings 6, JavaScript 21, ledger 6; no failure, no skip |

Result files of all core rows are on Drive, none in the repository.

## How the check works, and its limits

Rules were pushed in 4d80f907 before the ledger existed. Each rule has a wrong
ledger that must be refused. First run: eight failures. Four were quotes that did
not cover a number, one was this file not yet written, and three were an error of
the tool: it compared a preregistration with the first commit of the report,
though the section was added later. It now looks for the commit in which the
quoted result first appears.

The check proves copying, not truth. It cannot tell that a quoted number belongs
to another sentence, and the classes (core, support, failed) are judgement. The
309 files in `c3x/receipts/` belong to older work; no row's result file is among them.

## Ledger

### Core candidates

| Id | Claim | Target | Report | n | Interval | Control | Labels | Rules before run | Result file | Relation |
|---|---|---|---|---|---|---|---|---|---|---|
| P1 | In king and pawn against king, a named reason agrees with the solved game 137 times of 138 | Chess concepts | [KPK_TRUTH](KPK_TRUTH_20261223.md) | 160 comparisons of a move that keeps the best result with one that spoils it | 99.3% [97.7, 100] | 76 of 138, 55% [47, 63] | TRUSTED, COMPLETE | caaea94d | [Drive](https://drive.google.com/file/d/1scceo1QHsb_mUxlMDPjys6PN9TM688X2/view) | report cites 932da487, which holds no code of this test; the counts include 11 random moves that were named and right; right means that the move is missing for the whole line, see PAPER_CHEAPER_RULES_20261224 |
| P2 | Where SF17.1 agrees with SF16 on the move, SF16's reason is also its reason in 51 of 61 comparisons, and SF17.1 prefers the opposite move in none of 153 | Search and planning | [SECOND_ENGINE](SECOND_ENGINE_20261223.md) | 153 comparisons that Stockfish 16 separates | 84% [74, 92] | A random move of the same comparison is one in 0 of 61 | TRANSFERS | 76ec7e9a | [Drive](https://drive.google.com/file/d/12me1wWa8MLrdAJJwq1QOzVWlXHcMW9qf/view) | - |
| P3 | In tournament games one checked move explains 50 of 73 comparisons that differ beyond noise | Search and planning | [AIM_COVERAGE](AIM_COVERAGE_20261223.md) | 73 of 150 | 50 (68%) [58, 79] | / Random reply or follow-up explains / 3 of 160 / 0 of 145 / | none | 0680e691 | [Drive](https://drive.google.com/file/d/1j8Hs1JVN7fJa8RCBRoF_7LMevua1TaIi/view) | share reported without a verdict rule; the rule C of the first survey was judged by the old average rule |
| P4 | Later moves and second replies explain 106 of 225 comparisons without an early reason, their random controls 29 | Search and planning | [FRESH_SILENCES](FRESH_SILENCES_20261224.md) | In 225 comparisons without a reason | +24 points [18, 30] | Equal bans on random moves explain 13 and 16 | ADDS | 18184e36 | [Drive](https://drive.google.com/file/d/1k6d_ayvMDVoLiZqibknhhg2cmpfkpsqK/view) | the union has no interval of its own |
| P5 | For 133 of 252 named moves a checked statement says what the move wins or threatens | Chess concepts | [WHY_STRONG](WHY_STRONG_20261224.md) | 252 with a reason, 190 silent | +27 points [19, 35] | 10 of 231 | ADDS | 894de324 | [Drive](https://drive.google.com/file/d/1HLU8gbfH1nGnk51UQGnlkcRWVO1RougF/view) | the union has no interval of its own; STOPS is not in the 133 |

### Support

| Id | Claim | Target | Report | n | Interval | Control | Labels | Rules before run | Result file | Relation |
|---|---|---|---|---|---|---|---|---|---|---|
| S1 | By the rule that asks for half the gap at every depth, 50 of 80 online comparisons are explained | Product | [STORY_END_AUDIT](STORY_END_AUDIT_20261223.md) | 80 separated pairs | 50 (62.5%) [51, 74] | / Random reply / random follow-up / 3 / 3 / 2 / 1 / | none | none stated | [Drive](https://drive.google.com/file/d/16yYBQ3arksYuWZwwd4fkclE7HgEeLIqL/view) | recount made after the first result |
| S2 | The four early families explain 331 of 556 separated comparisons; with later moves and second replies 437 | Search and planning | [FRESH_SILENCES](FRESH_SILENCES_20261224.md) | 1120 comparisons | none stated | none stated | none | 18184e36 | [Drive](https://drive.google.com/file/d/1k6d_ayvMDVoLiZqibknhhg2cmpfkpsqK/view) | no interval, no control for this share |
| S3 | SF17.1 keeps later-move reasons in 30 of 39 cases and two-reply reasons in 31 of 43 | Search and planning | [FRESH_SILENCES](FRESH_SILENCES_20261224.md) | 17.1 prefers the same move in 67, the opposite one in none | 77% [62, 90] | 5 of 201 clock placebos named | TRANSFERS | cbcedff5 | [Drive](https://drive.google.com/file/d/1ha38_1L4AR3Jg_b-dfAyabKONzm9jG8X/view) | - |
| S4 | SF17.1 keeps a stated gain in 43 of 52 cases and a stated threat in 33 of 40 | Chess concepts | [WHY_STRONG](WHY_STRONG_20261224.md) | Of the 133 pairs it prefers the same move in 90 | 83% [69, 94] | 2 of 270 clock placebos named | TRANSFERS | 8a1fbae2 | [Drive](https://drive.google.com/file/d/1HGiWYBDefBk66aI230uBlMz6fusEwrk4/view) | - |
| S5 | In amateur and national championship games 356 of 800 comparisons lie within noise; an early reason exists for 252 and none for 190 | Chess concepts | [WHY_STRONG](WHY_STRONG_20261224.md) | 800 comparisons | none stated | none stated | none | 894de324 | [Drive](https://drive.google.com/file/d/1HLU8gbfH1nGnk51UQGnlkcRWVO1RougF/view) | fourth coverage sample, 252 of 442, not stated as a share in the report |
| S6 | The better move has dealt with the explaining reply in 48 of 62 cases | Chess concepts | [PREVENTED_REPLY](PREVENTED_REPLY_20261223.md) | 153 comparisons of the two surveys | 77% [66, 87] | 59 of 91, 65% | MOSTLY | d19be28d | [Drive](https://drive.google.com/file/d/12me1wWa8MLrdAJJwq1QOzVWlXHcMW9qf/view) | report cites 1775aab6, which holds no code of this test |
| S7 | 212 of 266 played mistakes are still mistakes at depth 20 | Human transfer | [MISTAKES_AT_20](MISTAKES_AT_20_20261223.md) | All 266 mistakes, their 206 controls and 200 moves called sound | 80% [75, 85] | 3 unplayed ones of 161 | PARTLY, HOLDS | 1e6d6193 | [Drive](https://drive.google.com/file/d/1IVoI0uA81wDRWfeGeSXKprdDQR-Jj-nf/view) | - |
| S8 | A full story fits 26 of 106 played mistakes and 4 equally bad unplayed moves; 27 and 7 of 100 on other masters | Human transfer | [HUMAN_IDEAS](HUMAN_IDEAS_20261223.md) | 141 played moves were mistakes | +21 [12, 30] | 4 of 106 equally bad moves | HUMAN_STORY, PARTIAL | e6ad575e | [Drive](https://drive.google.com/file/d/11-vRTd61DPLNLx5pirEUabZpciCgSy_z/view) | - |
| S9 | The castling sentence was issued for 17 of 18 shifts and never for the wrong wing | Product | [CASTLING_CLAIM](CASTLING_CLAIM_20261223.md) | In 96 measurable positions | 2.5% [-4.9, 11.1] | 96.6% [78.7, 111.0] | REPLICATED, BLOCK_IS_SPECIFIC | 18720f25 | [Drive](https://drive.google.com/file/d/1T5ktRN5JL-8ZWdkuWxOdvJJ4qLITwmtm/view) | - |
| S10 | 47 of 832 single-right edges pass the noise gate and none of 416 placebo edges | Search and planning | [CASTLING_DECISION_LADDER](CASTLING_DECISION_LADDER_20261223.md) | 26 of 40 | +5.6 points [2.9, 8.8] | 0 of 416 | GATE_VALID, RIGHTS_DETECTED | 737bbf48 | [Drive](https://drive.google.com/file/d/1W-HSxPHcpQbF7MSvQ3LNGsL0H2mB03zi/view) | - |
| S11 | With the castling move never generated 6.5% of the shift remains | Search and planning | [CASTLING_MECHANISM](CASTLING_MECHANISM_20261223.md) | 47/47 edges | [-0.1%, 14.9%] | 0 of 47 edges change | CASTLING_MOVE_NECESSARY | cb82197f | [Drive](https://drive.google.com/file/d/13k8m6En-1aHi_Pgzk8Jf4NysTu2uzqPR/view) | - |
| S12 | One internal unit changes 17–20% of best moves at depth 14 | Search and planning | [FROZEN_EVAL_FRESH_ROOTS](FROZEN_EVAL_FRESH_ROOTS_20261223.md) | 2400 games from one week of TWIC | none stated | +1 19.5%, -1 16.9% | EQUIVALENT | 9dddaf0f | [Drive](https://drive.google.com/file/d/1ZZgp6b9mF9FRe_8a_bsaELHdZeItDpdW/view) | the noise floor |
| S13 | A one-unit nudge of one child flips 7.3% of best moves; borrowed doses flip about as many as the channel's own | Circuits | [CHANNEL_FLIP_FLOOR](CHANNEL_FLIP_FLOOR_20261223.md) | 315 R82B roots | +10.5 [7.2, 13.9] | 15.1 / 14.8 / 14.9% | ABOVE_FLOOR, EQUIVALENT, INCONCLUSIVE, NOT_ABOVE_FLOOR | f4c6165d | [Drive](https://drive.google.com/file/d/1-nVSyJdh93rC5QAscg5z_hVla6fprU_s/view) | - |
| S14 | The rebuilt network equals the native engine on 1061 of 1061 archived traces | Exact computation | [NATIVE_NNUE_PARITY_AND_FROZEN_SIBLING_EVALS](NATIVE_NNUE_PARITY_AND_FROZEN_SIBLING_EVALS_20261223.md) | 1061/1061 | none stated | 325 / 1061 / 1061 / 1061 traces | PASS, SUPPORTED | 2a7d1647 | none cited | - |
| S15 | Doubling costs 27 and 28 cp in two sets of games, a neighbour is worth 17 and 17 | Mechanistic features | [PAWN_NEIGHBOURS](PAWN_NEIGHBOURS_20261224.md) | 8,815 cases | 27.0 [24.7, 29.4] | -3.7 [-5.4, -2.2] | SHOWN | bdbaf814 | [Drive](https://drive.google.com/file/d/17AWGyv6rf8QEl-y8IoMbN48Zh9qwy6p4/view) | - |
| S16 | A pawn that comes to attack a knight costs 67.3 and 67.1 cp in the same position | Mechanistic features | [CONCEPT_UNITS](CONCEPT_UNITS_20261223.md) | 12,000 new positions | 67.3 [60.3, 74.5] | -8.0 / -8.5 | SHOWN | 63f9d9c0 | [Drive](https://drive.google.com/file/d/1zsxvXRJjPcWjAJqgn4X9tmhag1mqw5kE/view) | - |
| S17 | The last defender of an attacked piece is worth 11.2 and 10.6 cp; 32 units carry 56% of it | Circuits | [LOOSE_DEFENDER](LOOSE_DEFENDER_20261223.md) | 12,000 positions | [6.8, 15.2] | -1.8 [-6.7, 3.0], -0.8 [-5.8, 3.9] | NEEDS_ATTACK, CONCENTRATED | 10139f46 | [Drive](https://drive.google.com/file/d/1NhqeqWbsI0qKZkFjJSzXXH64HsGUEyAK/view) | - |
| S18 | 15 of 24 textbook concepts have the textbook sign in two sets of games | Mechanistic features | [CONCEPT_PRICES](CONCEPT_PRICES_20261223.md) | 5797 and 6984 positions | none stated | interval contains 0 in all ten fits | none | d9ea47b8 | [Drive](https://drive.google.com/file/d/1kl3m6eDDtHYF4_FG-1TyiIL0kVGzry9u/view) | comparison of positions, not an intervention |
| S19 | A pawn on the bishop's colour costs the bishop about 4.5 cp more than a knight | Chess concepts | [BISHOP_COLOUR_SWAP](BISHOP_COLOUR_SWAP_20261223.md) | 12,658 steps | -4.5 [-5.0, -3.9] | -0.2 [-1.0, 0.5] | COLOUR_COST, SPECIFIC, OBSTRUCTION_COSTS | 6e767e7a | [Drive](https://drive.google.com/file/d/1DgC-gh2AE7C4Vzvx8I1gUzy7dH5ouEL-/view) | - |
| S20 | The bishop colour price is 7.3 cp with many pieces and 4.6 cp with few at depth 12 | Chess concepts | [BISHOP_COLOUR_SEARCH](BISHOP_COLOUR_SEARCH_20261223.md) | 28,695 steps | -7.3 [-8.8, -6.0] | 0.7 [-0.5, 1.8] and 1.2 [-1.0, 3.2] | COST, FADES_WITH_PIECES | dd5dbef2 | [Drive](https://drive.google.com/file/d/1DgC-gh2AE7C4Vzvx8I1gUzy7dH5ouEL-/view) | follows S19 from the static network into search |
| S21 | No single castling right passes the depth gate at the start position | Search and planning | [NATIVE_DRIVER_REPAIR_AND_EDGE_LADDER](NATIVE_DRIVER_REPAIR_AND_EDGE_LADDER_20261223.md) | 240 searches each | none stated | none stated | NO_RESOLVED_EDGE, HOLD_BAND_UNMEASURED | none stated | [Drive](https://drive.google.com/file/d/1_xQg9iQEbot6giraJ8dEw5eymDhUsULl/view) | - |
| S22 | The positional tail is rebuilt exactly on 1,046 of 1,046 children | Exact computation | [SF16_INSPECTOR_FC1_RECOVERY](SF16_INSPECTOR_FC1_RECOVERY_20261209.md) | 1,046/1,046 | none stated | none stated | none | none stated | [Drive](https://drive.google.com/file/d/12swpnpiszOezB0y7Gim7ZXyiazPidCfG/view) | - |
| S23 | Exact attribution over 472 pairs: 471 have a group whose contribution changes sign with the order | Exact computation | [EXACT_ATTRIBUTION_AND_EVIDENCE_CLI](EXACT_ATTRIBUTION_AND_EVIDENCE_CLI_20261209.md) | All 472 eligible archived fixed-head pairs | none stated | none stated | none | none stated | [Drive](https://drive.google.com/file/d/1FfyX7v5Dlh5H6QXMaxRPYtqtEo_8XzaY/view) | - |
| S24 | A game is told in up to seven scenes with a checked refutation | Product | [GAME_STORY](GAME_STORY_20261223.md) | none stated | none stated | none stated | none | none stated | [Drive](https://drive.google.com/file/d/1zf0DGQjp9zQQizA2u5dWsgCLZj-WJpMI/view) | product description; seven is written as a word |
| N1 | Counting castling histories over all rights states agrees with 48 direct perft comparisons | Exact computation | [NATIVE_RULE_STATE_SEARCH_AND_NO_CASTLING_PRIOR_ART](NATIVE_RULE_STATE_SEARCH_AND_NO_CASTLING_PRIOR_ART_20261213.md) | 600 supported world/prefix comparisons | none stated | none stated | none | none stated | [Drive](https://drive.google.com/file/d/1UMZdPA9ORCVDTS7DYUa_NQn3E9W01djq/view) | - |
| N2 | In 468 of 472 pairs at least one of 15 groups changes sign across sampled orders | Exact computation | [CONTRASTIVE_DECISION_EVIDENCE](CONTRASTIVE_DECISION_EVIDENCE_20261209.md) | 576 frozen candidate pairs | none stated | none stated | none | none stated | [Drive](https://drive.google.com/file/d/1MN1OxZMDhs32y2Fcf8RuVwYvqBIFjr0F/view) | sampled orders; S23 has the exact count |
| N3 | 24.42% of the differences between two reply sets vanish when only counts are compared | Chess concepts | [ADAPTIVE_REUSE_AND_REPLY_PROFILES](ADAPTIVE_REUSE_AND_REPLY_PROFILES_20261213.md) | 2727 symmetric-difference reply occurrences | none stated | none stated | none | none stated | [Drive](https://drive.google.com/file/d/1S-HCr4uUU2A0n60ojjauEzMGLTlpgb35/view) | - |
| N4 | A king move changes 31.5 active inputs on its own side in the median, other moves 4 | Mechanistic features | [HALFKA_TRANSFORMER_AND_LOCALITY](HALFKA_TRANSFORMER_AND_LOCALITY_20261211.md) | all499 pairs | none stated | none stated | none | none stated | [Drive](https://drive.google.com/file/d/1g9opeorrqly3ZiJvLUGMICJqiPRONf0S/view) | descriptive, by architecture |
| N5 | Reply sets were replayed for 576 archived cases | Product | [RULE_STATE_CONTRAST_AND_LAB_REENTRY](RULE_STATE_CONTRAST_AND_LAB_REENTRY_20261213.md) | 576/576 | none stated | none stated | none | none stated | none cited | - |

### Repeated or replaced

| Id | Claim | Target | Report | n | Interval | Control | Labels | Rules before run | Result file | Relation |
|---|---|---|---|---|---|---|---|---|---|---|
| D1 | First count: 56 of 80 comparisons explained | Product | [REASON_COVERAGE](REASON_COVERAGE_20261223.md) | 150 comparisons from 150 new games | 70% [60, 80] | / Random reply / random follow-up / 80 / 80 / 3 / 3 (4%) / / | BROAD | 1d81be29 | [Drive](https://drive.google.com/file/d/170Or7_zrNw5ef3zLpDOONneHswopXJmx/view) | replaced by the stricter rule; with S1; withdrawn by [STORY_END_AUDIT](STORY_END_AUDIT_20261223.md) |
| D2 | A later move explains 12 of 53 comparisons, a random one 5 | Product | [LATER_MOVES](LATER_MOVES_20261223.md) | 53 pairs | +13 points [0, 26] | a random move at the same place 5 | INCONCLUSIVE | 91f47c03 | [Drive](https://drive.google.com/file/d/1zrCVXxpJE6dW2skMYjXP13RRDHnMPCG6/view) | decided by the larger sample; with P4 |
| D3 | First noise floor: one unit flips 20.8 and 18.8% of best moves | Search and planning | [FROZEN_EVAL_INTERVENTION](FROZEN_EVAL_INTERVENTION_20261223.md) | 576 roots | none stated | none stated | none | none stated | SHA-256 3a72c4e9…ab18, on Drive | repeated on fresh roots; with S12 |
| D4 | With fixed penalty the odd kernel reaches 1.175697 against 1.317119 for the architecture model | Mechanistic features | [MATCHED_KERNEL_CONTROLS](MATCHED_KERNEL_CONTROLS_20261212.md) | 472 cases, 247 train,61 internal,164 external | none stated | none stated | none | none stated | [Drive](https://drive.google.com/file/d/12ohRopPuJ5l0Fevd8BSlvEzarb27HKOi/view) | replaced by group cross-validation; with F16 |

### Withdrawn, held or negative

| Id | Claim | Target | Report | n | Interval | Control | Labels | Rules before run | Result file | Relation |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | Reasons for quiet errors: 30 scenes where 40 were needed, 12 confirmed, and 3 of 17 random bans pass | Product | [STORY_REASONS](STORY_REASONS_20261224.md) | 24 games, 75 scenes, 50 errors | 12, 40% [25, 58] | 3 of 17, 18% | HOLD | 86bcd61d | [Drive](https://drive.google.com/file/d/1hkBBWxfBuTBJ6sPRp-oMLBxPRO7AaYPP/view) | - |
| F2 | Reply and follow-up forbidden together explain 48 of the silences, their control 36 | Search and planning | [FRESH_SILENCES](FRESH_SILENCES_20261224.md) | 225 silent | +5 [-1, 12] | 38 of 449 | INCONCLUSIVE | 18184e36 | [Drive](https://drive.google.com/file/d/1k6d_ayvMDVoLiZqibknhhg2cmpfkpsqK/view) | - |
| F3 | That a move stops something holds in 38 cases, but the solved endings gave only 2 to check it | Chess concepts | [WHY_STRONG](WHY_STRONG_20261224.md) | 38, 15% | +14 [8, 20] | 3 of 251 | HOLD | 894de324 | [Drive](https://drive.google.com/file/d/1HLU8gbfH1nGnk51UQGnlkcRWVO1RougF/view) | - |
| F4 | Forbidding a whole aim explains 65 of 73, the same ban elsewhere 33 | Search and planning | [AIM_COVERAGE](AIM_COVERAGE_20261223.md) | 23 comparisons without a single-move reason | +5 points [-3, 14] | 39 of 245 cases (16%) | INCONCLUSIVE | 0680e691 | [Drive](https://drive.google.com/file/d/1j8Hs1JVN7fJa8RCBRoF_7LMevua1TaIi/view) | - |
| F5 | Castling explains 1 of 80 comparisons and pawn breaks add none | Product | [REASON_COVERAGE](REASON_COVERAGE_20261223.md) | in 56 of 80 cases | none stated | none stated | none | none stated | [Drive](https://drive.google.com/file/d/170Or7_zrNw5ef3zLpDOONneHswopXJmx/view) | closed as a source; none stands for the 0 in the table |
| F6 | Prevention does not mark an explaining reply: +13 points against other replies | Chess concepts | [PREVENTED_REPLY](PREVENTED_REPLY_20261223.md) | 62 cases | +13 points [-2, 26] | 59 of 91, 65% | INCONCLUSIVE | d19be28d | [Drive](https://drive.google.com/file/d/12me1wWa8MLrdAJJwq1QOzVWlXHcMW9qf/view) | - |
| F7 | Stockfish 18 and 19 could not be asked | Search and planning | [SECOND_ENGINE](SECOND_ENGINE_20261223.md) | none stated | none stated | none stated | HOLD | none stated | not run | - |
| F8 | The story shows 14 of 44 criticised moves, a plain list of losses 15, and the control failed | Human transfer | [ANNOTATOR_MATCH](ANNOTATOR_MATCH_20261223.md) | 56 of 73 candidates remain | +20 points [10, 33] | +12 points [1, 23] | HOLD, NO_BETTER, STORY_LOSES | 08c28a3d | [Drive](https://drive.google.com/file/d/1HnTw7Y-NaqGX1b1jwPAXD09waKXlAlvk/view) | the second comparison was registered in 08658fef after its notes had arrived, as the report discloses |
| F9 | A threat alone and a trap alone do not mark human moves on other masters | Human transfer | [HUMAN_IDEAS](HUMAN_IDEAS_20261223.md) | 125 mistakes, 100 with an equally bad unplayed move | +8 [-3, 19] | 3 of 375 | INCONCLUSIVE | 16112a78 | [Drive](https://drive.google.com/file/d/1_e9yUNuf7k9BKBBA5fbyntccXaKmYIrb/view) | - |
| F10 | Sentences about the end of a line were wrong in 8 of 47 published lines; one named losing move was withdrawn | Product | [STORY_END_AUDIT](STORY_END_AUDIT_20261223.md) | 108 lines | 1.9% [0, 4.4] | 54 of 54 decided lines are called wrong | RARE | 20df3be5 | [Drive](https://drive.google.com/file/d/16yYBQ3arksYuWZwwd4fkclE7HgEeLIqL/view) | - |
| F11 | Bishop pair as colour cover and the open file: +0.4 and +15.7 cp, neither shown against the control | Mechanistic features | [PAIR_AND_FILE](PAIR_AND_FILE_20261224.md) | 11,257 and 7,769 games | +15.7 [13.5, 17.9] | +14.9, +14.4 | NOT_SHOWN | 835df898 | [Drive](https://drive.google.com/file/d/1WFODRS2V_7s6F7FkF-qIEcM053RE1PPK/view) | - |
| F12 | The first screen was held by its own gate; nine concepts are not shown | Mechanistic features | [CONCEPT_PRICES](CONCEPT_PRICES_20261223.md) | 24 tests | none stated | none stated | HOLD | d9ea47b8 | [Drive](https://drive.google.com/file/d/1kl3m6eDDtHYF4_FG-1TyiIL0kVGzry9u/view) | - |
| F13 | The king's pawn against the queen shows no price (1.6 and 1.2 cp); the defender's units are partly shared | Circuits | [CONCEPT_UNITS](CONCEPT_UNITS_20261223.md) | 12,000 new positions | 1.6 [-0.2, 3.3] | (chance: up to 9%) | NOT_SHOWN, MIXED, PARTLY | 63f9d9c0 | [Drive](https://drive.google.com/file/d/1zsxvXRJjPcWjAJqgn4X9tmhag1mqw5kE/view) | - |
| F14 | A quality loss of -9.5 cp from refreshed evals did not replicate | Search and planning | [FROZEN_EVAL_INTERVENTION](FROZEN_EVAL_INTERVENTION_20261223.md) | 576 roots | [-18.7, -1.4] | +0.1 points [-2.8, 3.1] | SUPPORTED, NOT_CONFIRMED, INCONCLUSIVE | none stated | SHA-256 3a72c4e9…ab18, on Drive | withdrawn by [FROZEN_EVAL_FRESH_ROOTS](FROZEN_EVAL_FRESH_ROOTS_20261223.md) |
| F15 | Refreshing evals changes quality by +0.06 cp on fresh roots | Search and planning | [FROZEN_EVAL_FRESH_ROOTS](FROZEN_EVAL_FRESH_ROOTS_20261223.md) | 2400 games from one week of TWIC | +0.06 [-1.02, 1.08] | -312 / -317 / -318 cp | BELOW_2CP | 9dddaf0f | [Drive](https://drive.google.com/file/d/1ZZgp6b9mF9FRe_8a_bsaELHdZeItDpdW/view) | - |
| F16 | Tuned on training families only, the architecture model (1.219906) beats every neural model for reply counts | Mechanistic features | [GROUP_CV_AND_LAB_EXECUTION](GROUP_CV_AND_LAB_EXECUTION_20261213.md) | 472 eligible pairs | none stated | / Zero /1.409836/1.574534/1.304878/1.250708/ | none | none stated | [Drive](https://drive.google.com/file/d/1Gtp8uBtTekeZ_7N0IfkNx6nwa4Ng-MZI/view) | - |
| F17 | Added single channels predict worse than movement alone: 1.339296 against 1.281964 | Mechanistic features | [EXACT_EVIDENCE_AND_SPARSE_SCREEN](EXACT_EVIDENCE_AND_SPARSE_SCREEN_20261211.md) | 247 train,61 internal,164 external | none stated | none stated | none | none stated | [Drive](https://drive.google.com/file/d/10_D0dkE13u7S6N1T3QHJuT4uCv9B768c/view) | - |
| F18 | The odd kernel's gain over zero is not separated from none: -.041592 | Mechanistic features | [ANTISYMMETRIC_LOCALITY_PROBES](ANTISYMMETRIC_LOCALITY_PROBES_20261211.md) | 472 eligible fixed-head cases | [-.217586,.115020] | / zero /1.409836/1.304878/1.250708/ | none | none stated | [Drive](https://drive.google.com/file/d/1crgSCPsUooXnWKbga9smP1KBRT2JogRZ/view) | - |
| F19 | No single channel is established as a mobility unit | Mechanistic features | [CHANNEL_STRUCTURE_AND_LITERATURE](CHANNEL_STRUCTURE_AND_LITERATURE_20261210.md) | 472 fixed-head complete pairs | none stated | 1.23816 | none | none stated | [Drive](https://drive.google.com/file/d/1Oln7anGonYxM5S9duVyRZteDDCmfP1NR/view) | - |
| F20 | A wiring proxy does not account for the recurring residual pairs; no semantic circuit follows | Circuits | [WIRING_SHAPLEY_TAYLOR_AND_STACKS](WIRING_SHAPLEY_TAYLOR_AND_STACKS_20261211.md) | 472 cases | none stated | / Parameter-only projected wiring → pure residual /4/3/.1414/ | none | none stated | [Drive](https://drive.google.com/file/d/1qryCMCQfHKidl-4Amr7GtSHiRVNFPTzd/view) | - |
| F21 | Raw interaction transfer was not specific evidence of pair structure | Circuits | [WHOLE_PROGRAM_REVIEW_AND_RESIDUAL_CONTROLS](WHOLE_PROGRAM_REVIEW_AND_RESIDUAL_CONTROLS_20261210.md) | 472 cases | none stated | Uniform expectation 725/105=1.6667 overlap | HOLD | none stated | result SHA b7cd2e0b91f61658ff87e902b1cabbf12908cd2437d46a3dcee8671fd7cd635f | - |
| F22 | The absolute pin contrast of -37.5 and -27.4 cp is not an identified price | Mechanistic features | [PIN_MICROSTRUCTURE](PIN_MICROSTRUCTURE_20261223.md) | 136 and 78 valid matched triples | none stated | (3508, 2961) | none | 2c1d8cd | [Drive](https://drive.google.com/file/d/1p551Afo3Rl_EsufTProStixVkHFNd6Y0/view) | - |
| F23 | The relative pin has no replicated signed mean: +2.55 and -3.05 cp | Circuits | [RELATIVE_PIN_INTERACTION](RELATIVE_PIN_INTERACTION_20261223.md) | corrected 179/103 | none stated | +2.06 cp (200 sets) | none | 2b797cb | [Drive](https://drive.google.com/file/d/1p551Afo3Rl_EsufTProStixVkHFNd6Y0/view) | first run invalid (second blocker), kept |
| F24 | The 36 cp of the doubled-pawn pilot are not a pure price of doubling | Mechanistic features | [PAWN_PAIR_INTERACTION](PAWN_PAIR_INTERACTION_20261223.md) | 366 | 36.7 [27.8,46.3] | 21.0 [12.4,29.6] | none | 746a613 | [Drive](https://drive.google.com/file/d/1p551Afo3Rl_EsufTProStixVkHFNd6Y0/view) | explained by; with S15 |
| F25 | The flip counts are withdrawn as evidence: 5/26, 2/26 and 1/22 are not told from a nudge | Circuits | [CHANNEL_FLIP_FLOOR](CHANNEL_FLIP_FLOOR_20261223.md) | the 15 sealed roots | joint p = .16, full .38, matched .50 | 0/26, 2/26 | NOT_DISTINGUISHABLE | f4c6165d | [Drive](https://drive.google.com/file/d/1-nVSyJdh93rC5QAscg5z_hVla6fprU_s/view) | the withdrawn counts stand in a report outside this snapshot |
| F26 | Forbidding castling for the first four plies keeps 83.9% of the shift: neither side of the rule | Search and planning | [CASTLING_MECHANISM](CASTLING_MECHANISM_20261223.md) | 47 edges | [74.0, 92.6] | none stated | MIXED | cb82197f | [Drive](https://drive.google.com/file/d/13k8m6En-1aHi_Pgzk8Jf4NysTu2uzqPR/view) | 1–4 is written as a word |
| F27 | The first bishop search had 506 and 131 positions where 800 were required | Chess concepts | [BISHOP_COLOUR_SEARCH](BISHOP_COLOUR_SEARCH_20261223.md) | 506 and 131 positions | none stated | none stated | HOLD | c506c59a | [Drive](https://drive.google.com/file/d/1DgC-gh2AE7C4Vzvx8I1gUzy7dH5ouEL-/view) | - |
| F28 | No native score or b4 advantage was measured | Search and planning | [NATIVE_RULE_STATE_SEARCH_AND_NO_CASTLING_PRIOR_ART](NATIVE_RULE_STATE_SEARCH_AND_NO_CASTLING_PRIOR_ART_20261213.md) | none stated | none stated | none stated | PARTIAL, MIXED | none stated | [Drive](https://drive.google.com/file/d/1UMZdPA9ORCVDTS7DYUa_NQn3E9W01djq/view) | - |

### No measurement of their own

| Id | Claim | Target | Report | n | Interval | Control | Labels | Rules before run | Result file | Relation |
|---|---|---|---|---|---|---|---|---|---|---|
| N6 | No measurement: a report on moving code and archives | Product | [PRODUCT_FACTORY_MIGRATION](PRODUCT_FACTORY_MIGRATION_20261209.md) | none stated | none stated | none stated | none | none stated | [Drive](https://drive.google.com/file/d/18OOgj7Np471yLox3yju54AVe3kfy6wgl/view) | - |

### Contradictions

| Id | Measure | One side | Other side | Status | Reading |
|---|---|---|---|---|---|
| X1 | Share explained, online games | in 56 of 80 cases, 70% [60, 80] ([REASON_COVERAGE](REASON_COVERAGE_20261223.md)) | by the rule its text describes it is 50 of 80 ([STORY_END_AUDIT](STORY_END_AUDIT_20261223.md)) | resolved | 50 of 80 is valid; the code averaged over depths |
| X2 | Share explained, four samples | 60% (62% and 68% before) ([FRESH_SILENCES](FRESH_SILENCES_20261224.md)) | 252 with a reason, 190 silent ([WHY_STRONG](WHY_STRONG_20261224.md)) | unresolved | the same families give 252 of 442 = 57% in a fourth sample; no report says so. CURRENT_STATE and the diagnosis quoted three samples only. The paper must give all four; whether weaker players cause the difference is not tested |
| X3 | Share of comparisons within noise | In 68 of 150 comparisons the difference is within noise ([REASON_COVERAGE](REASON_COVERAGE_20261223.md)) | 563 within noise ([FRESH_SILENCES](FRESH_SILENCES_20261224.md)) | unresolved | 45%, 44% (356 of 800) and 50% (563 of 1120) in three samples; the working state quoted 45% alone. The selection rules agree, the sources differ; quote the range |
| X4 | Later moves | verdict is INCONCLUSIVE and the feature is not offered ([LATER_MOVES](LATER_MOVES_20261223.md)) | / A: one later move, up to four tried / 67 / 13 / +24 points [18, 30] / ADDS / ([FRESH_SILENCES](FRESH_SILENCES_20261224.md)) | resolved | the larger fresh sample is valid |
| X5 | Quality loss from refreshed evals | -9.5 cp [-18.7, -1.4] ([FROZEN_EVAL_INTERVENTION](FROZEN_EVAL_INTERVENTION_20261223.md)) | +0.06 cp per root, 95% interval [-1.02, 1.08] ([FROZEN_EVAL_FRESH_ROOTS](FROZEN_EVAL_FRESH_ROOTS_20261223.md)) | resolved | fresh roots and a neutral referee are valid |
| X6 | Bishop colour with few pieces | at most 16 -0.4 [-3.7, 3.2] ([BISHOP_COLOUR_SWAP](BISHOP_COLOUR_SWAP_20261223.md)) | the static price there is -3.1 cp [-3.9, -2.3] ([BISHOP_COLOUR_SEARCH](BISHOP_COLOUR_SEARCH_20261223.md)) | resolved | the larger cohort is valid |
| X7 | Bishop colour, two methods | about 4.5 cp belongs to the bishop ([BISHOP_COLOUR_SWAP](BISHOP_COLOUR_SWAP_20261223.md)) | / Own pawn on the bishop's colour / -1.0 [-3.3, 1.0] / -1.6 [-3.7, 0.0] / ([CONCEPT_PRICES](CONCEPT_PRICES_20261223.md)) | unresolved | swap against comparison of positions; the reports call them different questions. Not used in the product or by any core row |
| X8 | Undefended piece | / Attacked and undefended: knight / -106 / -104 / ([CONCEPT_PRICES](CONCEPT_PRICES_20261223.md)) | 11.2 cp [6.8, 15.2] ([LOOSE_DEFENDER](LOOSE_DEFENDER_20261223.md)) | resolved | the price of the defence is the intervention's; the larger number is a correlation |
| X9 | Open file | / Rook on an open file / +15 / +16 / ([CONCEPT_PRICES](CONCEPT_PRICES_20261223.md)) | so openness as such is not what is paid for ([PAIR_AND_FILE](PAIR_AND_FILE_20261224.md)) | resolved | no longer told by the product |
| X10 | Bishop pair | / Bishop pair / +21 / +16 / ([CONCEPT_PRICES](CONCEPT_PRICES_20261223.md)) | / Partner on the other colour / +0.4 [-1.6, 2.4] / +3.1 [0.8, 5.4] / +11.7, +11.5 / NOT_SHOWN / ([PAIR_AND_FILE](PAIR_AND_FILE_20261224.md)) | unresolved | colour cover was tested, not two bishops against bishop and knight; the product sentence rests on comparison only |
| X11 | Doubled pawn | / Doubled / 366 / 36.7 [27.8,46.3] / 191 / 36.3 [26.3,46.8] / ([PAWN_PAIR_INTERACTION](PAWN_PAIR_INTERACTION_20261223.md)) | 27.0 [24.7, 29.4] ([PAWN_NEIGHBOURS](PAWN_NEIGHBOURS_20261224.md)) | resolved | 27 and 28 cp are valid; the 36 held the neighbour effect too |
| X12 | New aim or threat in human mistakes | / New aim / 27 / 14 / +12 [1, 24] / HUMAN_AIM / ([HUMAN_IDEAS](HUMAN_IDEAS_20261223.md)) | / New threat / 32 / 24 / +8 [-3, 19] / INCONCLUSIVE / ([HUMAN_IDEAS](HUMAN_IDEAS_20261223.md)) | resolved | not replicated; told as a fact about the move, not a motive |
| X13 | Odd kernel against architecture | / Both neural odd /1.443860/1.647923/1.175697/1.209115/ ([MATCHED_KERNEL_CONTROLS](MATCHED_KERNEL_CONTROLS_20261212.md)) | / Neural odd /1.306377/1.433132/1.232477/1.215429/ ([GROUP_CV_AND_LAB_EXECUTION](GROUP_CV_AND_LAB_EXECUTION_20261213.md)) | resolved | the tuned comparison is valid |
| X14 | Losing move of Anderssen–Pitschel | 26...Qxh3 aims at Qh2 mate and looks best down to depth 7 ([HUMAN_IDEAS](HUMAN_IDEAS_20261223.md)) | the better move loses as well (-441) ([STORY_END_AUDIT](STORY_END_AUDIT_20261223.md)) | resolved | 26...Qxh3 is not the losing move |
| X15 | Mistakes counted at depth 14 and 20 | 141 played moves were mistakes ([HUMAN_IDEAS](HUMAN_IDEAS_20261223.md)) | 212 of their 266 played mistakes are still mistakes ([MISTAKES_AT_20](MISTAKES_AT_20_20261223.md)) | resolved | at depth 20 one in five is none; the story contrast holds |
| X16 | Sign changes across orders | In 468/472 pairs ([CONTRASTIVE_DECISION_EVIDENCE](CONTRASTIVE_DECISION_EVIDENCE_20261209.md)) | 471/472 pairs have at least one sign-crossing group ([EXACT_ATTRIBUTION_AND_EVIDENCE_CLI](EXACT_ATTRIBUTION_AND_EVIDENCE_CLI_20261209.md)) | resolved | the exact enumeration is valid |
