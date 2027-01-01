# Blunder-hangs quality gate and desk-reject fixes (2027-01-01)

**Sentence for a learner: none.** A check of the checker, following the Q308
adversarial experiments on the phase-cell fixtures.

## What changed

- `product/c3x_idea_coverage.py`: one-ply board fact `hang_facts(board, move)`.
  After the move, every legal opponent capture of the moved piece is tried,
  then the mover's best immediate recapture on that square. If the worst
  material change (mover's view) is at most `-300` cp (`HANG_DROP_CP`, the
  same threshold as the claim guard's `blunder_cp`), the row carries
  `blunder_hangs = true` with `hang_drop_cp` and `hang_capture`. A COVERED
  cell on such a move carries the separate warning `COVERED_BUT_HANGS`.
  **Official counts are unchanged** (opening 4/5, middlegame 1/8, tactics
  4/8, endgame 3/8). A separate top-level `quality_gated` view recounts with
  those cells as `GATED`: middlegame COVERED 0, GATED 1, UNCOVERED 7.
- Fixture result: only M1 (`Rc7`) hangs for a blunder, `Rxc7`, `-500` cp.
  M2 `e4` (`dxe4`, `-100` cp) and E3 `d5` (`exd5`, `-100` cp) are below the
  300 cp threshold and stay unflagged; the other nine rows have no hanging
  moved piece. The excluded list has exactly one item: M1 `piece_activity`
  (`rook_reaches_seventh_rank`), the middlegame's only COVERED cell.
- `product/c3x_claim_guard.py`: added `VERDICTS` member `ABSTAIN` (action
  `keep_labeled`, `label = "BLUNDER_HANGS_ABSTAIN"`, sentence field
  `abstain = true`). A plan/activity sentence with no other deterministic
  claim about a move whose moved piece hangs for >=300 cp gets the
  independent board claim `move_hangs` (`MOVED_PIECE_HANGS_NEXT_PLY`). A
  true "Rc7 is a blunder." sentence is no longer stripped when the report
  itself recommends Rc7 at -550: the `move_quality` negative check falls
  back to the same board hang fact. The English order "Rc7 attacks b7." now
  extracts `piece_attacks` like the Korean order.
- desk-reject preflight text checks: moved to `WhoSia/verichess @ cfec0ecd5a006208b8e1ffecaeb6f599934be99f`
  (Rust `desk_text` / `desk_text_checks`); the C3X copy `product/c3x_desk_reject.py`
  was removed 2027-01-02. The AI tool-noun, negated-clause and count-verdict
  fixes described here are kept in the verichess reference and its Rust port.

## Checks (local, 2027-01-01)

- `python3 -m unittest discover -s product -p "test_c3x_*.py"`: 658 tests,
  OK (15 skipped: no engine / optional tools).
- `python3 scripts/verify_local.py --mode smoke`: VERIFY PASS.
- `python3 scripts/check_breadth.py`: BREADTH_PASS;
  `scripts/check_repository.py`: LAYOUT_PASS;
  `scripts/paper_mainline/check_claim_ledger.py`: LEDGER_PASS.
- Not run here: the Node.js and native parts of `--mode full` (no Node.js
  binary or Stockfish in this container).
- desk-reject text checks (`WhoSia/verichess @ cfec0ecd5a006208b8e1ffecaeb6f599934be99f`) on the Q294 F7 and
  REV3.1 `.tex` (ai-assisted, `--allow-github-owner chessifyme`): BORDERLINE_P
  PASS, AI_DISCLOSURE PASS; AUTHOR_IDENTITY still FAIL (the `TODO(owner)`
  comment inside `\institute`).
