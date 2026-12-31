"""Middlegame and endgame concept checks for the synthetic idea-coverage audit.

Target: Product. Learner answer: none (a checker diagnostic, no sentence).
Frozen 2027-01-01 before any run. H: one-ply board facts can cover opposition,
king activity, pawn-vs-king promotion timing and attacked isolated/doubled
pawns; plan concepts need a line from pinned_sf. Predicted on the 12 fixtures:
middlegame stays 1/8 (M1 attacks no isolated/doubled pawn; M1 and M2 plans have
no pinned_sf line), endgame 2/8 -> 3/8 (E2 promotes; E1 gives up the opposition;
E3 moves a pawn that is not passed). Refuted if the middlegame rises or E1/E3
turn COVERED. Plan lines come from the caller and count only on pinned_sf;
lichess_cloud or master_frequency give TRACK_CONFUSION, as in claim guard.
Attributing these names to classical authors is UNVERIFIED and not claimed.
"""
import chess
import c3x_polywdl_bridge as bridge
from c3x_concept_contrast import own_passed_pawns

SCHEMA = "c3x-phase-concepts-v1"
NEEDS = {"multi_move_plan": bridge.ENGINE_TRACK, "pawn_break_plan": bridge.ENGINE_TRACK,
         "weakness_exploitation": "geometry", "opposition": "geometry",
         "king_activity": "geometry", "promotion_race": "geometry"}
_GEOMETRY = {"weakness_exploitation": "weakness_facts", "opposition": "opposition_facts",
             "king_activity": "king_activity_facts", "promotion_race": "promotion_facts"}


def _opposed(board):
    a, b = board.king(chess.WHITE), board.king(chess.BLACK)
    same_line = chess.square_file(a) == chess.square_file(b) or chess.square_rank(a) == chess.square_rank(b)
    return same_line and chess.square_distance(a, b) % 2 == 0 and not chess.between(a, b) & board.occupied


def _catches(king, pawn, mover):
    """Timing of K against P (own king ignored): can the king capture or block along the file?"""
    file, rank, t = chess.square_file(pawn), chess.square_rank(pawn), 1
    rank = rank if mover else 7 - rank
    while rank < 7:
        for q in (rank, rank + 1):
            if chess.square_distance(king, chess.square(file, q if mover else 7 - q)) <= t:
                return True
        rank, t = (3 if rank == 1 and t == 1 else rank + 1), t + 1
    return False


def _backward(board, pawn, owner):
    """Operational: no own pawn level or behind on a neighbour file, stop square hit by an enemy pawn."""
    step = 1 if owner else -1
    file, rank = chess.square_file(pawn), chess.square_rank(pawn)
    if not 0 <= rank + step <= 7:
        return False
    if any(abs(chess.square_file(q) - file) == 1 and (chess.square_rank(q) - rank) * step <= 0
           for q in board.pieces(chess.PAWN, owner)):
        return False
    return bool(board.attackers(not owner, chess.square(file, rank + step)) & board.pawns)


def facts(board, move):
    """Deterministic one-ply facts of a legal move; no engine, no history."""
    after, mover = board.copy(), board.turn
    after.push(move)
    out = {"move_uci": move.uci(), "opposition_facts": [], "king_activity_facts": [],
           "promotion_facts": [], "weakness_facts": [], "pawn_lever_facts": []}
    if _opposed(after) and not _opposed(board):
        out["opposition_facts"].append("opposition_gained")
    if board.piece_type_at(move.from_square) == chess.KING and not board.is_castling(move):
        pawns = board.pawns
        near = lambda s: min((chess.square_distance(s, p) for p in chess.SquareSet(pawns)), default=8)
        centre = lambda s: min(chess.square_distance(s, c) for c in (chess.D4, chess.E4, chess.D5, chess.E5))
        if near(move.to_square) < near(move.from_square):
            out["king_activity_facts"].append("king_nearer_to_pawn")
        if centre(move.to_square) < centre(move.from_square):
            out["king_activity_facts"].append("king_nearer_to_centre")
    if move.promotion:
        out["promotion_facts"].append("promotes_now")
    enemy_king = after.king(not mover)
    if not after.occupied_co[not mover] & ~after.kings & ~after.pawns:
        for name in own_passed_pawns(after, mover):
            side = "inside" if _catches(enemy_king, chess.parse_square(name), mover) else "outside"
            out["promotion_facts"].append("passed_pawn_%s_enemy_king_square" % side)
    foes = after.pieces(chess.PAWN, not mover)
    files = [chess.square_file(q) for q in foes]
    for sq in after.attacks(move.to_square) & foes:
        f = chess.square_file(sq)
        if f - 1 not in files and f + 1 not in files:
            out["weakness_facts"].append("attacks_isolated_pawn")
        if files.count(f) > 1:
            out["weakness_facts"].append("attacks_doubled_pawn")
        if _backward(after, sq, not mover):
            out["weakness_facts"].append("attacks_backward_pawn")
    if board.piece_type_at(move.from_square) == chess.PAWN and not board.is_capture(move) \
            and after.attacks(move.to_square) & foes:
        out["pawn_lever_facts"].append("creates_pawn_lever")
    return {k: sorted(set(v)) if isinstance(v, list) else v for k, v in out.items()}


def classify(concept, evidence):
    """agree / disagree / unverified for one concept; reasons reuse claim guard tokens."""
    if concept not in NEEDS:
        raise ValueError("PHASE_UNKNOWN_CONCEPT")
    if not isinstance(evidence, dict):
        raise ValueError("PHASE_EVIDENCE_TYPE")
    if NEEDS[concept] == "geometry":
        value = evidence.get(_GEOMETRY[concept])
        if value is None:
            status, reason = "unverified", "MISSING_" + _GEOMETRY[concept].upper()
        else:
            status, reason = ("agree", "FACT_PRESENT") if value else ("disagree", "NO_SUPPORTING_FACT")
    else:
        pv = evidence.get("plan_pv")
        if pv is None:
            status, reason = "unverified", "MISSING_PINNED_SF_PLAN"
        elif not isinstance(pv, dict) or not isinstance(pv.get("plies"), list):
            raise ValueError("PHASE_EVIDENCE_TYPE")
        elif pv.get("track") != bridge.ENGINE_TRACK:
            status, reason = "unverified", "TRACK_CONFUSION"
        elif len(pv["plies"]) < 3 or pv["plies"][0] != evidence.get("move_uci"):
            status, reason = "disagree", "PLAN_NOT_THREE_PLIES_FROM_MOVE"
        elif concept == "pawn_break_plan" and not evidence.get("pawn_lever_facts"):
            status, reason = "disagree", "NO_PAWN_LEVER"
        else:
            status, reason = "agree", "PINNED_SF_PLAN_PRESENT"
    return {"category": concept, "status": status, "reason": reason, "evidence_needed": NEEDS[concept],
            "tier_is_evidence_level": False}
