"""What a pin sentence speaks about, and pins that are not against the king."""
from __future__ import annotations

import re

import chess

from c3x_claim_line import _PIECES

_VALUE = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5,
          chess.QUEEN: 9, chess.KING: 100}


def pin_target(sentence, start, end):
    """The square and piece word the pin keyword at [start, end) speaks about.

    "the pinned f6-knight" names the square after the word; "e2의 나이트는 핀"
    names it before. The first square of the sentence is often a move.
    """
    after = re.match(r"\s*(?:the\s+)?(?:(" + _PIECES + r")\s+on\s+)?([a-h][1-8])"
                     r"(?:[-\s](" + _PIECES + r"))?", sentence[end:], re.I)
    if after:
        return after.group(2), after.group(3) or after.group(1)
    before = list(re.finditer(r"[a-h][1-8]", sentence[:start]))
    if not before:
        return None, None
    square = before[-1]
    word = (re.search(_PIECES, sentence[square.end():start], re.I)
            or re.search(r"(?:" + _PIECES + r")(?=\s+on\s*$)", sentence[:square.start()], re.I))
    return square.group(0), word.group(0) if word else None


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
