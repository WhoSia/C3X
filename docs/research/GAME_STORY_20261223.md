# From remarks to scenes: a commentary that says why — 2026-12-23

Claude, base main f9a374f1. Program target: Product. User direction the same
day: the move-by-move comments were too superficial.

> Corrected the same day: sentences about the end of a line used the score of
> its start; 8 of 47 in the published games were wrong
> ([audit](STORY_END_AUDIT_20261223.md)). The choice of scenes was replaced too
> ([annotators](ANNOTATOR_MATCH_20261223.md)).

## What was missing

`ideas` said how deep a move looked good and which reply refuted it. It did not
say what the refutation does, what is finally lost, what the better move
achieves, or how the position stood. It also missed the losing move of the
Evergreen Game.

## What was built

- [c3x_scene_facts.py](../../product/c3x_scene_facts.py): chess facts without an
  engine. Double and discovered check, fork, pin, free capture; lines cut only
  at quiet points; material, undeveloped pieces, king surroundings; shape
  differences restricted to [priced concepts](CONCEPT_PRICES_20261223.md).
- [c3x_game_story.py](../../product/c3x_game_story.py): picks up to seven decisive
  moves and tells each as a scene. Background is not repeated.
- **Late refutations.** When one of the next two positions contradicts a
  move's score by 150 cp, the move is read again to depth 20. In the Evergreen
  Game this finds 19...Qxf3: best down to depth 16, refuted by 20.Rxe7+, and
  19...Qh3 holds.
- One use case behind CLI `story`, web `/story` with a board for every line,
  and MCP `tell_game`; `why` is now also MCP `why_better` and `/api/why`.

[Five classical games](../user/CLASSICAL_GAMES_IDEAS.md), unedited output.

## Checks

A Legal-trap game runs end to end through the shared application: 5...Bxd1 is
the losing move, Nd5 mate the overlooked one. Tests cover each motif, material
words that agree with the evaluation, and a stock engine that must be refused.
The page was opened in a browser with the Evergreen Game: seven scenes, no
console errors.

## Not shown

- No study shows that these texts teach better, or that the chosen scenes are
  the ones a strong annotator would choose. They were read on six games by the
  author of the code.
- The sentence about what a player may have overlooked was tested at depth 14
  only ([study](HUMAN_IDEAS_20261223.md)), not for late refutations.
- Plans come from letting the opponent pass. In the Immortal Game 18.Bd6 now
  gets a plan (Re1, Bxc5, Nd6+), but not the king hunt that made it famous.

## Next

Compare the chosen scenes and named reasons with published annotations of the
same games: a check from outside that needs no learners.
