# Independent annotated-game reason corpus — proposal and intake gate

Base df23d1c. Target: Human transfer. This is a source acquisition and
evaluation protocol, not a result about C3X reason quality.

## Source candidate

[BritBase Hastings 1895](https://saund.org.uk/britbase/pgn/189508hast-viewer.html)
lists 231+ games and links directly to
[PGN](https://saund.org.uk/britbase/pgn/189508hast.pgn).
[IRLchess](https://www.irlchess.com/hastings1895_allfiles/information_hastings1895.html)
explicitly describes the 231-game collection as including annotations from
H. F. Cheshire's 1896 tournament book. The contemporary book is a historical
source, but verify attribution and distinguish any modern additions. Do not
redistribute modern notes or assume blanket rights for a compiled database.
The PGN URL returned HTTP 403 from the GPT execution environment; actual RAV,
comment, culture, and game-overlap counts are **unmeasured**. Acquire the bytes
on an authorized workstation, verify against the edition, and keep the raw
file in the existing evidence custody. Do not infer 231 annotated games from
231 game scores.

Secondary sources for a different distribution: the
[Stuttgart Chess Dataset](https://www.ims.uni-stuttgart.de/en/research/resources/corpora/chess/)
contains annotated Chess.com games; verify README, rights and annotation
quality. [Jhamtani et al. 2018](https://acl2018.org/paper/1085/) reported more
than 298k move-commentary pairs across 11k games from a social forum. Neither
source automatically supplies trustworthy explicit alternative variations or
expert reasons; check source permission and use for diversity rather than
treating scale as gold quality. Neither was downloaded or measured here.

The prior Capablanca/Lasker annotations were used to change story selection;
they are calibration, not independent confirmation. Scene matching is not
reason matching. The previous shifted-ply control was contaminated by error
clusters. Recent BritBase source exposure means individual game duplicates
must be checked against all prior cohorts, not just file names.

## Intake

Run against a locally supplied file, no automatic downloader:

    python research/active/dynamics/annotated_pgn_intake.py source.pgn --source-id hastings-1895 --out inventory.json

If the genuine source has non-UTF-8 encoding, specify --encoding explicitly.
The inventory hashes raw bytes, separates text candidates, machine directives,
NAGs, RAV origins and nested branch paths, quarantines reported parse errors,
deduplicates the mainline with starting FEN, and never exports comment text.
Multiple records of the same score may contain different notes; count the
game once and keep source-specific records. A text candidate is not an
authenticated human annotation. A tolerant PGN parser cannot certify that
every source token survived; reconcile sampled line counts against the book.
Synthetic fixtures: five passing cases; not corpus evidence.

## Before any reason comparison

1. Sample 10–20 games and verify at least 30 explicit reason anchors against
   the original edition, including non-tactical cases. Inventory comment-only,
   variation-only, both, uncertain authorship, and unusable records separately.
   Resolve in-comment SAN, missing branches, pre/post-move notes and cross
   references manually if needed; do not infer a reason merely from a RAV.
2. Define a reason atom: source ID/edition/annotator/page or note locator,
   canonical game ID and full UCI history, pre-move FEN, actual and proposed
   move, branch and actor, consequence (material, threat, prevention, plan,
   positional relation, etc.), polarity and scope/horizon. Use paraphrased
   abstract labels; preserve the distinction between explicit and inferred.
   Ambiguous references remain unknown. Two independent blinded readings;
   adjudication, not forced consensus. Compare separate actual authors when
   possible; two LLM readings are not two human annotators.
3. Freeze C3X and baselines on stripped game scores before exposing their
   outputs to labelers. Seal game/position IDs and configuration. Split by
   actual game, then hold out a different source/annotator as a transfer test.
   Exclude known duplicate games and otherwise exposed positions. Sample
   blindly by game rather than C3X success. Pilot for mechanics only; freeze
   final sample/decision rule after pilot, before inspecting held-out results.
4. Primary paired comparison: reason-level match of existing why/story against
   equal-budget PV-only and material-only baselines. Score exact move,
   legal equivalent/transposed continuation, concrete consequence, semantic
   agreement separately; another valid reason is not a contradiction.
   Unmentioned != false. Report coverage including abstentions/unknown,
   agreement on explicit atoms, independently checked contradiction,
   and per-category results with denominators. Bootstrap whole games;
   do not count correlated annotations as independent. Matched wrong actor,
   square, branch, and phase/eval-loss controls; no naive ply shift.
5. Separately test chess truth with engine replay, depth-matched noise band,
   SF16/SF17.1 where applicable, and exact tablebase answers where available.
   Historical annotators can be wrong; human alignment and engine evidence
   are independent axes. No claim of learner benefit or NNUE causality.
   Expand provisionally to 60–100 games and 100–200 anchors, then a fresh
   source; sample size and gates to be decided blind to held-out outcomes.
6. Only promote a new reason family after passing the existing chess truth
   and control gates and showing extra human reason coverage. An unsupported
   positional reason is a research hypothesis, not product output.

The separate 60-game story-depth experiment remains open: it needs a
depth-specific noise calibration and controls, not annotated PGNs. It can
run in parallel after breadth rotation.
