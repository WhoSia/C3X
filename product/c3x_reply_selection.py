"""Cheap counterexample-directed reply ranking, independent of deep probe results.

A fixed geometric heuristic, not a calibrated probability or chess evaluator.
Ranks interference with a specified concrete action/target; no truth labels,
search scores, or future PVs are accepted as inputs.
"""
import chess

def rank_replies(board, candidate, action, square, piece_type, excluded=()):
    root = board.copy(stack=True)
    move = chess.Move.from_uci(candidate)
    if not root.is_valid() or root.is_game_over(claim_draw=False) or move not in root.legal_moves:
        raise ValueError("REPLY_RANK_CANDIDATE")
    root.push(move)
    follow = chess.Move.from_uci(action)
    target = chess.parse_square(square)
    if type(piece_type) is not int or piece_type not in chess.PIECE_TYPES:
        raise ValueError("REPLY_RANK_PIECE")
    legal = {m.uci() for m in root.legal_moves}
    excluded = set(excluded)
    if not excluded <= legal:
        raise ValueError("REPLY_RANK_EXCLUSION")
    if root.is_game_over(claim_draw=False):
        return []
    rows = []
    for u in sorted(legal - excluded):
        r = chess.Move.from_uci(u)
        after = root.copy(stack=True)
        capture = root.is_capture(r)
        after.push(r)
        occupant = after.piece_at(target)
        target_missing = occupant is None or occupant.color == after.turn or occupant.piece_type != piece_type
        action_illegal = follow not in after.legal_moves
        witness_now = False
        if not action_illegal and not target_missing:
            prior = target in after.attacks(follow.from_square)
            next_board = after.copy(stack=True)
            next_board.push(follow)
            witness_now = not prior and target in next_board.attacks(follow.to_square)
        # Ordinal feature hierarchy frozen before the new experiment.
        # Broad interruption first; tactical forcing only breaks ties.
        key = (int(target_missing), int(action_illegal), int(not witness_now),
               int(after.is_check()), int(capture))
        rows.append({"reply": u, "features": list(key)})
    return sorted(rows, key=lambda row: (tuple(-x for x in row["features"]), row["reply"]))

def relevance_gated_selection(engine_order, structural_order, k):
    """Preserve the top engine reply, then diversify within a screened pool.

    Both baseline and hybrid consume the same engine shortlist. The first
    slot is protected; no deep reference labels are accepted. Ranking is
    ordinal; no calibrated value/uncertainty probabilities are claimed.
    """
    if type(k) is not int or k < 1 or k > len(engine_order):
        raise ValueError("REPLY_SELECTION_K")
    if len(set(engine_order)) != len(engine_order) or len(set(structural_order)) != len(structural_order):
        raise ValueError("REPLY_SELECTION_DUPLICATE")
    if not set(engine_order) <= set(structural_order):
        raise ValueError("REPLY_SELECTION_SCOPE")
    selected = [engine_order[0]]
    selected.extend(u for u in structural_order if u in set(engine_order) and u != engine_order[0])
    return selected[:k]


def rank_target_replies(board, candidate, square, piece_type, excluded=()):
    """Action-independent target interruption proxy, without identity claims."""
    b = board.copy(stack=True)
    m = chess.Move.from_uci(candidate)
    if not b.is_valid() or b.is_game_over(claim_draw=False) or m not in b.legal_moves:
        raise ValueError("REPLY_RANK_CANDIDATE")
    b.push(m)
    if b.is_game_over(claim_draw=False):
        return []
    target = chess.parse_square(square)
    if type(piece_type) is not int or piece_type not in chess.PIECE_TYPES:
        raise ValueError("REPLY_RANK_PIECE")
    legal = {r.uci() for r in b.legal_moves}
    excluded = set(excluded)
    if not excluded <= legal:
        raise ValueError("REPLY_RANK_EXCLUSION")
    rows = []
    for u in sorted(legal - excluded):
        r = chess.Move.from_uci(u)
        child = b.copy(stack=True)
        capture = b.is_capture(r)
        child.push(r)
        p = child.piece_at(target)
        missing = p is None or p.color == child.turn or p.piece_type != piece_type
        key = (int(missing), int(child.is_check()), int(capture))
        rows.append({"reply":u,"features":list(key)})
    return sorted(rows,key=lambda r:(tuple(-x for x in r["features"]),r["reply"]))
