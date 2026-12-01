# Track B P8 — Whole-game review and interactive commentary
2026-12-01 KST. Research 0.34 remains active; product milestone P8 is separate.

## Macro development decision
Build the complete user journey before micro-optimizing explanation features. Preserve the P7 manual two-move explorer at /; link to /review. Next milestones: P9 coherent strategic commentary with typed evidence, P10 interactive coaching and candidate exploration, P11 personalized study and blinded utility evaluation. These are product milestones, not evidence of a new scientific law.

## Implemented
- One standard-start mainline PGN, up to 400 plies. Review preserves complete history. For every ply: if a distinct alternative exists, use depth-9 MultiPV scout to freeze it, then two separate depth-8 forced root searches. For a single legal move, record its forced evaluation but no contrast. Mate/bound scores remain nonnumeric; graph shows white-perspective played-move forced CP, not calibrated win probability or unrestricted evaluation.
- Product triage (outcome-informed, not prospective): reserve up to two quiet pairs with absolute gap 30–100cp; then up to three positive gaps >=100cp; then one nonfinite/bound case; fill remaining slots by absolute finite gap, ties chronological. Return all positions regardless of card selection.
- Up to 10 automatic cards: depth 8/10 comparison, existing P2 concept facts with limits, root PV and top-three opponent reply/own follow-up examples. Native legal replay supplies FEN for each interactive variation frame. User may request a card for any compared ply or deepen it to Audit d8/10/14/18/22. The selected pair is retained; no reranking as depth changes. Markdown export includes original and user-added cards.
- Local browser workspace: PGN input, all-ply timeline, white-perspective evaluation graph, selection-linked board, automatic card list, clickable PV/reply frames, Markdown download. No external PGN upload.

## First native acceptance
[CI 46584398036](https://github.com/WhoSia/C3X/actions/runs/46584398036), job142426616809, SUCCESS. Four P8 unit tests, 26 legacy local web tests and JS syntax; pinned SF16 binary SHA256 78cae269c73eb080c8a508e839dcde15ce48888b3fc4317fa3311de49e5ee7bb. Complete previously exposed Morphy Opera Game mainline: 33 plies, 32 comparable, one single legal move, 30 finite pair gaps, seven quiet 30–100cp available, two reserved, six cards, 97 scan queries (card searches additional). Selected: 1...e5 vs d5, 6...Nf6 vs Qf6, 8.Nc3 vs Bxf7+, 9...b5 vs b6, 15.Bxd7+ vs Qc3, 16.Qb8+ vs Qb7. This is a development fixture, not a quality benchmark.
Chromium initially blocked by ubuntu-latest changing to unsupported Ubuntu26.04; runner pinned to Ubuntu24.04. Record actual updated acceptance separately.

## Boundaries
The selection heuristic does not establish that these are objectively most instructive moments or that positive depth-8 gaps are true mistakes. Quiet here means no immediate capture/check/castle/promotion. Top-three response sampling is incomplete. No independent referee or calibrated learner benefit. Synchronous bounded local request; no streaming, persistent analysis cache, long-game latency benchmark, arbitrary PGN variants or automatic semantic coaching. Preserve science gates and T30/T28 independent-admission requirements.
