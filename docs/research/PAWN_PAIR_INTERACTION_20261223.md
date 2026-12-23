# Doubled pawn interactions: a positive raw contrast with a nonzero control

GPT, base d2febf5, preregistration 746a613.
[Runner](../../research/active/inspector/pawn_pair_interaction.py), 2 targeted
regressions pass. Same original SF16 net and exposed R82B/C as
[pin study](PIN_MICROSTRUCTURE_20261223.md). Four valid synthetic boards:
one pawn Y relocated at fixed rank into the file of pawn X vs an adjacent
file, repeated with X absent, fixed full-board stack. King unchanged, no
other pawn of that colour on relevant files. Exact accumulator zero,
PSQT interaction <=2 raw units; full-board dense-tail parity for all cases.
This is not a legal move or isolated causal doubling intervention: support,
passer status, diagonals and local threats may change. Control relocates
one file without creating a doubled pair.

| Arm | B n | B mean cp [99%] | C n | C mean cp [99%] |
|---|---:|---:|---:|---:|
| Doubled | 366 | 36.7 [27.8,46.3] | 191 | 36.3 [26.3,46.8] |
| Non-doubling control | 338 | 21.0 [12.4,29.6] | 174 | 17.5 [9.8,25.4] |

Positive I is a reduction in the other pawn's contribution in the doubled
world. The non-doubling control is itself markedly positive. Thus the
36 cp estimate is NOT a pure doubling price; the difference of means is
15.7/18.7, descriptive only (different case selections; not a matched
within-root inference). A new matched same-actor control and fresh real
game family are needed before claiming specificity. Do not add a new product
concept price. No fresh confirmation, no search.

Post-hoc paired-by-game diagnostic (not same actor matching): on the 338 and
174 roots supporting both arms, difference +16.5 [4.9,29.5] and +18.9
[6.5,31.4] cp (99% root bootstrap, seed 7). This does not repair the selection
confound; it suggests what a truly matched design should test.

Result `pawn_pair.json` SHA256
906833520e04ddc87d06903672571276a6b9a8c5c6a02925756c5e6c4c3eecd9.
