# Native rule-state search matrix and no-castling literature transfer — 2026-12-13

## What changed

The previous state-contrast module accepted imported search results. This increment adds the local native-search path so C3X can collect those results from a real Stockfish binary rather than requiring manual transcription.

- `product/native_c3x_rule_state_experiment.py`: runs two FEN worlds that differ only in castling rights. For each world it runs one unrestricted root search and separate forced searches for each named candidate. Each search gets a fresh python-chess game token, which requests a new UCI game and a cleared transposition table. It records root-side-to-move CP/mate, bounds, depth, seldepth, nodes, NPS, elapsed time, hashfull, PV in UCI/SAN, and exact FEN.
- The output reports unrestricted root choice separately from forced candidate scores. The pairwise difference-of-differences is withheld unless all four forced observations are finite, unbounded, non-mate and at the same completed depth. This avoids conflating root ranking with a forced search, and avoids comparing unlike-depth values.
- The script exports a ready-to-use input for the existing `state-contrast` CLI. That module cross-replays each imported principal variation in both worlds, finding the first move that is blocked and the first legal-move-set divergence.
- `product/c3x_explain_two_moves.py`: adds an `engine-default` profile for modern Stockfish builds. It does not require the legacy `Use NNUE` option or overwrite the engine's default evaluation file. It pins Threads, Hash, MultiPV, orthodox chess, full-strength settings, WDL output and no pondering where those options exist. It records binary SHA-256, engine ID, exposed EvalFile default and a hash of a candidate file if found. A file hash is not proof that the engine loaded that exact file; unresolved paths remain explicitly unresolved. Absolute local network paths are not emitted in the provenance record; only the option basename, candidate hash and resolution status are retained.
- `experiments/rule-state/castling_rights_depth75.json`: depth-75 root comparison for e4/d4 plus a separate illustrative QGD-like continuation probe after 1.d4 d5 2.c4 e6 3.Nc3 Nf6, comparing b4, Nf3 and e3 in both rights states. This is a diagnostic example, not a claim that it reproduces the user's exact b4 game.
- `--contrast-output` writes the root observation matrix in the existing state-contrast input schema, without overwriting an existing file.

A bounded continuation probe now reuses the existing C3X P4/P6 explanation path rather than inventing a second verbalizer. For the QGD-like position, the sample selects b4 and Nf3 as the two roots, builds a two-opponent-layer k=2 source-engine tree at depth 8 in each rights world, then uses P6 to replay and annotate the eight selected legal traces per world. The same probe also runs C3X's rule-based concept contrast (simple material values, passed-pawn squares, pawn islands, attacked/undefended pieces, king-ring attacked squares and immediate legal-response count). These are explicit symbolic measurements, not a learned CCC model or proof of why Stockfish chose the move. Each world contributes 18 P4 engine queries; both worlds contribute 36, in addition to the 14 root/continuation matrix searches. The P4/P6 output now carries the actual engine provenance supplied by the native session, instead of labeling a modern build as SF16. Opponent top-k coverage is not the full reply universe, and the source engine is not an independent judge.

The native search was not run here because the exact local Stockfish 20 dev binary and its network files are not available in this environment. Five fake-engine matrix tests, two modern-profile tests, and P4/P6 provenance propagation tests were added; they have not been executed here. No Stockfish result, depth-75 reversal or b4 advantage is claimed from this commit.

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
python product/native_c3x_rule_state_experiment.py --stockfish "C:\path\to\stockfish-20-dev.exe" --input-file experiments/rule-state/castling_rights_depth75.json --threads 1 --hash-mib 256 --output experiments/rule-state/castling_rights_run.json --contrast-output experiments/rule-state/castling_rights_root_contrast.json
```

The report stores the engine name, binary hash, exposed network option/default and observed search settings. The `state-contrast` CLI can then consume the exported root contrast JSON. The bundled continuation probe and all imported PVs remain separately inspectable.
