"""Rejected-alternative diagnostic: concepts a move gives up (not in idea_coverage).

Diagnostic only, no engine. The official per-phase counts (opening 4/5,
middlegame 1/8, tactics 4/8, endgame 3/8) stay as they are: this view is
reported apart as `rejected_alt_view`. A fact tagged `rejected_alternative_fact`
names a concept the position held before the move and the move destroys, for
example E1 Kd4 gives up the opposition. That concept explains the alternative
the mover did not keep, not the played move, so idea_coverage never counts it.
"""
import json
from collections import Counter

import c3x_idea_coverage as audit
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


def rejected_alt_view():
    """Separate diagnostic view of the 12 fixtures; the official counts are unchanged."""
    cases = {c[0]: c for c in audit.CASES}
    official = audit.coverage()
    rows, per_phase = [], {}
    for row in official["rows"]:
        board, move = audit._play(cases[row["id"]][2], cases[row["id"]][3])
        given = rejected_alternative_facts(board, move)
        named = [GIVEN_UP[f] for f in given["facts"] if f in GIVEN_UP]
        status = {c: ("DIAGNOSTIC_COVERED" if c in named and v["status"] == "UNCOVERED" else v["status"])
                  for c, v in row["demands"].items()}
        rows.append({"id": row["id"], "move": row["move"],
                     "rejected_alternative_fact": given, "demands": status})
        per_phase.setdefault(row["phase"], Counter()).update(status.values())
    return {"schema": "c3x-rejected-alt-view-v1", "diagnostic_only": True, "tag": TAG,
            "rule": "a demanded concept the official audit leaves UNCOVERED is DIAGNOSTIC_COVERED "
                    "when the played move gives that concept up; official counts unchanged",
            "official_per_phase": official["per_phase"], "per_phase": per_phase, "rows": rows}


if __name__ == "__main__":
    print(json.dumps(rejected_alt_view(), indent=2, sort_keys=True))
