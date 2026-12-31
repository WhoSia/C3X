"""Rejected-alternative diagnostic: concepts a move gives up (not in idea_coverage).

Diagnostic only, no engine. The official per-phase counts (opening 4/5,
middlegame 1/8, tactics 4/8, endgame 3/8) stay as they are: this view is
reported apart as `rejected_alt_view`. A fact tagged `rejected_alternative_fact`
names a concept the position held before the move and the move destroys, for
example E1 Kd4 gives up the opposition. That concept explains the alternative
the mover did not keep, not the played move, so idea_coverage never counts it.
"""
import c3x_phase_concepts as concepts

TAG = "rejected_alternative_fact"
GIVEN_UP = {"opposition_given_up": "opposition"}


def rejected_alternative_facts(board, move):
    """One-ply facts of what a legal move gives up; no engine, no history."""
    after = board.copy()
    after.push(move)
    facts = []
    if concepts._opposed(board) and not concepts._opposed(after):
        facts.append("opposition_given_up")
    return {"tag": TAG, "facts": sorted(set(facts))}
