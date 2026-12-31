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

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    ("refutation_words", "research/active/dynamics/refutation_words_20261224.json", "rows"),
    ("only_reply_endgame", "research/active/dynamics/only_reply_endgame_20261225.json", "rows"),
    ("critical200", "research/active/rule_state/llm_reasons_20261228/engine_result.json", "items"),
)
FACTS = ("king_flight_squares_increased", "attacks_undefended_pawn", "attacks_backward_pawn",
         "promotion_race", "blunder_hangs")


def positions():
    """(sample, fen, uci) for every real game move stored in research/active."""
    out = []
    for name, rel, key in FILES:
        for row in json.loads((ROOT / rel).read_text(encoding="utf-8"))[key]:
            moves = row.get("pair") or [row["move"]]
            tags = (name + "_best", name + "_bad") if len(moves) == 2 else (name,)
            out += [(tag, row["fen"], uci) for tag, uci in zip(tags, moves)]
    return out
