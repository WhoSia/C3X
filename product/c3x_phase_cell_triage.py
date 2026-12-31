"""Triage of the 'fact says no' cells of the idea-coverage audit (no engine, no new category).

Target: Product. Learner answer: none. Rule and predictions frozen in
docs/research/PHASE_CELLS_PREREG_20270101.md before this file existed.
A cell is `fact too narrow` iff a rival fact below moves in the direction its concept
names; otherwise `over-declared`. Hangs are a caveat, never a rival fact.
"""
import json

import chess
import c3x_idea_coverage as audit

PREDICTED = {("M1", "weakness_exploitation"): "fact too narrow", ("M3", "weakness_exploitation"): "over-declared",
             ("M2", "pawn_structure"): "fact too narrow", ("M3", "king_safety"): "fact too narrow",
             ("E1", "opposition"): "over-declared", ("E3", "pawn_structure"): "over-declared",
             ("E3", "king_activity"): "over-declared", ("E3", "promotion_race"): "over-declared"}
VALUE = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 99}


def _pawn_counts(board, color):
    pawns = board.pieces(chess.PAWN, color)
    files = {chess.square_file(p) for p in pawns}
    defended = sum(bool(board.attackers(color, p) & pawns) for p in pawns)
    isolated = sum(not ({chess.square_file(p) - 1, chess.square_file(p) + 1} & files) for p in pawns)
    return defended, isolated


def _flights(board, color):
    king = board.king(color)
    return sum(not (board.occupied_co[color] >> s & 1) and not board.is_attacked_by(not color, s)
               for s in chess.SquareSet(chess.BB_KING_ATTACKS[king]))


def _lines(board):
    a, b = board.king(chess.WHITE), board.king(chess.BLACK)
    dx, dy = abs(chess.square_file(a) - chess.square_file(b)), abs(chess.square_rank(a) - chess.square_rank(b))
    return (dx == 0 or dy == 0 or dx == dy) and max(dx, dy) % 2 == 0


def _hangs(after, square, mover):
    piece = after.piece_type_at(square)
    attackers = [VALUE[after.piece_type_at(s)] for s in after.attackers(not mover, square)]
    return bool(attackers) and (not after.attackers(mover, square) or min(attackers) < VALUE[piece])


def rivals(board, move, concept):
    """Names of rival facts that moved in the concept's direction (mover's view)."""
    mover, after = board.turn, board.copy()
    after.push(move)
    found = []
    if concept == "weakness_exploitation":
        for sq in after.attacks(move.to_square) & after.pieces(chess.PAWN, not mover):
            if not after.attackers(not mover, sq):
                found.append("attacks_undefended_pawn")
    elif concept == "pawn_structure":
        found += [n for n, a, b in zip(("defended_pawn_count_changed", "isolated_pawn_count_changed"),
                                       _pawn_counts(board, mover), _pawn_counts(after, mover)) if a != b]
    elif concept == "king_safety" and _flights(after, mover) > _flights(board, mover):
        found.append("king_flight_squares_increased")
    elif concept == "opposition" and _lines(after) and not _lines(board):
        found.append("opposition_line_gained")
    elif concept == "king_activity" and board.piece_type_at(move.from_square) == chess.KING:
        found.append("king_moved")
    elif concept == "promotion_race" and audit.concepts.own_passed_pawns(after, mover):
        found.append("passed_pawn_exists")
    return sorted(set(found))


def triage():
    cases = {c[0]: c for c in audit.CASES}
    rows = []
    for row in audit.coverage()["rows"]:
        if row["phase"] not in ("middlegame", "endgame"):
            continue
        for concept, verdict in row["demands"].items():
            if verdict["taxonomy_status"] != "disagree":
                continue
            board, move = audit._play(cases[row["id"]][2], cases[row["id"]][3])
            after = board.copy()
            after.push(move)
            found = rivals(board, move, concept)
            rows.append({"cell": [row["id"], concept], "move": move.uci(), "rival_facts": found,
                         "hangs_caveat": _hangs(after, move.to_square, board.turn),
                         "verdict": "fact too narrow" if found else "over-declared",
                         "predicted": PREDICTED.get((row["id"], concept))})
    return rows


if __name__ == "__main__":
    out = triage()
    print(json.dumps(out, indent=1, sort_keys=True))
    print("cells", len(out), "mismatch_with_prediction", sum(r["verdict"] != r["predicted"] for r in out))
