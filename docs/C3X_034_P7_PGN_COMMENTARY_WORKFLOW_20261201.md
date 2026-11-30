# C3X Track B P7 — PGN-first practical commentary workflow
2026-12-01 KST. Research version 0.34 remains ACTIVE; this is a Track B product increment, not a scientific promotion.

## Why this work
Reopened the early C3X 1–3 archive, the midline 17/19–23 records, and the recent 27–36 conversation lineage alongside the current two-track constitution, P1–P6 code, R36 ledger, and current Notion collaboration record. The founding question remains contrastive: explain why the played/selected move differs from a near-equal alternative, not merely narrate the PV. The older I10 ECL/PGN path already had legal replay and typed evidence selection, while the newer P1/P2/P3 browser product had a manual FEN + two-move entry path. P7 connects these rather than replacing either.

## Implemented
- `product/c3x_pgn_import.py`: strict one-game PGN parser, standard starting position only, mainline only, 256 KiB PGN text cap, 400-ply cap, parser/error/legal/terminal checks. Multiple games and custom-start FENs fail closed. Every selected half-move exports the pre-move FEN and full preceding UCI stack.
- `/api/pgn`: bounded local same-origin import; no engine invocation and no external upload.
- Browser PGN timeline: choose any imported mainline half-move, load its pre-move position and complete history, set the actual played move as candidate A.
- `product/c3x_rival_scout.py` and `/api/rival`: one depth-9 Stockfish MultiPV search, up to three candidates, select the first ranked legal move distinct from the played move as candidate B. Preserve rank, cp/mate, bound, nodes and SIDE_TO_MOVE score perspective. This is a scout from a fixed finite list, not global-best proof or independent referee. User can manually override candidate B.
- Request-level Quick/Audit selector: Quick depth 8/10 is explicitly preliminary; Audit depth 8/10/14/18/22. The profile is validated and passed per /api/analyze request, not silently fixed by server startup. Both profiles remain finite-depth fixed-pair analysis, not confidence intervals, global best proof, or chess truth.
- Existing P1/P2 evidence packet, reply probes, conditional strategy tree, source-replayed clauses, mirror sensitivity and Markdown export remain available. History-dependent operations stay disabled where the downstream method does not preserve history.

## Verification
- [R52 CI 46459622283](https://github.com/WhoSia/C3X/actions/runs/46459622283) SUCCESS; job 141991961513. Unit suites: depth stability 6, two-move product 15, local web 26, PGN import 5, rival scout 4; JavaScript syntax and actual pinned Stockfish quick/audit run passed.
- Actual low-material pinned SF16 example: Quick gap d8/d10 = -29/0 cp; Audit d8/d10/d14/d18/d22 = -29/0/0/-14/-648 cp. Both remain UNRESOLVED under the fixed-pair gate. This is an important calibration demonstration: deeper search can change the measured finite-horizon gap dramatically; it does not automatically establish the true move value.
- [P3-V actual Chromium acceptance 46459757062](https://github.com/WhoSia/C3X/actions/runs/46459757062) SUCCESS; job 141992420724. Real desktop/mobile Chromium against locally built upstream Stockfish16; 64 squares, legal move selection, actual engine analysis, P4 eight strategy leaves, P5 three mirror depths, P6 eight rule-replayed Korean clauses and downloads all passed. P7 actual browser assertions: four PGN plies; selected played move e7e5; depth-9 distinct rival d7d5; one preceding half-move retained; Quick commentary; Audit profile returned and rendered at depths 8/10/14/18/22; zero browser exceptions.
- [Browser evidence artifact](https://github.com/WhoSia/C3X/actions/runs/46459757062) artifact 15399295653, 1,863,183 bytes, SHA-256 `b54bf53593f29a14585644058a3957ed343b163f6271002271634b40fbaa9a29`. It contains `P7_BROWSER_PGN_COMMENTARY.png`, `P7_BROWSER_PGN_COMMENTARY.json`, and `P7_BROWSER_AUDIT_PROFILE.json`, plus P3–P6 receipts.
- The PGN browser fixture is a workflow acceptance fixture, not a chess-strength benchmark.

## Boundaries
This is not full automatic commentary of every move. It does not select moments across a game, rank strategic salience, explain all legal opponent replies, or prove original Stockfish decision causality. No independent engine adjudication, competitor superiority, human preference, learner improvement or calibrated trust claim was tested. The service benchmark T04 remains `CLAUDE_FIRST_RESULTS_REPORTED_BUNDLE_HOLD`; collaborator-reported label-swap and service observations are not treated as independently reproduced results. No Track A result is used as product-quality evidence.

## Next work — Track B
1. **P8 full-game moment triage:** use the imported timeline to expose every ply and build a pre-outcome salience queue. Include quiet 30–100 cp positions; do not rely only on checks/captures/castling. Compare trigger-selected moments with all-ply/stratified review and report coverage.
2. **Contrastive claim robustness:** for each generated explanation, freeze evidence, swap A/B labels and require directionally correct changes. Reproduce the collaborator-reported BinProp both-label plausibility issue before using it as a conclusion. Test factual clauses separately from strategic interpretation.
3. **Blinded human evaluation:** compare PV-only, deterministic evidence commentary, and evidence-linked conditional strategy commentary on disjoint positions. Score factual correctness, contrastive specificity, usefulness for the next decision, uncertainty calibration and reading burden separately. Do not start with a single weighted quality score.
4. **Prospective source admission:** freeze games, ply/length/result strata, claimable-draw/history status, duplicate policy and near-equal/quiet strata before reading outcomes.

0.34 remains active. P7 establishes a usable entry path and reproducible browser behavior, not a validated chess commentator.
