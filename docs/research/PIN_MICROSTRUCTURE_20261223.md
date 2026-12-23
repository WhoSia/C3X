# Absolute pin microstructure: mobility, layer response and finite search

GPT, base d2febf5. User's C3X 5/40 hypothesis: a human label such as pin may
collapse multiple machine distinctions. No claim of a pin detector.

## Inputs and execution

SF16 68e1e9b3; original network SHA-256
`5af11540bbfefcb54e38c5dd000cab4b469dfa7599a1d55be5d2722c20a8929b`.
Native build bench 2,593,605. The sealed R82B/C archive (outer SHA
8b3da0386066349655aa2dea98d24fbc4c27f8de31147b0c212f37f4ccaf7611)
contains exposed root positions. Source: [Drive](https://drive.google.com/file/d/12swpnpiszOezB0y7Gim7ZXyiazPidCfG/view).
These are fresh computations on exposed roots, not fresh independent games.
Pre-run source commits 2c1d8cd, a58e49a, 65026ea. Tests 3+1+2 pass.

## Paired absolute pin screen

[Runner](../../research/active/inspector/pin_microstructure.py) from 384 B and
192 C distinct games selects 136 and 78 valid matched triples, each with an
equal-distance slider attack on the victim, one pinned and two unpinned.
Kings, material, victim, attacker identity, turn and stack fixed. Other board
relations change, no guarantee of historical reachability. Native integer
tail is checked against the separate existing forward routine on all 642
boards. No effect inference from software parity.

Approximate internal CP conversion (same as loose_units, not UCI score):
owner-perspective pin minus mean of two unpinned worlds.

| Subgroup | B n | B cp | C n | C cp |
|---|---:|---:|---:|---:|
| All | 136 | -37.5 | 78 | -27.4 |
| No legal victim moves | 45 | -83.6 | 28 | -67.8 |
| Victim still mobile | 91 | -14.7 | 50 | -4.7 |
| Diagonal | 50 | -73.6 | 35 | -54.8 |
| Orthogonal | 86 | -16.5 | 43 | -5.0 |
| Rook victim | 59 | -16.9 | 28 | +24.2 |

Mean lost victim moves 5.58 and 5.50. The raw positional placebo absolute
differences (3508, 2961) are large compared with actual absolute differences
(3736, 3550); the contrast also averages two controls while the placebo
compares two individual positions. Do not claim identified pin price. The
rook sign reversal is retained.

## Channel swaps

[Runner](../../research/active/inspector/pin_channel_transfer.py). B groups
rank top 32 from 1536 by signed restoration when replacing the activated
products with those of matched unpinned boards. Compare on C. Exact all-unit
swaps equal full positional difference, and empty/single/all arithmetic has
a nonlinear negative control. Raw positional units:

| C stratum | B immobile top32 restoration / matched95 | B mobile top32 restoration / matched95 |
|---|---:|---:|
| Immobile (28) | 2004 / 494 | 1687 / 598 |
| Mobile (50) | 1376 / 178 | 2070 / 249 |

12/32 overlap. Cross-stratum transfer is substantial; diagonal dominance alone
does not establish disjoint circuits, and the unpinned pair mean absolute
swaps are 1327–1741 raw units. Selected signed groups may overshoot a net
effect. No pin-specific neuron verdict.

## Finite search

[Runner](../../research/active/inspector/pin_search_contrast.py). Native SF16,
depth 8, cold games, Threads 1 Hash 16. 642 root position analyses, 207/214
triples with finite same-depth unbounded CP, 7 excluded whole triples.
Static score and search CP are different scales; comparison is descriptive.

| Stratum | B static / search cp | C static / search cp | B/C sign agreement |
|---|---:|---:|---:|
| Immobile | -81.9 / -299.6 | -67.8 / -249.9 | 86% / 75% |
| Mobile | -18.2 / +33.0 | -6.8 / -6.7 | 58% / 49% |
| All | -39.5 / -77.9 | -29.6 / -97.5 | 67% / 59% |

Unpinned control absolute search difference 190 and 199 cp. Synthetic
attacker relocation can create unrelated tactics; search agreement is not
proof of static mediation. A legal mobility fact is explainable in a specific
position. A mean does not explain any specific move.

## Reproducibility and next

Run the three scripts with PYTHONPATH root:product:research/active/inspector;
the first takes network B.zip C.zip --output, the second network first-output
--output, the third stockfish network first-output --output. No network bytes
committed. Result SHA256: pin_microstructure.json
75e4ab021dc7fffbc6fe54cc14aec807e29ba3b7bbcf859c5cf9bddf981964e0;
pin_channel.json e490f35029f783b0d156457eb863e36166cf19ead9b9ad726e38108fff096955;
pin_search.json 3f0076e128e218c37c7e9063f49354a1afbb8d29ed6345fbdd926943191709ec.

Next: rotate topics; when returning, measure prevalence on an unselected
fresh real-game cohort, then use actual legal moves that create/remove a pin,
match mover, board square tendencies, other tactics and mobility. Use
king-index feature attribution separately from absolute/relative labels.
No new product claim until position-level validation.
