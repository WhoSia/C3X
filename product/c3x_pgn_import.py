"""Strict, history-preserving import of one standard-start PGN main line."""
from __future__ import annotations
import io
import chess
import chess.pgn

SCHEMA = "c3x-pgn-mainline-import-v1"
MAX_PGN_BYTES = 256 * 1024
MAX_PGN_PLIES = 400
HEADER_KEYS = ("Event", "Site", "Date", "Round", "White", "Black", "Result")


def parse_pgn_text(pgn: str) -> dict:
    if not isinstance(pgn, str) or not pgn.strip():
        raise ValueError("P3_PGN_EMPTY")
    if len(pgn.encode("utf-8")) > MAX_PGN_BYTES:
        raise ValueError("P3_PGN_TOO_LARGE")
    stream = io.StringIO(pgn)
    game = chess.pgn.read_game(stream)
    if game is None or game.errors:
        raise ValueError("P3_PGN_PARSE_ERROR")
    if chess.pgn.read_game(stream) is not None:
        raise ValueError("P3_PGN_MULTIPLE_GAMES_UNSUPPORTED")

    board = game.board()
    if board.fen(en_passant="fen") != chess.STARTING_FEN:
        raise ValueError("P3_PGN_CUSTOM_START_UNSUPPORTED")

    positions = []
    for ply, move in enumerate(game.mainline_moves(), 1):
        if ply > MAX_PGN_PLIES:
            raise ValueError("P3_PGN_TOO_MANY_PLIES")
        if not board.is_valid() or board.is_game_over(claim_draw=False):
            raise ValueError("P3_PGN_MOVE_AFTER_TERMINAL_POSITION")
        if move not in board.legal_moves:
            raise ValueError("P3_PGN_ILLEGAL_MAINLINE_MOVE")
        side = "white" if board.turn == chess.WHITE else "black"
        san = board.san(move)
        positions.append({
            "ply": ply,
            "move_number": board.fullmove_number,
            "side_to_move": side,
            "played_uci": move.uci(),
            "played_san": san,
            "display_label": (
                f"{board.fullmove_number}. {san}" if side == "white"
                else f"{board.fullmove_number}... {san}"
            ),
            "fen_before": board.fen(en_passant="fen"),
            "history_uci": [m.uci() for m in board.move_stack],
        })
        board.push(move)

    if not positions:
        raise ValueError("P3_PGN_NO_MOVES")

    headers = {
        key: str(game.headers.get(key, ""))[:160]
        for key in HEADER_KEYS if game.headers.get(key)
    }
    return {
        "schema": SCHEMA,
        "headers": headers,
        "result": str(game.headers.get("Result", "*")),
        "ply_count": len(positions),
        "positions": positions,
        "mainline_only": True,
        "history_preserved": True,
        "custom_start_supported": False,
    }
