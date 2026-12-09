# C3X — State transition views and strict relocation input lock

2026-12-09 KST. B0 main 35b193f0ab95c4ee8ab0bf98fb9a6515273009d6. No new Claude response after our A/B and O1–O3 reply at time of fetch. Exploratory continuation of 0.39; not a native search run, independent semantic confirmation, or a release.

## State-transition atlas
Executed [c3x_transition_atlas.py](../harness/c3x_transition_atlas.py) locally on the actual R82B/C native ZIPs, verified SHA by the existing move-pattern loader (3c412699f4e3b92b834f52a09c3d6e3ffa95253d7e2a4384ad5c966e887ded4d and bdeaa14c37b9a1ea5f825843c2f1f18890ceebe4d8b26c22d1cd24005bd024a8). Candidate lock joined on game ID, order, child UCI, group and split. Independent rule oracle replay of both legal candidates from root FEN; actual opponent reply sets, not a fabricated turn flip. Does not replay full history or determine draw claims. Same bucket/different family; train and both query cohorts disjoint by archived proxy group. Human concept labels absent; primitive chess piece types and rules are still inputs. White/black normalized by vertical reflection and color swap, not general translation invariance.
- Signed B-A occupancy vector 768, geometric attack count vector 128, exact opponent legal UCI indicator 20480 (64x64x5 including promotion), transform 1536 and ac1 32.
- Select max signed cosine without flipping observed values, ties by ID. Soft move baseline is count of exact matching descriptor components (10 across ordered candidates), no neural input. Equal-weight mean of transform/attack/reply cosine, no training. Uniform reference mean on the same eligible pool. Evaluate all methods on common nonzero support, not selecting different denominators. Report family-equal means separately.
- 253 train,62 internal,164 external same-bucket pairs after previously reported missing/cross-bucket exclusions. Zero reply delta in80/253,25/62,62/164; all other views nonzero. Common support 173 refs,37 internal (19 groups),102 external (35 groups). These zero cases are not negative examples; cosine is undefined. Median ac1 delta L2 norm zero vs nonzero reply 28.485/46.065 train,37.229/54.424 internal,31.717/54.251 external. Equal immediate reply set does not imply equal NNUE, future state, or strategic value.
| Selector | Internal ac1 cosine | External ac1 cosine |
|---|---:|---:|
| soft movement | .033101 | .116590 |
| occupancy | .095242 | -.010646 |
| attack counts | .025494 | .030069 |
| reply edges | -.001773 | .062650 |
| transform | .222107 | .141515 |
| transform+attack+reply | .139375 | .068358 |
| uniform | .010406 | .019893 |

Reply delta cosine transform alone .004568/.044527 vs joint .079255/.114384. Expected objective alignment: retrieval explicitly uses reply cosine, so this is not independent behavioral prediction. Joint ac1 cosine worsens. Family-equal transform minus movement ac1 .136762/.021566; exploratory 10k percentile family bootstrap seed42 [ .019860,.251296 ] / [-.072238,.110873]. Joint minus transform ac1 -.029010/-.059021; intervals [-.137760,.089855]/[-.148664,.025433]. Joint minus transform reply .088426/.087080; intervals [.028073,.163541]/[.042429,.138003]. Bootstrap is conditional on fixed exposed reference bank, not confirmatory inference. In particular no evidence of external superiority over the soft move baseline. No isolated latent mechanism. State-action geometry and neural representation are distinct observables; do not collapse them to one similarity objective.

Reproduce: OPENBLAS_NUM_THREADS=1 python harness/c3x_transition_atlas.py R82B-native.zip R82C-native.zip > transition_atlas.json. Executed bytes match remote blob e67deb64dbc9a0c6b75db8cffc7ca540bef06c23 at 8411be5e; output SHA cb056bd5ddfa6b3f8a21006f1564ab39c32950b3f0f5dd7cc59f4f55dbd1de65. Bootstrap/zero diagnostic executed separately; output can vary across numerical libraries.

## A — frozen strict relocation inputs, collateral audit
[c3x_relocation_lock.py](../harness/c3x_relocation_lock.py), actual remote blob 60ee7c400695bf26dfdcdbe42afe1c651fb936e6 at 64098969. Source lock 7e3ddf13a51fcbc064a1536c8d0b648c85e55276c0a8180d0c9d7571ec401103. Re-run scan reproduces 170 matched pairs,164 eligible knights,344 unmatched treatment edits. Keep all25 exact attacker-count pairs; choose lexicographically smallest full identity SHA per root, 14 roots/11 proxy groups, no outcome access. Audit both edit boards against root (same donor, exactly two occupancy edits, same rights/turn, no check or EP); verify actual target legal sets differ by exactly the removed move. All25 pass. Collateral comparison of legal moves excluding target and relocated donor by its respective source square, plus square-specific attack edge symmetric difference (geometric, not legal). All14 selected pairs have nonzero collateral on both measures: other legal difference min1 median4 max10; attack edge difference min11 median17 max23. Therefore not a pure intervention on mobility, even with strict matching. No native readout or 150cp classical gate yet. Hold full dose and pin interaction.

Lock regeneration: python harness/c3x_relocation_lock.py R82C-source.zip > relocation_lock.json. Canonical sorted compact JSON plus LF SHA 2f059dd5d9db9d10595cc1651c38ed75ec6660fca3590b0c5751d76eb2ddbbee. Frozen selected IDs in order:
```
10a88879981987e738a83bab5163e4c2bd9040a5e418e9d86229bde56c0ac83e
12bcd69d170026f539ef88271026aca6016a3e30ede580651175645bb7afa847
2036f06d17ffd70d91375f15f2c6c40b063291641c2f0eac9d862b7559000f6b
292d0a810421c4dc123bd00cc00519756d11bfe5c352e0b25f1522bac91cb111
2aaf9778ed9d15f6b501cce7993533b1ebe52b5cc13787f14d1f1f3b1cf29acc
35774e909e9f7f63aa44ca535f4417eb2cbce001abc386b807ecbb38cf36fbec
37de88b850b513438de71cc6542beb83a52d6c087d7174fbb2bc076b312528fc
3a0daf99ecb00fa7ce703f23a0a0e50eb803b55c67af1ec15c46e41b58fed383
3a70dfe9d47fc8ca92170e5e4168ada4855178275c639d57ac1636c08a0111c6
3c632bbaaae22bea0851cdc93a2f16de26260fd5e4b1a65d4acc6abf13a53b0d
40ab9fc8e2595b60e61a05ce8f05a04667975698c5726482ff1ee4980191649d
5a0c290a366776c72319e3419e2b1777c1420d4d70b40e530e9db67262ef3af6
6fe9723b73decb7f535a7a4d1cf4f4694b4dc6187ca00d0db1ab405dbb742de8
dcafc642fc257671c564be1d01702ffb3146471bd5f2dacbe3faa123e8010a73
```
Manifest bytes generated locally, not uploaded to Drive; reproducible from source. Static engine contact remains next and results must retain failed classical gates. B independent referee unchanged (scorer only). No new paper note; no claim of prospective URA. Next: action-space changes over multiple actual replies and matched endpoint/outcome evidence, develop reusable explanations without assuming neural similarity implies chess-theoretic equivalence. Keep practical study assistant parallel. 
