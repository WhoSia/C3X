# C3X — Conditional action spaces, identity transport and persistence

2026-12-09 KST. B0 30e800959039d9b4732b5887de8f5afbf477e304. Prior repository hygiene 48294699565 SUCCESS. Continues 0.39. Exploratory rule-based study of archived positions, not a new chess law, a neural mechanism, new Stockfish searches, independent strategic-value adjudication, or a release.

## Source and reproducibility
Actual R82B/C native ZIPs (artifacts 15845803430 and 15852641024), SHA256 verified 3c412699f4e3b92b834f52a09c3d6e3ffa95253d7e2a4384ad5c966e887ded4d and bdeaa14c37b9a1ea5f825843c2f1f18890ceebe4d8b26c22d1cd24005bd024a8. All 576 frozen root candidate pairs, including missing NNUE readouts. Join lock to activation receipt by game identity, ordered pair, child UCI, split and group. Rule oracle local bytes match remote af5fc16e195b5eb976de1a32dbca95733ae6bcbd. Claude previously independently validated that oracle, but did not independently execute these new experiments. Root FEN only, legal continuation, no draw/repetition adjudication or full-game-history replay here. Existing exposed cohorts, not prospective.
```
python harness/c3x_conditional_action_space.py R82B-native.zip R82C-native.zip > result.json
python harness/c3x_conditional_persistence.py result.json --sha256 987309aaab1f92bba00af152a54c8c3fe9ecd3e1dac12f1f21a2e134218ce33a > persistence.json
```
Both scripts executed in local container; committed blob 7bbdb8f5de9b0ef24374186ff4ceda5017cd7a4d at 42c81b2e and 3475e87b4916b989c9989724721c8690f379223e at 391888db match locally executed bytes. Result SHA as above, persistence SHA fcc1d948a6838d7ad1296d7949a0b2c52bbf6da26e23b99497cbfdbb4fa79ea3. Regression fixtures: castling rook identity, EP victim identity, promotion identity, candidate-order reversal; persistence union/intersection, partial support, empty support and invalid partition. Both raw outputs exist in the temporary workspace; no Drive custody claim.

## Method
Root-relative identity token is original square of each present piece, transported through ordinary moves, captures, promotion, en passant and castling. No claim of historical piece identity before root. Compare each opponent UCI reply legal in both candidate children, then require equality of local effect tuple: acting token and type, destination, promotion, victim token/type/capture square, castling rook token. Same local effect is not equality of all board changes or resulting positions. For each matched reply enumerate all own legal moves. Compare raw UCI sets, root-identity effect sets, and effect sets excluding both first-move actors (including rook in castling). Stationary view also excludes removed/relocated root tokens. This is not an invariant under arbitrary square transformations, and the effect includes absolute target coordinate. Captures of a different victim need not count as the same action. Ordinary nonking common pseudo-legal effect in stationary view, excluding EP, whose membership differs in legal sets, identifies a king-safety difference; not an isolated causal pin or check mechanism.
Jaccard distance |A symmetric_difference B|/|A union B|, both empty = 0. Root-equal mean of per-root mean distances on matched replies, not iid reply observations. Exclude no-matched roots from means, retain counts.

## Observed conditional differences
All 576 pairs: 14,229 common UCI replies, 279 differing local effects, 13,950 matched; 17 roots have no matched reply. Split train307/test77/external192. Immediate equal reply sets83/25/63. Primary earlier NNUE-support subgroup is80/25/62, same-bucket complete nonzero transform/ac1 deltas. Verification subgroup test+external=87 roots,43 proxy groups, 2,662 common replies,28 unmatched local effects,2,634 matched. All 87 have some later UCI and identity-set difference; 74 have a stationary difference, 45 both directions (not necessarily same response). 2,306/2,634 matched replies have stationary differences. Ordinary nonking shared pseudo effect legality difference in27 roots,119 matched replies,1,183 action-response incidences. This is exact rule enumeration using custom oracle, not neural attribution, strategic importance or IID inference.
| split | roots | matched replies | stationary differing roots | mean UCI | mean identity | mean stationary |
|---|---:|---:|---:|---:|---:|---:|
| internal test |25|683|20|.54776688|.43586764|.16537301|
| external |62|1951|54|.48488245|.38123820|.13307403|
Example 36c4bfc1bdaa996d6d8dafc8360e0307fa1faa32faede5f33bb6ab6dd32b16a8. FEN R7/8/3r2p1/P2k3p/8/8/6PK/8 w - - 1 47. A a5a6 vs B h2g3. Identical16 opponent legal UCI moves. After d5c4, stationary g2 pawn can push g3/g4 only A (B king on g3); rook a8a6 only B (A pawn on a6). After h5h4, stationary rook a8a7 and a8b8 through a8h8 are common pseudo-legal quiet effects but legal only A: B king on g3 is checked by pawn h4. This is a simple illustrative exposed case selected after analysis, not a novel strategic pattern.

## Possible vs persistent
For each side, union and intersection of its exclusive stationary effect sets across matched opponent responses. Empty support is unknown, never vacuous universal evidence. Full support requires identical reply sets, at least one matched response, and all common replies locally effect-matched. Do not equate persistent availability to safety, advantage or forced outcome.
| split | roots | any | persistent on matched | full support | persistent on full | contingent only | union | intersection |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| internal |25|20|13|19|9|7|304|43|
| external |62|54|30|46|20|24|617|81|
| total |87|74|43|65|29|31|921|124|
Union/intersection counts sum distinct effects within each root and side, not unique global moves. 43 persistent on matched support, including29 full; remaining14 partial. 31 roots have differences but no persistent effect on matched support.
Full support example 4166d18c397796247942f0b0dfacd6a336f05534297e19ace1fbc91fdbacce99, FEN 3r1k2/5p2/p1p4p/4pN1P/P3P3/1b3PK1/2r3P1/7R b - - 3 35. A d8d2, B c2b2; all23 replies match local effect, quiet b3c2 legal only B after every response. Simple clearance example, not evidence that B is preferable. Identity-based invariance over response support complements but does not replace earlier R84 move-order reconvergence and R85 negative finite-value results.

## Next
Extend from exact per-response action effect to payoff/goal transport and multi-step option persistence. Test whether a root NNUE representation or human-free generic transition descriptors predict held-out conditional action structure with matched movement and constant baselines; control for direct blocker occupancy and common check effects. Add bounded independent engine adjudication before strategic value or teaching promotion. Existing relocation lock and independent decision referee native execution remain HOLD; no new paper study note or URA prospective receipt. Keep practical completed-game study product separate from research-only scripts.
