# HalfKA transformer refresh and perspective locality — 2026-12-11

Baseline f60d92cdf30a5728509234a4c81a1339b095e249, previous hygiene run 48594721370 success. No release bump.

## Independent raw NNUE implementation
[nnue_transformer.py](../../research/active/inspector/nnue_transformer.py): reviewed SF16 commit 68e1e9b3811e16cad014b590d7443b9063b3eb52, nnue_common.h, nnue_feature_transformer.h, features/half_ka_v2_hm.h/.cpp, evaluate_nnue.cpp. Signed canonical LEB128 decode with bounded chunks, signed 16/32-bit range, terminator/count/width/minimal representation checks; actual feature-major 22528x1536 weights and 22528x8 PSQT reshape, 1536 biases. Source orientation and king bucket formula, both kings included. Full refresh from both perspectives with int16 modular accumulation, clipped half-products divided by128, side-to-move first. PSQT subtraction and division towards zero; reject int32 overflow. Reuse dense stacks. Optional actual original network path must match pinned SHA. This is full-refresh raw NNUE implementation, not incremental cache, outer scaled eval or search. Existing parser validates full format layout. Native file download from Fishtest failed DNS, no actual parameter parity.
Three unittest cases passed locally: 20024 encoded random/boundary integers, 1048577-value chunk-boundary fixture, malformed LEB cases, 64 white king placements and horizontal/color-reflected symmetry, explicit feature IDs, full-size synthetic serialized 8-stack network, forward arithmetic, PSQT and modular int16 behavior. Synthetic tests do not establish parity with the native file.

Archive replay: join exact candidate hashes/case/split/group/moves, independent legal replay from root FEN; all576 roots,1152 candidate children, 1061 available trace bucket and turn matches,91 in-check missing matches. No actual native activation values re-created because network absent. Source input indices calculated, not native index dump. Max of two perspectives' child-to-child symmetric differences >8 in129/576. No FEN history or draw adjudication. indices.json SHA 9e415ce48af470f5f9f32a78dd82e05c832f4d239325cdbf90584dfbf9230537.

## Perspective locality
[perspective_locality.py](../../research/active/inspector/perspective_locality.py): all499 pairs with both native traces, including cross-stack pairs (same stack flag retained). For each, compare source-derived active-index symmetric difference and recorded transform delta over two 768-channel halves (opponent first, original mover second). Count root candidate moves made by king. Medians:
| King candidates | n | index churn opponent/mover | changed channels opponent/mover | mean abs delta per half opponent/mover |
|---|---:|---|---|---|
|0|371|4/4|110/110|1.249/1.326|
|1|86|4/31.5|96.5/126.5|.833/2.620|
|2|42|2/16|87/118|.527/2.139|
External cohort counts135/25/9, respective median index churn4/4,4/35,2/30; median abs activation delta1.219/1.281,.850/2.676,.328/2.158. This is architecture-conditioned descriptive contrast, not controlled causal result. King feature bucket and orientation can change many encoded indices; change counts alone do not identify strategic value or learned semantics. Use perspective/king reindexing as a future control for channel discovery and interaction transfer. Exposed data, no prospective test, new learner or channel naming. Result SHA34c68850a9bf68ad1d06f126bc85344bf4fd1cdd48adfcd1f5f3e03d8389d774.

## Custody
Actual executed blobs ab03a6d036dacaae6a70bdcb5c562d407e3b2176 (transformer),31daa4891e108d60ca76b15a5ef340032dedb088 (tests),0cddba8f2afe70047b65d73ae40a61a0d9471985 (locality). [Drive receipt](https://drive.google.com/file/d/1g9opeorrqly3ZiJvLUGMICJqiPRONf0S/view),92000 bytes SHA ced9cfd2d7e05463f7d0e804d2506de502511f44dbbe0cad2c4e0da790fb624b, downloaded exact SHA, CRC and five member hashes PASS. Source commit3e5a7c7387f3d4a4cbc7bedb6d0901097557ab83. From repository root set PYTHONPATH=.:
```sh
python -m unittest discover -s research/active/inspector -p test_nnue_transformer.py -v
python research/active/inspector/nnue_transformer.py B.zip C.zip --output indices.json
python research/active/inspector/perspective_locality.py B.zip C.zip --output locality.json
```
Use fresh output paths; add --net PATH for actual pinned network acceptance (unexecuted).

## Literature
Confirmed official NNUE wiki and network source, reattempted PMLR PDF (DNS failed). NeurIPS 2024 Karvonen et al., Measuring Progress in Dictionary Learning for Language Model Interpretability with Board Game Models, arXiv2408.00113, primary abstract: board-state reconstruction metrics for SAE features on transcript-trained LMs; not equivalent to NNUE search explanation. Exact Drive filename search found owned CSAE thesis but no matching Karvonen file. Publisher PDF download failed DNS. Appended entry014 to canonical missing ledger in-place, previous 13 unchanged, date 2026-12-11, SHA 0c1b32408f4cf60d5273de1a4a4db849bcedcfc63ecd014c35612bf7a661b391, 14 consecutive entries, 10878 bytes, UTF8 BOM/LF, no triple newline; remote metadata/text verified and temporary transport trashed. No new full study note or PDF acquisition. Next: actual native file parity, outer evaluation, feature control and temporal/search link, user-facing integration. Windows and native run still HOLD.
