# C3X 41 — Native archive theory discrimination and temporal ray continuity

2026-12-08 KST. Continuation of counterexample curriculum; no version promotion. B0: head 18395d245427172badc635ffabb39e518243b496. Exposed archived diagnostic, not prospective URA or independent cohort.

## Source and reproduction
Run [47806965469](https://github.com/WhoSia/C3X/actions/runs/47806965469), artifact 16053663863, study-acceptance.zip, head cc6767f6815ac76de894b79b3b93759e008f8adb. Downloaded actual ZIP, 50925 bytes, SHA-256 verified: 040a039963bed5969df1590bd90132cd51aa933efb31fc50fb51907d4178608e. Use:
```
python harness/c3x_native_ray_cases.py study-acceptance.zip --sha256 040a039963bed5969df1590bd90132cd51aa933efb31fc50fb51907d4178608e > cases.json
```
Native archived response partitions, not new Stockfish searches or independent legal replay. Full history retained where supplied, null for missing, duplicates deduped by FEN/history/candidate/witness squares and pieces. Conflicting duplicates rejected. Actual locally executed adapter; remote blob agrees (9aa53ccc79416ac40e28d7e0845c42af1ff62baa). Archive, exact-set, geometry, continuity and tamper checks passed for first adapter; extended capture count assertions executed. No python-chess or Stockfish installed in current sandbox. The other retrieved ray-audit and bidirectional ZIPs verified their digests but were not used as additional samples.

## Move-set hypothesis discrimination
11 created-ray observations reduce to 9 distinct witnesses: 7 with actual-turn legal partitions, 2 unknown. Four root FENs in the eligible sample, including two positions from the same completed game and one authored root. Unknown is not a negative. These are not seven independent games. Exact UCI-set matches:
- all_immobile: 4/7
- absolute_immobile: 6/7
- absolute_knight_immobile: 5/7
- pseudo_unfiltered: 3/7
- absolute_ray_filter: 7/7.
The final hypothesis filters pseudo moves to the ray segment including attacker and excluding rear for absolute pins, otherwise keeps pseudo moves. This is a necessary geometric filter for absolute pins, not a sufficient general legal-move theorem. Other checks and pins matter.

Using the exact existing selector in JavaScript runtime on the seven extracted cases (8-character case ID prefixes, exact set values reconstructed from archived pseudo lists), greedy/exact coverage both 6,8,9,10 out of ten pairs at k=1,2,3,4. Uniform subsets mean 4.857143,7.047619,8.314286,9.085714 respectively; all pairs distinguished by 8 of 35 four-case subsets. At k=2 the two optimal plans leave different unresolved pairs. This is same-bank pair coverage, not evidence for learner gains. No claim of independent validation or novel chess law.

## Temporal continuity and competing tactics
4kb1r/p2rqppp/5n2/1B2p1B1/4P3/1Q6/PPP2PPP/2KR4 b k - 1 14. Candidate e7c5; c2c3 and c2c4 were legal front replies recorded as ROYAL_PIN_CHANGED. Their destinations still lie between c5 and c1. Original-coordinate witness changes while the blocking pawn remains on the attacking ray. This is a geometric transition classification, not a complete piece-identity tracking system or independent replay.
Relative pin/skewer actual-turn front replies: 20 (8+12), geometry-only predicts 17 open capture rays, 16 have legal rear captures; 19/20 agreement. One false positive: r3kb1r/p2nqppp/5n2/1B2p1B1/4P3/1Q6/PPP2PPP/2KR3R b kq - 2 12, a8b8, b5d7; REAR_ATTACK_NOT_LEGAL_CAPTURE. The bishop captures d7 with check on e8; the b8 rook cannot answer that check by taking b3. The check interpretation follows from the position and archived move; no fresh engine run. In the skewer example b3e6 captures attacker, b3c4/b3d5 stay on ray. No exchange-profit or forced-loss claim.

## Next hypotheses
Separate geometry, actual legal action sets, interaction with other constraints, temporal persistence, and value. Build fresh full-history completed-game cohort, prefreeze selection, test independent exact replay including capture, promotions, checks, interference and multi-ray constraints. Extend beyond rays to pawn structures and forks. Compare frequency/engine/random/coverage selectors with same search budget and independent human error/transfer outcomes. Do not replace broader macro assistant with this narrow diagnostic.
