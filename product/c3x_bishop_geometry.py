"""Bishop-level geometric measurements; no legality, value or neural claims.

Board is the oracle's a1-first 64-character occupancy string.
Keep identities and individual dimensions, not a scalar good/bad label.
"""
from dataclasses import dataclass

DIAGONALS = ((1, 1), (1, -1), (-1, 1), (-1, -1))
CENTER = frozenset((27, 28, 35, 36))


def square_color(s):
    return (s % 8 + s // 8) % 2


def rays(s):
    for dx, dy in DIAGONALS:
        x, y = s % 8 + dx, s // 8 + dy
        ray = []
        while 0 <= x < 8 and 0 <= y < 8:
            ray.append(y * 8 + x)
            x, y = x + dx, y + dy
        yield tuple(ray)


@dataclass(frozen=True)
class BishopProfile:
    square: int
    own_same_color_pawns: int
    enemy_same_color_pawns: int
    empty_targets: int
    enemy_targets: int
    own_pawn_blocked_rays: int
    own_other_blocked_rays: int
    pawn_removal_gain: int
    center_targets: int


def _scan(board, square):
    piece = board[square]
    own = lambda p: p != '.' and p.isupper() == piece.isupper()
    targets, blockers = [], []
    for ray in rays(square):
        for target in ray:
            p = board[target]
            if not own(p):
                targets.append(target)
            if p != '.':
                blockers.append(p)
                break
    return targets, blockers


def bishop_profile(board, square):
    if (not isinstance(board, str) or len(board) != 64 or
            set(board) - set('.PNBRQKpnbrqk') or type(square) is not int or
            not 0 <= square < 64 or board[square] not in 'Bb'):
        raise ValueError('BISHOP_GEOMETRY_INPUT')
    pawn = 'P' if board[square] == 'B' else 'p'
    enemy_pawn = pawn.swapcase()
    color = square_color(square)
    targets, blockers = _scan(board, square)
    own = lambda p: p != '.' and p.isupper() == pawn.isupper()
    # This is an occupancy counterfactual, not a legal move or isolated value intervention.
    removed = board.replace(pawn, '.')
    expanded, _ = _scan(removed, square)
    return BishopProfile(
        square,
        sum(p == pawn and square_color(i) == color for i, p in enumerate(board)),
        sum(p == enemy_pawn and square_color(i) == color for i, p in enumerate(board)),
        sum(board[i] == '.' for i in targets),
        sum(board[i] != '.' for i in targets),
        sum(p == pawn for p in blockers),
        sum(own(p) and p != pawn for p in blockers),
        len(expanded) - len(targets),
        len(CENTER.intersection(targets)),
    )


def profiles(board):
    if not isinstance(board, str) or len(board) != 64 or set(board) - set('.PNBRQKpnbrqk'):
        raise ValueError('BISHOP_GEOMETRY_INPUT')
    return [bishop_profile(board, i) for i, p in enumerate(board) if p in 'Bb']
