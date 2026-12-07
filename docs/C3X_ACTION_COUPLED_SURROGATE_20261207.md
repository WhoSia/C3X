# C3X 40 — action-level and coupled strategy evidence acquisition; high-level surrogate validity
2026-12-07 KST. Parent 4dadccc3. Independent continuation after Claude S1/S2; no release, no semantic/learner promotion.

## Action-level acquisition at identical requested cost
Kernel 6b5d6aa0, tests b29d18dc, experiment a6c1cc02, summary correction af836e86, workflow16ce5f10. [Native CI47777285973](https://github.com/WhoSia/C3X/actions/runs/47777285973) SUCCESS. Frozen previously exposed policy-effect source; four roots [8:12] by the existing salted order, disjoint from prior [0:4] block portfolio and [4:8] goal-cost pilot, not new external cohort. All279 legal replies and11512 legal own actions. Each query obtains fixed 10k/20k forced reports for one action; every unqueried competitor remains in both tables as unknown, existing affordability semantics unchanged. 90 action pairs per candidate; three methods same720 pairs and21.6M nominal requested nodes. Actual shared cache union2040 searches /30,619,540 reported nodes,496 nonexact. Per-policy reported nodes not retained in this first receipt; no equal-runtime claim.
Mass_lex ranks replies by Maia1800 p and UCI ties; static_goal uses p × legal joint-goal count / action count then action goal coverage; adaptive uses p × still-uncertain joint goals / pending action count, observed surviving witness/competitor heuristic. This is observation-dependent, not calibrated expected information gain. Always spends fixed count even if useful unresolved support exhausted, to match the budget.

| actions per candidate | mass_lex mean width | static_goal | adaptive |
|---:|---:|---:|---:|
|0|.546638|.546638|.546638|
|15|.531324|.323533|.266843|
|30|.357248|.294345|.216805|
|60|.276050|.191978|.170805|
|90|.184619|.158944|.150178|

Adaptive final width18.65% less than mass and5.51% less than static. Against static six of8 branches improve, one tie, one worse. All methods resolve1/44 joint contrasts. Width is finite reported-score uncertainty, not probability calibration or human relevance. No novel strategy/learning claim. [Drive raw](https://drive.google.com/file/d/16FcZA6dQ7xVi99tCXj1BuUR14yc6vupB/view), artifact16041586175 ZIPadac558933d9fcbacc37db6523c29e431d614605ed6c971193c9d646cc9f08e5, JSON21f27be819d0bbe5fdc8fd599dd10f152b851002bdb8387c820a3b5c2d14ae67; re-downloaded exact bytes, SHA and CRC.

## High-level model validation before interpreting intervention alignment
Kernel fc3b5849 tests1199571d harness60ffa392 CIa733cc96. Initial [CI47777583017](https://github.com/WhoSia/C3X/actions/runs/47777583017) FAIL at NumPy int64 JSON serialization after fit/evaluation; fixed int conversion5698992b, no model/estimand change. [CI47777712955](https://github.com/WhoSia/C3X/actions/runs/47777712955) SUCCESS. R82B 706 and corrected R82C355 actual archived child readouts, all exact affine parity; known game and proxy family exclusions; 315/164 same-bucket complete pairs. Train-only seven bucket fits (bucket0 held 12 children6 pairs; one internal test omitted). Level_all ridge on six rule features and raw child values (same form as previous semantic alignment surrogate), pair_all ridge on pair differences, pair_nuisance excludes own/opponent attack count features, zero baseline. Fixed ridge1, no test fitting. Internal61 pairs23 families, external164 pairs37 families, same historical source and color confounded, not independent new corpus.
| model | internal MAE / family-equal | external MAE / family-equal |
|---|---:|---:|
|zero|1921.64 /1689.27|1875.73 /1789.88|
|level_all|2015.37 /1863.03|2099.89 /2039.78|
|pair_all|1832.66 /1690.93|1910.56 /1857.96|
|pair_nuisance|1622.23 /1477.32|1860.11 /1830.12|

Attack count inclusion worsens both mean absolute contrast errors relative to paired nuisance baseline. External family-equal zero is best. Level surrogate previously used as high-level substitution target does not predict natural gaps well, so negative alignment cannot distinguish failure of target hypothesis from low-level localization. Not proof that attack information absent in NNUE; no feature causal identification. [Drive raw](https://drive.google.com/file/d/1AfI1EN1INY-2mnTWByAukFfYNkGWu_sd/view), artifact16041327547 ZIP92c925b0dd4981a6e15b91abf9e455a800ae53b2cab5bc59ad4f31821d03c380, JSONc254693bb0df80965868e033d1911c993124ba096f52b6c279ef532875d349b1; exact re-download SHA/CRC.

## Coupled candidate allocation instead of fixed split
Refactor55f459be, kernel252b7b56, tests eec2fa54, experiment1aa5f588, workflow991119af. [CI47778071755](https://github.com/WhoSia/C3X/actions/runs/47778071755) SUCCESS. Last four roots [12:16] of same exposed policy receipt, distinct from above. Full legal reply support333 and13458 action opportunities. Fixed adaptive90+90 versus coupled180 root budget. Coupled uses weights zero for resolved comparisons, otherwise 1/(.05+min(overlap-direction contraction requirement)) for goals with nonzero interval width; prioritizes branch/action via existing adaptive rule with these weights. Heuristic, not expected information gain. 1852 actual shared cache searches,27,799,887 reported nodes,572 nonexact. Nominal720 action pairs and21.6M nodes each. Actual per-policy reported nodes21,615,337 vs21,615,567 (difference230, .00106%), not exact equal actual/time. All four root spends: coupled35/145,113/67,42/138,43/137.
| total action pairs per root | fixed width / resolved of44 | coupled width / resolved of44 |
|---:|---:|---:|
|30|.160476 /0|.160256 /0|
|60|.144083 /0|.135458 /3|
|120|.087659 /3|.097263 /3|
|180|.085617 /3|.089044 /3|
All3 resolved comparisons in one root06e9406233d4, f6e6/a7b6. At checkpoint60 coupled reaches the same three decisions as fixed at120; actual crossing between checkpoints unknown. Final coupled width4.00% worse, wins2/4 root mean widths, same final count. No general claim of sample efficiency or new independent confirmation. Objective-specific trade-off: contrast resolution vs mean width. [Drive raw](https://drive.google.com/file/d/1P6J5cODjYMp-6ccJMqje5Gm_0IHyV9D7/view), artifact16042040811 ZIP119dff16a85e497763cb4944cb8da84e05a7d4932064e47df98d79ff9451f5cf, JSON2b827bffcb258d1443d75ee3a1c01b2a27f043aee991033c31e933bb0c143aaa, re-download exact bytes, SHA, CRC.

## New outcome-blind concrete mechanism
Pin natural contrast kernel a03f1d4e, tests3176509b, source freeze f159e609, workflow6fda0507. Same root, quiet same-origin slider moves, no check/capture/promotion/castling, pin arm newly absolutely pins opponent knight that has zero legal actions, control leaves it unpinned and at least one legal move. Same remaining enemy pin set, own pin set, castling rights; match other opponent legal action counts (exclude target knight) difference<=3 and center attack square counts total difference<=1, exact counts prioritized, relax stratum explicit. Not surgical do(pin); other geometry and positional differences remain. Known earlier TWIC1673 24/16 game hashes,FEN4,event headers excluded; source lock scan<=600 hash-ranked, max2/event, target32, no engine outcomes. [Freeze CI47778732840](https://github.com/WhoSia/C3X/actions/runs/47778732840) SUCCESS: 792 eligible source rows, scanned600,55 qualifying natural pairs in7 roots, selected7 (6 exact count matches,1 relaxed) across6 event headers, target32 not met; 0 engine calls. This is a source-support HOLD, not a mechanism failure. Do not loosen criteria after seeing support or claim independent historical disjointness. Artifact16041417255 ZIP18a523d0f131f3860ed94867a55a2e1809f1159e4302a474af0f5a16593acc14, JSON82e1f9db9b69bd2c2dc088fa8570e32d0c25edc99c7b88fb30a4e69730a1ba63. [Drive source lock](https://drive.google.com/file/d/1tm0YHGaMUP_NS8_cpslJMNgvyXuAWpHh/view), re-download exact bytes, SHA, CRC. Preserve seven pilot roots, acquire additional predeclared source issues separately before confirmatory testing.

## Regression and next
[Regression47778720969](https://github.com/WhoSia/C3X/actions/runs/47778720969) 299 Python +18 JS pass. Total3892 new native searches/58,419,427 reported nodes across two acquisition diagnostics, shared receipt effects not independent. Rule validation is offline, source freeze zero engine calls by design. No new literature note, missing register change, code deletion, or Claude patch import. Next: evaluate concrete source-locked pin contrasts, compare nuisance-only and explicit target effect models; independent engine/source and fresh policy validation; improve acquisition under root comparison objective while preserving exact finite bounds and no unsupported semantic claims.
