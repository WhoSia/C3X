"""Bind the moves a sentence names to the plies they extend (clean-room).

A sentence such as "Kd2 ..., so Black takes with Bxg2" names a line, not two
root moves. ``bind`` keeps a stack of boards: each move is tried at the tip of
the line first and then at earlier plies. After a contrast word ("while",
"whereas", "but") the root is tried first, because a new alternative starts.
A move that fits no ply after an earlier move is left unbound (skipped reply or
threat), except for the one shape in ``impossible_capture``.
"""
from __future__ import annotations

import re

import chess

_PIECES = r"pawn|knight|bishop|rook|queen|king|폰|나이트|비숍|룩|퀸|킹"
_CONTRAST = re.compile(r"\b(?:while|whereas|but)\b|반면|지만", re.I)
# A bare square next to these words names a place, not a pawn move.
_PLACE_BEFORE = re.compile(r"(?:\b(?:the|on|to|at|from|of|a|an)\s+)$", re.I)
_PLACE_AFTER = re.compile(r"(?:-|\s*(?:" + _PIECES + r"|square|file|칸)|'s|의)", re.I)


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
        gap = sentence[last_end:start]
        if _CONTRAST.search(gap):
            order = [0] + order[:-1]
        row = {"token": match.group(1), "start": start, "end": end,
               "board": None, "in_line": len(stack) > 1, "tip": stack[-1]}
        # "whereas X" starts an alternative; "while ..., so X" continues the line.
        if _CONTRAST.search(gap) and not re.search(r",\s*so\b", _CONTRAST.split(gap)[-1]):
            row["tip"] = None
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


def impossible_capture(row):
    """True when an unbound token asserts an immediate capture no piece can make.
    The target belongs to the side that just moved; a threat is left alone.
    """
    tip = row.get("tip")
    match = re.match(r"([KQRBN]|[a-h])[a-h]?[1-8]?x([a-h][1-8])", row["token"])
    if tip is None or not match:
        return False
    square = chess.parse_square(match.group(2))
    target = tip.piece_at(square)
    if target is None or target.color == tip.turn:
        return False
    name = match.group(1)
    kind = chess.PAWN if name.islower() else chess.Piece.from_symbol(name).piece_type
    return not any(move.to_square == square and tip.piece_type_at(move.from_square) == kind
                   and name in (chess.FILE_NAMES[chess.square_file(move.from_square)], name.upper())
                   for move in tip.legal_moves)


def board_after(rows, root, position):
    """The line position reached by the last bound move before ``position``."""
    board = root
    for row in rows:
        if row["end"] <= position and row["board"] is not None:
            board = row["board"].copy()
            board.push(_resolve(board, row["token"]))
    return board
