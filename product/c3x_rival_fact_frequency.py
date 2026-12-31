"""How often the rival facts fire on the real game moves stored in research/active.

Descriptive count only: no engine, no new download, no decision rule. The
files are annotated errors and candidates, not a random move sample, so the
shares describe these 357 moves and nothing wider.
  refutation_words    120 played moves, Corus 2004-2010 (rozim/ChessData)
  only_reply_endgame   37 played moves, tablebase endgames
  critical200         100 positions, best and bad candidate move (ACT-Eval)
Measured per move: the M3 rival fact king_flight_squares_increased, the M1
rival fact attacks_undefended_pawn, attacks_backward_pawn, the promotion_race
fact, and blunder_hangs (hang_facts, HANG_DROP_CP). Overlap: blunder_hangs on
a move that also carries an activity or weakness fact, the facts the audit
would count COVERED (false-positive coverage risk).
Exposed before commit: a prototype of this count ran on these three files.
"""
import json
from pathlib import Path

import chess

import c3x_idea_coverage as audit
import c3x_phase_cell_triage as triage
import c3x_phase_concepts as concepts

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    ("refutation_words", "research/active/dynamics/refutation_words_20261224.json", "rows"),
    ("only_reply_endgame", "research/active/dynamics/only_reply_endgame_20261225.json", "rows"),
    ("critical200", "research/active/rule_state/llm_reasons_20261228/engine_result.json", "items"),
)
FACTS = ("king_flight_squares_increased", "attacks_undefended_pawn", "attacks_backward_pawn",
         "promotion_race", "blunder_hangs")
HANG_BANDS = (-100, -200, -300, -400, -500)


def positions():
    """(sample, fen, uci) for every real game move stored in research/active."""
    out = []
    for name, rel, key in FILES:
        for row in json.loads((ROOT / rel).read_text(encoding="utf-8"))[key]:
            moves = row.get("pair") or [row["move"]]
            tags = (name + "_best", name + "_bad") if len(moves) == 2 else (name,)
            out += [(tag, row["fen"], uci) for tag, uci in zip(tags, moves)]
    return out


def move_facts(board, move):
    """Boolean one-ply facts of one legal move; no engine, no history."""
    phase = concepts.facts(board, move)
    weakness = triage.rivals(board, move, "weakness_exploitation")
    safety = triage.rivals(board, move, "king_safety")
    activity = audit._facts(board, move)[1]["piece_activity_facts"]
    hang = audit.hang_facts(board, move)
    return {
        "king_flight_squares_increased": "king_flight_squares_increased" in safety,
        "attacks_undefended_pawn": "attacks_undefended_pawn" in weakness,
        "attacks_backward_pawn": "attacks_backward_pawn" in phase["weakness_facts"],
        "promotion_race": bool(phase["promotion_facts"]),
        "blunder_hangs": hang["blunder_hangs"],
        "hang_drop_cp": hang["hang_drop_cp"],
        "activity_or_weakness": bool(activity or phase["weakness_facts"] or weakness),
    }


def frequency():
    """Counts and shares over the stored moves; no decision rule."""
    rows = [dict(sample=s, fen=f, move=u, **move_facts(chess.Board(f), chess.Move.from_uci(u)))
            for s, f, u in positions()]
    n, hangs = len(rows), [r for r in rows if r["blunder_hangs"]]
    positive = [r for r in rows if r["activity_or_weakness"]]
    both = [r for r in hangs if r["activity_or_weakness"]]
    samples = sorted({r["sample"] for r in rows})
    return {"schema": "c3x-rival-fact-frequency-v1", "moves": n, "engine": None,
            "per_move": {k: {"n": sum(r[k] for r in rows), "share": round(sum(r[k] for r in rows) / n, 4)}
                         for k in FACTS},
            "by_sample": {s: {"moves": sum(r["sample"] == s for r in rows),
                              **{k: sum(r[k] for r in rows if r["sample"] == s) for k in FACTS}}
                          for s in samples},
            "hang_overlap": {"hangs": len(hangs), "activity_or_weakness": len(positive),
                             "hang_and_positive": len(both),
                             "share_positive_among_hangs": round(len(both) / len(hangs), 4),
                             "share_hang_among_positive": round(len(both) / len(positive), 4),
                             "rows": [[r["sample"], r["fen"], r["move"], r["hang_drop_cp"]] for r in both]},
            "hang_bands": {th: sum(r["hang_drop_cp"] <= th for r in rows) for th in HANG_BANDS}}


if __name__ == "__main__":
    print(json.dumps(frequency(), indent=2, sort_keys=True))
