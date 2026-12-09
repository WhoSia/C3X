# Reverse-engineering reference map

Current product baseline: Stockfish 16 source `68e1e9b3811e16cad014b590d7443b9063b3eb52`. Inspect the pinned [source](https://github.com/official-stockfish/Stockfish/tree/68e1e9b3811e16cad014b590d7443b9063b3eb52/src), not mutable master when interpreting an archived result. [Official NNUE documentation](https://official-stockfish.github.io/docs/nnue-pytorch-wiki/docs/nnue.html) describes the architecture family; match version-specific feature indexing, serialization, arithmetic and accumulator updates before claiming parity.

## Implementation map
- Position and legal move generation: position.cpp, movegen.cpp.
- Native evaluation: evaluate.cpp and nnue/; trace input feature -> accumulator -> transformed activation -> network layer -> raw output -> scaled evaluation.
- Search: search.cpp, move ordering, TT, SEE and pruning; record state and actual path, not merely final bestmove.
- Runtime contract: local UCI engine sessions, versioned evidence, source-locked probes and optional language synthesis.
- Science: distinguish numerical reconstruction, learned structure, causal intervention, cross-engine transfer, decision explanation and learner benefit. Do not infer one from another.

## Prior implementations
- McGrath et al., Acquisition of chess knowledge in AlphaZero, PNAS 2022: https://doi.org/10.1073/pnas.2206625119 ; https://pmc.ncbi.nlm.nih.gov/articles/PMC9704706/ . Human-concept probes and learning trajectory; different architecture.
- Schut et al., Bridging the human–AI knowledge gap through concept discovery and transfer in AlphaZero, PNAS 2025: https://doi.org/10.1073/pnas.2406675122 . Dynamic concept discovery and transfer; directly relevant to concept-independent temporal research.
- Information based explanation methods for deep learning agents, Scientific Reports 2024: https://doi.org/10.1038/s41598-024-70701-2 . Open-source chess model concept-detection work.
- WhiteBox, inspected primary repository at `b3617772a142b0707b31ca2f2bb599a761b94f82`: [README](https://github.com/JackYBT/whitebox/blob/b3617772a142b0707b31ca2f2bb599a761b94f82/README.md), [method](https://github.com/JackYBT/whitebox/blob/b3617772a142b0707b31ca2f2bb599a761b94f82/docs/METHOD.md), [discovery](https://github.com/JackYBT/whitebox/blob/b3617772a142b0707b31ca2f2bb599a761b94f82/docs/DISCOVERY.md), [claims](https://github.com/JackYBT/whitebox/blob/b3617772a142b0707b31ca2f2bb599a761b94f82/docs/CLAIMS.md). GPLv3 derivative; keep independent until licensing and reproducibility review. The v1 procedure combines network-derived king grouping and separately fitted classical terms; NetZones compares net and geometric groups. Author-reported net vs geometric +5.54 Elo (95% interval 0.42 to 10.66, 3952 games), compact v1 vs SF16 classical +39.78 (33.41 to 46.18, 4000 games). WhiteBox 2 reports +69.5 +/-10.4 Elo against SF16 classical at short time control; tables fitted from SF19 black-box evaluations and search/scale constants retuned. It is NOT a pure mechanistic intervention and remains much weaker than full NNUE SF19. No independent build/match reproduction in this C3X stage. Do not claim C3X novelty over these baselines.

## Next implementation
Implement a reusable inspector/trace reader with source-version adapters, exact tensor and scalar readout parity, a feature discovery module, explicit distilled baseline, matched geometric/control grouping and held-out engine decision comparison. Reuse the existing R82/R83 evidence and temporal action pipeline. Keep one local runner and no automatic live game integration. Compare source-known computation versus unknown learned semantics. Treat external results as author-reported until independently reproduced.
