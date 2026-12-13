# Native rule-state search matrix and no-castling literature transfer — 2026-12-13

## What changed

The previous state-contrast module accepted imported search results. This increment adds the local native-search path so C3X can collect those results from a real Stockfish binary rather than requiring manual transcription.

- `research/active/rule_state/native_c3x_rule_state_experiment.py`: runs two FEN worlds that differ only in castling rights. For each world it runs one unrestricted root search and separate forced searches for each named candidate. Each search gets a fresh python-chess game token, which requests a new UCI game and a cleared transposition table. It records root-side-to-move CP/mate, bounds, depth, seldepth, nodes, NPS, elapsed time, hashfull, PV in UCI/SAN, and exact FEN.
- The output reports unrestricted root choice separately from forced candidate scores. The pairwise difference-of-differences is withheld unless all four forced observations are finite, unbounded, non-mate and at the same completed depth. This avoids conflating root ranking with a forced search, and avoids comparing unlike-depth values.
- The script exports a ready-to-use input for the existing `state-contrast` CLI. That module cross-replays each imported principal variation in both worlds, finding the first move that is blocked and the first legal-move-set divergence.
- `product/c3x_explain_two_moves.py`: adds an `engine-default` profile for modern Stockfish builds. It does not require the legacy `Use NNUE` option or overwrite the engine's default evaluation file. It pins Threads, Hash, MultiPV, orthodox chess, full-strength settings, WDL output and no pondering where those options exist. It records binary SHA-256, engine ID, exposed EvalFile default and a hash of a candidate file if found. A file hash is not proof that the engine loaded that exact file; unresolved paths remain explicitly unresolved. Absolute local network paths are not emitted in the provenance record; only the option basename, candidate hash and resolution status are retained.
- `research/active/rule_state/castling_rights_depth75.json`: depth-75 root comparison for e4/d4 plus a separate illustrative QGD-like continuation probe after 1.d4 d5 2.c4 e6 3.Nc3 Nf6, comparing b4, Nf3 and e3 in both rights states. This is a diagnostic example, not a claim that it reproduces the user's exact b4 game.
- `--contrast-output` writes the root observation matrix in the existing state-contrast input schema, without overwriting an existing file.

A bounded continuation probe now reuses the existing C3X P4/P6 explanation path rather than inventing a second verbalizer. For the QGD-like position, the sample selects b4 and Nf3 as the two roots, builds a two-opponent-layer k=2 source-engine tree at depth 8 in each rights world, then uses P6 to replay and annotate the eight selected legal traces per world. The same probe also runs C3X's rule-based concept contrast (simple material values, passed-pawn squares, pawn islands, attacked/undefended pieces, king-ring attacked squares and immediate legal-response count). These are explicit symbolic measurements, not a learned CCC model or proof of why Stockfish chose the move. Each world contributes 18 P4 engine queries; both worlds contribute 36, in addition to the 14 root/continuation matrix searches. The P4/P6 output now carries the actual engine provenance supplied by the native session, instead of labeling a modern build as SF16. Opponent top-k coverage is not the full reply universe, and the source engine is not an independent judge.

The native search was not run here because the exact local Stockfish 20 dev binary and its network files are not available in this environment. The 2026-12-14 follow-up adds root MultiPV=3 collection and expands the fake-engine native-dispatcher suite to six tests; those six tests pass in the 50-test GitHub Actions smoke run. Modern-profile and P4/P6 provenance tests outside the smoke subset remain unexecuted. This verifies the adapter and evidence contract, not Stockfish search. No native depth-75 reversal or b4 advantage is claimed.

## Literature: a useful prior-art result, with a different experimental question

Tomašev, Paquet, Hassabis and Kramnik (2020), *Assessing Game Balance with AlphaZero: Exploring Alternative Rule Sets in Chess*, directly studies no-castling chess. The paper is now fully readable through an alternative hosted PDF text view as well as arXiv: [arXiv abstract/PDF](https://arxiv.org/abs/2009.04374) · [alternate PDF](https://chess-sharp.games/RethinkingChess.pdf). The PDF bytes still have not been acquired into the C3X library.

The most useful quantitative finding is about AlphaZero's learned opening prior, not engine centipawn scores. The 20-ply prior entropy after 1.e4 is 23.72 nats in classical chess and 27.42 in no-castling chess; after 1.Nf3 it is 29.54 and 28.40 respectively. The authors interpret this as 1.e4 becoming much less forcing in no-castling chess, with a wider set of promising defensive replies. This is not a finding that d4 outranks e4 in Stockfish.

The no-castling d4 main line in the appendix begins 1.d4 d5 2.c4 e6 3.Nc3 c5 4.cxd5 exd5 5.Nf3 Nf6 6.g3 Nc6 7.Bg2 h6 8.Kf1. Kramnik's discussion emphasizes that conventional opening lines often depend on castling, while the general principles of development and king safety remain. He describes early king evacuation and artificial-castling patterns such as Ke2/Re1/Kf1, plus flank-pawn advances that can open rook routes. One instructive sample game contains ...b5; it does not establish that b4 is best in the user's position.

Crucial experimental distinction: AlphaZero was trained from scratch for each variant (the paper reports one million training steps and 800 MCTS simulations per move). C3X's proposed Stockfish experiment instead queries one fixed, classically trained engine on two synthetic FEN roots differing only in castling rights. The former measures a policy learned for a changed rule system; the latter measures how an existing evaluation/search system reacts to a counterfactual state. Results must not be transferred as if they were the same experiment.

## Research interpretation and next use

The paper gives C3X a useful vocabulary and a hypothesis set, not a Stockfish answer:

- King evacuation and safety: the value of moving the king manually can rise when castling disappears.
- Rook activation and connection: side-pawn pushes may create routes for rooks when the usual castling mechanism is unavailable.
- Initiative and piece activity: both kings may remain exposed, making tempo and active pieces more consequential.
- Opening flexibility: the prior distribution over continuations can change even when the legal move count at the root does not.

For the user's reported e4-to-d4 reversal, the next discriminating evidence is the actual unrestricted root best move in both worlds, followed by the four isolated forced searches and their PVs. For b4, use the user's exact continuation if available; the bundled QGD-like line is only a first probe. After native results arrive, replay PVs across both worlds, inspect the first point where their legal options or continuations diverge, then connect the changed positions to NNUE feature/activation differences. Keep three levels separate: rule-level facts, observed engine/search behavior, and hypothesized strategic mechanism. Human-readable explanation is a fourth step and needs its own transfer test.

## Run locally

```powershell
python research/active/rule_state/native_c3x_rule_state_experiment.py --stockfish "C:\path\to\stockfish-20-dev.exe" --input-file research/active/rule_state/castling_rights_depth75.json --threads 1 --hash-mib 256 --output castling_rights_run.json --contrast-output castling_rights_root_contrast.json
```

The report stores the engine name, binary hash, exposed network option/default and observed search settings. The `state-contrast` CLI can then consume the exported root contrast JSON. The bundled continuation probe and all imported PVs remain separately inspectable.


## Executed sixteen-state lattice and archived neural contrasts

Source evidence commit f993d0c18217f51762bda6d86db12979ea05a040. [castling_lattice.py](../../research/active/inspector/castling_lattice.py) enumerates full-rights legal histories through bounded horizon h and classifies each by the set T of initial castling rights actually exercised, including the shared prefix. For any subset S of rights, N(S)=sum_{T subset S} H(T); a history remains legal precisely when all castling rights it exercises are retained. This applies to orthodox move legality under synthetic initial-rights removal, not draw adjudication or an engine's policy. The inverse subset Möbius transform recovers H exactly. Four illustrative lines, horizon two,42 prefixes,600 supported world/prefix comparisons; all common placements, turn, EP and clocks agree, all legal-set checks agree, all source SF16 active-index lists agree. 48 direct perft comparisons (three pre-castling positions times16 worlds) agree with lattice counts. The four lines are examples, not best-engine PVs.

| Common prefix | None | All | Additional required-right histories |
|---|---:|---:|---|
| Initial |400|400| none |
| Italian after 3.Bc4 Nf6 |901|930| K:29 |
| QGD-like after 3.Nc3 Nf6 |1029|1029| none |
| QGD-like after 4.b4 |1047|1047| none |
| 1.d4 d5 2.Nc3 Nc6 3.Bf4 Bf5 4.Qd2 Qd7 |1151|1219| Q:34, q:33, Qq:1 |
| QGD black-short example before ...O-O, ply9 |1205|1244| k:39 |

On the double-long example, Q alone gives1185, q alone1184, Qq gives1219. This exactly isolates one two-ply history that requires both rights, not a CP interaction. The Italian illustrative line reaches8 worlds after white castles,4 after black castles. Unavailable prefixes have zero supporting histories (not zero engine value). SF16 source HalfKA_v2_hm indices depend on pieces, squares and perspective king, not castling rights: for identical active inputs, fixed raw NNUE parameters and bucket, raw forward output must coincide. Actual original weight bytes still unavailable. Upstream [half_ka_v2_hm.cpp](https://github.com/official-stockfish/Stockfish/blob/68e1e9b3811e16cad014b590d7443b9063b3eb52/src/nnue/features/half_ka_v2_hm.cpp) blob19ebb15fca4c394e88df3138f584f3f5032acd0a; [position.cpp](https://github.com/official-stockfish/Stockfish/blob/68e1e9b3811e16cad014b590d7443b9063b3eb52/src/position.cpp) blob2a9d798ff7d0d85afa60c75f35646b7e4b399ef6 includes rights in Zobrist key. Thus raw NNUE input invariance does not imply same search state or outer evaluation; no extrapolation to SF20 internals.

[castling_traces.py](../../research/active/inspector/castling_traces.py) scans the576 locked archived B/C cases and joins the11 with actual castling candidates to source input churn, recorded activation differences and exact Shapley receipt (10/11 available). Median input symmetric difference opponent/mover6/56, median per-coordinate mean absolute activation difference0.893229/3.623698. The 11 include two long-vs-short castle comparisons. Top absolute groups vary, no named castle neuron established. None have comparable equal-depth finite search gaps; no new search. Trace data concern actual candidate child positions, not a pure rights-only intervention.

[product factorial module](../../product/c3x_rights_factorial.py) decomposes a full16-cell integer candidate gap table into baseline,15 anchored interaction coefficients and four mean marginal effects (denominator8), with HOLD for missing/bounded/mixed-depth forced values; keeps unrestricted observations separate. Dispatch test uses an injected fake callback (96 calls over two repeats), not Stockfish. Four local tests passed including48 direct perft checks. The native driver now exposes --all-rights using the existing engine session and one unrestricted + two isolated forced searches per world. Root-only input required, no continuation probes/contrast export. A depth16 diagnostic fixture is supplied; use depth75 only intentionally. Native CLI itself not executed here. Following actual CI49065922454 failure due to two earlier disallowed paths, driver and previous depth75 fixture were relocated atomically to research/active/rule_state, existing test import and documented commands updated, without weakening layout policy (commit360c5d09deac407e955bf2920af71826011d8dec). Post-relocation native test not executed.

```powershell
python research/active/rule_state/native_c3x_rule_state_experiment.py --stockfish "C:\path\to\stockfish.exe" --input-file research/active/rule_state/castling_rights_factorial_depth16.json --all-rights --output castling_factorial.json
```

Local research replay from root with PYTHONPATH=.;research/active/inspector on Windows (colon on POSIX):

```sh
python research/active/inspector/castling_lattice.py --output lattice.json
python research/active/inspector/castling_traces.py B.zip C.zip EXACT.zip --output traces.json
python -m unittest discover -s research/active/inspector -p test_castling_lattice.py -v
```

[Verified result archive](https://drive.google.com/file/d/1UMZdPA9ORCVDTS7DYUa_NQn3E9W01djq/view)13641 bytes SHA256 5d6c571c06d787bf919e478c55e0f93cb83653341cd0f62e23d519c0cf37d8e8; downloaded bytes, CRC and all6 member hashes match. Lattice SHA bb15530fae7b5d13d4c428548850ac53feed0ceed756eee0f8c4173745558d12, trace SHA2c16bc7b6f0ccf28e0b969a9c02538f2108548540b853c91ecb2dae66aa45dc5. Four executed source/test blobs read back exact. Missing ledger metadata unchanged (9 entries,8842 bytes, SHA281526a42ddcb0235a775539e3b950e4412af5252763bee4c51bdeb90a2452db). No new full literature acquisition, formal note, Notion edit, original network or engine execution. Next real task: acquire/run explicit modern engine, test root preference and matched-prefix CP transmission separately from legal-history counts; follow actual PVs and explain strategic plan differences.


## Adaptive hypercube edge atlas — C3X 42

The sixteen-state root-only collector now feeds [castling_edge_atlas.py](../../research/active/rule_state/castling_edge_atlas.py). Four independent rights bits form a 4-dimensional Boolean hypercube: 16 worlds and 32 one-right edges (eight contexts per right). The atlas compares each edge without collapsing three different observations:

1. **Unrestricted best-move change** — whether the engine's root best move changes when one right is added.
2. **Unrestricted root-score change** — the searched root-side-to-move CP delta. This is a search result, not a static evaluation.
3. **Forced candidate-gap change** — the change in (candidate A CP − candidate B CP), including strict sign reversal.

The output distinguishes BOTH, ROOT_ONLY, GAP_ONLY, SENSITIVITY_ONLY, MIXED and PARTIAL evidence. Missing, bounded, mismatched-depth, mismatched-FEN or internally inconsistent forced rows are never silently converted to zero. Repeat disagreement is preserved rather than averaged into a false stable result. The input validator also checks candidate order, the 16 unique rights masks, common base position, actual forced-search depth and the stored CP-gap arithmetic.

The follow-up policy retains the no-rights versus all-rights endpoint as the deeper-strategy baseline, selects at most one informative single-right edge per dimension, then fills remaining slots with the strongest additional contexts (default cap: four single-right pairs). Each selected pair is directly reusable as rights_a/rights_b in the existing two-world driver, with the same base FEN and continuation probes. The all-rights CLI result now includes this plan automatically.

**Earlier local verification:** 16/16 edge-atlas tests passed before the MultiPV=3 extension. The 2026-12-14 GitHub Actions smoke run now executes 20 edge-atlas tests and 6 native-dispatcher tests (50 tests total across the smoke suite); all passed. The full verify_local.py suite and native Stockfish run remain unexecuted.

## 2026-12-14 follow-up — root MultiPV=3 ranking channel

The native dispatcher now accepts --root-multipv 1..5; the default remains 1. With --root-multipv 3, unrestricted root searches request three ranked PVs, while every forced-candidate search remains MultiPV=1. The same root width is applied to continuation-probe unrestricted searches. The output retains rank, first move, CP, depth, bound, full UCI PV and SAN PV for each line, plus an explicit multipv_complete flag. A set is complete only when all requested lines are present, their depths agree and meet the requested depth, all scores are finite and unbounded, no line is a mate score, and the first moves are unique.

The factorial summary records the requested root width and rejects an observer that silently fails to return it. The edge atlas now compares top-three membership and ordering separately, records moves entering/leaving the shortlist and rank shifts for shared moves, and can select a top-three-only edge for follow-up even when the existing best-move and forced-gap channels remain unchanged. Missing or incomplete PV sets become TOP3_PARTIAL; mixed widths are rejected. The existing best-move / forced-gap classification is not overwritten by the top-three channel.

**Interpretation guard:** MultiPV width changes search allocation, so root CP values from MultiPV=1 and MultiPV=3 are not directly comparable. The top three are an engine-ranked shortlist, not all legal moves, not the worst adversarial reply and not a complete strategy tree. Forced candidate gaps remain separate single-PV observations. This preserves the R25 coverage warning.

The existing repo-hygiene workflow now runs the repository's verify_local.py --mode smoke after the layout check. The 2026-12-14 run passed 50 tests: 6 CLI-adapter, 18 archived-evidence, 20 edge-atlas and 6 native-dispatcher tests. No actual Stockfish binary or network was run.

Suggested local runs (choose fresh output paths; the driver refuses to overwrite):

- Depth16 all-rights matrix: `python research/active/rule_state/native_c3x_rule_state_experiment.py --stockfish <stockfish-20-dev.exe> --input-file research/active/rule_state/castling_rights_factorial_depth16.json --all-rights --root-multipv 3 --output castling_factorial_multipv3.json`
- Depth75 QGD-like continuation probe: `python research/active/rule_state/native_c3x_rule_state_experiment.py --stockfish <stockfish-20-dev.exe> --input-file research/active/rule_state/castling_rights_depth75.json --root-multipv 3 --output castling_depth75_multipv3.json`

The first run isolates all 16 root-rights worlds; the second retains the separate QGD-like continuation probe for b4, Nf3 and e3. The second fixture is illustrative, not the user's exact game.

**Remaining limit:** this capability is software-tested but not engine-validated. The exact Stockfish 20 dev binary/network and the user's exact b4 PGN/FEN remain unavailable here. Until those runs exist, no native score, top-three ranking result or strategic advantage is claimed.
