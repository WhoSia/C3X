# The twelve empty phase cells: triage and pinned_sf lines (2027-01-01)

**Sentence for a learner: none.** A check of the checker. Preregistration:
[PHASE_CELLS_PREREG_20270101.md](PHASE_CELLS_PREREG_20270101.md) (`6078c363`), frozen
before the triage script, the new facts and any engine run. Base `8a35c642`.

## Result

Per-phase counts did not move, as predicted: opening 4/5, middlegame 1/8,
tactics 4/8, endgame 3/8. No category was added and no declared demand was edited.
Of the 12 empty cells in the middlegame and endgame:

- 5 are **over-declared**: no rival formulation supports the demand for that move.
- 3 are **fact too narrow**: a rival fact supports it, the one-ply fact did not look.
- 2 are plan cells: a pinned_sf three-ply line now exists; that proves plumbing only.
- 2 are prophylaxis cells: HOLD by construction, no engine line sets the evidence.

## The 8 cells that said "no" (`c3x_phase_cell_triage.py`, 8 of 8 as predicted)

| Cell | Move | Rival fact | Hangs | Verdict |
|---|---|---|---|---|
| M1 weakness_exploitation | Rc7 | attacks undefended pawn | yes | fact too narrow |
| M2 pawn_structure | e4 | defended-pawn count changes | yes | fact too narrow |
| M3 king_safety | h3 | king flight squares increase | no | fact too narrow |
| M3 weakness_exploitation | h3 | none | no | over-declared |
| E1 opposition | Kd4 | none | no | over-declared |
| E3 pawn_structure | d5 | none | yes | over-declared |
| E3 king_activity | d5 | none | yes | over-declared |
| E3 promotion_race | d5 | none | yes | over-declared |

Reading it. "Fact too narrow" means a different formulation fires, not that the
demand is right in chess: in M1 and M2 the moved piece can be taken (M1 `Rc7`
loses the rook in the engine line below). E1 `Kd4` gives up the opposition, so the
audit, which asks about the played move only, cannot ask whether the concept
explains why a move fails. That is the contrast C3X exists for, and is not tested
here (inference, not measured). E3 `d5` runs into a pawn that blocks it and is not
passed. The verdict is "no rival formulation tried here", with no engine.

## Additions (no new category)

- `attacks_backward_pawn`: no own pawn level or behind on a neighbour file and the
  stop square hit by an enemy pawn. Operational only; its literature origin is
  UNVERIFIED. It fires on no fixture, as predicted.
- Pawn against king: now `passed_pawn_inside_enemy_king_square` or `..._outside_...`,
  complementary, from a timing search along the pawn's file.
- **Self-correction.** The earlier fact used the plain square rule and said
  "outside" for a king standing next to the pawn (king c1, pawn d2). The rule
  holds only for a king in front. A game-tree oracle in the tests (own king
  ignored; the enemy king wins by capturing or blocking) found it; the plain rule
  is kept as a mutant and the oracle must reject it. No fixture was affected.
- Sequence: tests `ddfdcec5` (red), control fixes `a6309030` (an old control now
  expects the new inside fact; the harness now skips a king placed on the pawn's square), then
  the implementation `1b161f9a`. Tests alone were red at `ddfdcec5`.

## The four engine cells (`c3x_phase_plan_check.py`)

Stockfish 16 `68e1e9b3` built here, net `nn-5af11540bbfe` (sha256 prefix matches the
name), `bench` 2,593,605 nodes (equal to the pin), Threads 1, Hash 16, depth 20,
`searchmoves` the fixture move, MultiPV 1. Rerun gave identical output.

| Cell | Line (pinned_sf) | Score, mover | Verdict |
|---|---|---|---|
| M1 multi_move_plan | Rc7 Rxc7 Ne1 | -550 cp | agree: plumbing only |
| M2 pawn_break_plan | e4 dxe4 Ng5 | +513 cp | agree: plumbing only |
| M3, E1 prophylaxis | none | | unverified |

`agree` shows that a three-ply pinned_sf line starting with the move exists. It does
not show a plan: the M1 line opens with the move being captured. The M2 score comes
from White's extra knight in the fixture, not from `e4`. The audit stays engine-free
and its counts are unchanged. Wiring these two lines in would lift the middlegame to
3/8 by checks that cannot fail on a bad move; I have not done that (construction
circularity). It is for the owner to decide.

## Limits and what stays HOLD

- Triage uses one-ply geometry and my own rival list; another list could flip a cell.
- Twelve synthetic cells say nothing about frequency on real positions.
- Prophylaxis stays unverified for any engine line.
- Candidates: ask whether the audit should also test concepts that explain a
  rejected alternative; measure how often the rival facts fire on real games.
