"""Depth-bounded, legal scout for the strongest distinct move in top MultiPV."""
from __future__ import annotations
import chess
import chess.engine

DEPTH = 9
MULTIPV = 3
SCHEMA = "c3x-distinct-rival-scout-v1"


def select_distinct_rival(board: chess.Board, played_uci: str,
                          engine: chess.engine.SimpleEngine, *, depth=DEPTH) -> dict:
    if type(depth) is not int or depth not in (9, 14, 18):
        raise ValueError("P9_BAD_SCOUT_DEPTH")
    if not isinstance(board, chess.Board) or not board.is_valid() or board.is_game_over(claim_draw=False):
        raise ValueError("P3_RIVAL_INVALID_OR_TERMINAL_BOARD")
    try:
        played = chess.Move.from_uci(played_uci)
    except (TypeError, ValueError) as exc:
        raise ValueError("P3_RIVAL_BAD_PLAYED_MOVE") from exc
    if played not in board.legal_moves:
        raise ValueError("P3_RIVAL_PLAYED_MOVE_NOT_LEGAL")

    count = min(MULTIPV, board.legal_moves.count())
    infos = engine.analyse(
        board, chess.engine.Limit(depth=depth), multipv=count,
        game=object(), info=chess.engine.INFO_ALL
    )
    if isinstance(infos, dict):
        infos = [infos]
    if len(infos) != count:
        raise ValueError("P3_RIVAL_MULTIPV_INCOMPLETE")

    candidates = []
    seen = set()
    for rank, info in enumerate(infos, 1):
        pv = info.get("pv") or []
        if not pv or pv[0] not in board.legal_moves:
            raise ValueError("P3_RIVAL_ILLEGAL_SOURCE_PV")
        move = pv[0]
        if move.uci() in seen:
            raise ValueError("P3_RIVAL_DUPLICATE_SOURCE_MOVE")
        seen.add(move.uci())
        if (type(info.get("depth")) is not int or info["depth"] < depth
                or type(info.get("nodes")) is not int or info["nodes"] <= 0
                or info.get("score") is None):
            raise ValueError("P3_RIVAL_INCOMPLETE_SOURCE_SCORE")
        pov = info["score"].pov(board.turn)
        bound = (
            "both" if info.get("lowerbound") and info.get("upperbound")
            else "lower" if info.get("lowerbound")
            else "upper" if info.get("upperbound") else "none"
        )
        candidates.append({
            "rank": rank,
            "uci": move.uci(),
            "san": board.san(move),
            "score_cp": pov.score(),
            "mate_plies": pov.mate(),
            "bound": bound,
            "depth": info["depth"],
            "nodes": info["nodes"],
        })
    rival = next((x for x in candidates if x["uci"] != played.uci()), None)
    if rival is None:
        raise ValueError("P3_RIVAL_NO_DISTINCT_TOP_CANDIDATE")
    return {
        "schema": SCHEMA,
        "played_uci": played.uci(),
        "played_san": board.san(played),
        "rival": rival,
        "scout_candidates": candidates,
        "selection_rule": "FIRST_STOCKFISH_MULTIPV_RANKED_MOVE_DISTINCT_FROM_PLAYED",
        "depth": depth,
        "multipv": count,
        "score_perspective": "SIDE_TO_MOVE",
        "not_global_best_proof": True,
        "not_independent_referee": True,
        "not_objective_chess_truth": True,
    }
