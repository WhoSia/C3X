"""Bind the moves a sentence names to the plies they extend (clean-room).

A sentence such as "Kd2 ..., so Black takes with Bxg2" names a line, not two
root moves. ``bind`` keeps a stack of boards: each move is tried at the tip of
the line first and then at earlier plies. After a contrast word ("while",
"whereas", "but") the root is tried first, because a new alternative starts.
A move that fits no ply after an earlier move is left unbound: a skipped reply
or a threat cannot be told apart from an invention here.
"""
from __future__ import annotations

import re

import chess

_PIECES = r"pawn|knight|bishop|rook|queen|king|폰|나이트|비숍|룩|퀸|킹"
_CONTRAST = re.compile(r"\b(?:while|whereas|but)\b|반면|지만", re.I)
# A bare square next to these words names a place, not a pawn move.
_PLACE_BEFORE = re.compile(r"(?:\b(?:the|on|to|at|from|of|a|an)\s+)$", re.I)
_PLACE_AFTER = re.compile(r"(?:-|\s*(?:" + _PIECES + r"|square|file|칸)|'s|의)", re.I)
_VALUE = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5,
          chess.QUEEN: 9, chess.KING: 100}


def _resolve(board, token):
    core = token.rstrip("!?").rstrip("+#")
    try:
        move = chess.Move.from_uci(core)
        if move in board.legal_moves:
            return move
    except ValueError:
        pass
    try:
        move = board.parse_san(core)
    except ValueError:
        return None
    return move if move and move in board.legal_moves else None


def is_place(sentence, start, end):
    """True when a bare square such as "d5" refers to the square itself."""
    if not re.fullmatch(r"[a-h][1-8]", sentence[start:end]):
        return False
    return bool(_PLACE_BEFORE.search(sentence[:start]) or _PLACE_AFTER.match(sentence[end:]))


def bind(sentence, root, pattern):
    """Return one row per move token: the board before it, or None if unbound."""
    rows, stack, last_end = [], [root], 0
    for match in pattern.finditer(sentence):
        start, end = match.span(1)
        if root is None or is_place(sentence, start, end):
            continue
        order = list(range(len(stack) - 1, -1, -1))
        if _CONTRAST.search(sentence[last_end:start]):
            order = [0] + order[:-1]
        row = {"token": match.group(1), "start": start, "end": end,
               "board": None, "in_line": len(stack) > 1}
        for index in order:
            move = _resolve(stack[index], row["token"])
            if move is not None:
                child = stack[index].copy()
                child.push(move)
                row["board"] = stack[index]
                stack = stack[:index + 1] + [child]
                last_end = end
                break
        rows.append(row)
    return rows


def board_after(rows, root, position):
    """The line position reached by the last bound move before ``position``."""
    board = root
    for row in rows:
        if row["end"] <= position and row["board"] is not None:
            board = row["board"].copy()
            board.push(_resolve(board, row["token"]))
    return board


def relative_pin(board, square):
    """True when a slider pins the piece against a more valuable piece."""
    piece = board.piece_at(square)
    if piece is None:
        return False
    for attacker in board.attackers(not piece.color, square):
        if board.piece_type_at(attacker) not in (chess.BISHOP, chess.ROOK, chess.QUEEN):
            continue
        lifted = board.copy()
        lifted.remove_piece_at(square)
        for behind in lifted.attacks(attacker) - board.attacks(attacker):
            other = lifted.piece_at(behind)
            if other and other.color == piece.color and _VALUE[other.piece_type] > _VALUE[piece.piece_type]:
                return True
    return False
