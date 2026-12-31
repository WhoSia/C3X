# Preregistration: the 12 empty phase cells (2027-01-01, base 8a35c642)

Frozen before the triage script exists, before any new fact exists and before
any engine. Target: Product. Learner answer: none. No new category is added;
the two additions below extend facts of existing concepts.

## 1. Triage of the 8 "fact says no" cells

Question per cell: is the declared demand too broad (**over-declared**) or is
the one-ply fact too narrow (**fact too narrow**)? Rule, frozen:

- **fact too narrow** iff at least one *rival fact* below moves in the
  direction the concept names for that move.
- **over-declared** iff no rival fact does.
- "Hangs" (moved piece attacked and not defended, or attacked by a cheaper
  piece) is reported as a caveat column, never as a rival fact.
- The verdict means "no rival formulation tried here supports it", not "the
  demand is wrong in chess". No engine is used.

Rival facts (mover's view, after the move):

| Concept | Rival facts |
|---|---|
| weakness_exploitation | moved piece attacks an enemy pawn that is isolated, doubled, backward (section 2) or undefended |
| pawn_structure | count of own pawns defended by own pawns changes; count of own isolated pawns changes |
| king_safety | flight squares of own king (adjacent, not own-occupied, not attacked) increase |
| opposition | kings on one line with an even gap, or on a diagonal with equal even offsets |
| king_activity | king-centre or king-pawn distance falls (only a king move can do this) |
| promotion_race | a passed pawn of the mover exists after the move |

Predicted, written from the position by hand (a mismatch is reported):

| Cell | Predicted | Why |
|---|---|---|
| M1 weakness (Rc7) | fact too narrow | b7 is attacked and undefended; caveat: the rook hangs to Rc8 |
| M3 weakness (h3) | over-declared | h3 attacks no pawn; Black has no weak pawn |
| M2 pawn_structure (e4) | fact too narrow | d4 loses its pawn defender: defended pawns 2 -> 0 |
| M3 king_safety (h3) | fact too narrow | h2 becomes a flight square |
| E1 opposition (Kd4) | over-declared | Kd4 against Ke6 is offset (1,2): no opposition of any kind |
| E3 pawn_structure (d5) | over-declared | one pawn; isolated count 1 -> 1; caveat: d5 hangs to exd5 |
| E3 king_activity (d5) | over-declared | a pawn move cannot change a king-distance fact |
| E3 promotion_race (d5) | over-declared | d4 and d5 are blocked by the pawn on e6, not passed |

Expected tally: 3 fact too narrow, 5 over-declared.

## 2. Two additions (new tests are committed first, red)

**backward_pawn.** An enemy pawn is backward iff no friendly pawn stands on an
adjacent file on the same rank or behind it, and its stop square is attacked by
an enemy pawn. Operational definition only; its origin in the literature is
UNVERIFIED. New fact `attacks_backward_pawn` in `weakness_facts`.

**promotion race, pawn against king.** For a passed pawn of the mover when the
enemy has only king and pawns: besides `passed_pawn_outside_enemy_king_square`,
add `passed_pawn_inside_enemy_king_square` when the king reaches the
promotion square or the pawn first (enemy to move: king distance <= steps).
`classify` still agrees on any non-empty `promotion_facts`; the fact says a
timing relation exists, not that the race is won. An independent oracle (an
explicit king-move search, pawn pushing every turn, own king far away) must
give the same side for every enemy king square tested, or the fact is wrong.

Predicted effect on the 12 fixtures: **none**. M1 attacks b7 (a7 beside it) and
f7 (g7 beside it): neither backward. E3 has no passed pawn. The per-phase counts
stay opening 4/5, middlegame 1/8, tactics 4/8, endgame 3/8. A flipped cell
would be unexpected and must be reported as such.

## 3. The four engine cells (M1 plan, M2 plan, M3 prophylaxis, E1 prophylaxis)

Pinned engine: Stockfish 16 `68e1e9b3`, net `nn-5af11540bbfe`, `bench` =
2,593,605 nodes, Threads 1, Hash 16, `ucinewgame`, fixed depth 20. If any of
binary, net or the bench count is missing or differs: **HOLD**, name the gap.

If present: from the position before the move, `searchmoves <fixture move>`,
MultiPV 1; the line is the first three plies. Predicted: M1 and M2 plan cells
become agree, which proves the plumbing only (a line of three plies from
`pinned_sf` that starts with the move). It does not show that the line is a
plan. Prophylaxis needs `is_prophylactic`, which no engine line sets: those two
cells stay unverified whatever the engine says.
