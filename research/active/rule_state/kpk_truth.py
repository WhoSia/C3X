"""Exact play in king and pawn against king, with one move forbidden.

White has the pawn. A state is won for White or drawn. `Table(ban)` solves the
game in which one side may never play one move (same piece, from, to) unless it
is in check, which is what the engine switch C3X_BLOCK_MOVES does. If a ban
leaves a side without a move and it is not in check, that is stalemate, as in
the engine. Promotion wins unless the new piece is lost at once or stalemates;
queen and rook are tried, and a ban ends its effect there.

Tested against the KPK bitbase of the pinned Stockfish 16 source
(test_castling_kpk_reasons.py).
"""
import functools

import chess
import numpy as np

W, B = 0, 1
NONE, WIN, DRAW = -1, -2, -3
SHAPE = (2, 64, 64, 48)


def index(stm, wk, bk, p):
    return ((stm * 64 + wk) * 64 + bk) * 48 + p - 8


def _pawn_hits(p, s):
    return chess.square_rank(s) == chess.square_rank(p) + 1 and abs(chess.square_file(s) - chess.square_file(p)) == 1


def _promotion(wk, bk, to):
    """Result of a new queen or rook on `to` with Black to move."""
    for piece in (chess.QUEEN, chess.ROOK):
        b = chess.Board(None)
        b.set_piece_at(wk, chess.Piece(chess.KING, True)); b.set_piece_at(bk, chess.Piece(chess.KING, False))
        b.set_piece_at(to, chess.Piece(piece, True)); b.turn = chess.BLACK
        if b.is_checkmate():
            return WIN
        moves = list(b.legal_moves)
        if moves and all(m.to_square != to for m in moves):
            return WIN
    return DRAW


@functools.lru_cache(None)
def graph():
    """(legal, check, successors [n, 10], codes [n, 10]); code = piece*4096 + from*64 + to."""
    n = int(np.prod(SHAPE))
    legal, check = np.zeros(n, bool), np.zeros(n, bool)
    succ, code = np.full((n, 10), NONE, np.int32), np.full((n, 10), -1, np.int32)
    ring = [list(chess.SquareSet(chess.BB_KING_ATTACKS[s])) for s in range(64)]
    near = [[chess.square_distance(a, b) <= 1 for b in range(64)] for a in range(64)]
    for wk in range(64):
        for bk in range(64):
            if near[wk][bk]:
                continue
            for p in range(8, 56):
                if p in (wk, bk):
                    continue
                hit = _pawn_hits(p, bk)
                i = index(B, wk, bk, p)
                legal[i], check[i] = True, hit
                k = 0
                for to in ring[bk]:
                    if near[wk][to] or _pawn_hits(p, to):
                        continue
                    succ[i, k] = DRAW if to == p else index(W, wk, to, p)
                    code[i, k] = 2 * 4096 + bk * 64 + to; k += 1
                if hit:
                    continue  # White to move with Black in check cannot occur
                i, k = index(W, wk, bk, p), 0
                legal[i] = True
                for to in ring[wk]:
                    if near[bk][to] or to == p:
                        continue
                    succ[i, k] = index(B, to, bk, p); code[i, k] = 4096 + wk * 64 + to; k += 1
                one, two = p + 8, p + 16
                if one not in (wk, bk):
                    succ[i, k] = _promotion(wk, bk, one) if one >= 56 else index(B, wk, bk, one)
                    code[i, k] = p * 64 + one; k += 1
                    if p < 16 and two not in (wk, bk):
                        succ[i, k] = index(B, wk, bk, two); code[i, k] = p * 64 + two
    return legal, check, succ, code


def ban_code(text):
    """'wPe4e5' of c3x_reason_check.code -> code, or None for a piece not here."""
    piece = {"wP": 0, "wK": 1, "bK": 2}.get(text[:2])
    return None if piece is None else piece * 4096 + chess.parse_square(text[2:4]) * 64 + chess.parse_square(text[4:6])


class Table:
    def __init__(self, bans=()):
        legal, check, succ, code = graph()
        codes = [c for c in map(ban_code, bans) if c is not None]
        self.succ = np.where(np.isin(code, codes) & ~check[:, None], NONE, succ) if codes else succ
        win, half = np.zeros(len(legal), bool), len(legal) // 2
        there = self.succ != NONE
        stuck = ~there.any(1)
        white = np.arange(len(legal)) < half
        while True:
            got = np.where(self.succ >= 0, win[np.maximum(self.succ, 0)], self.succ == WIN)
            new = legal & np.where(white, (there & got).any(1), np.where(stuck, check, (~there | got).all(1)))
            if (new == win).all():
                break
            win = new
        self.win = win

    def value(self, board):
        """1 if White wins, 0 if drawn; the board has a pawn or has lost it."""
        pawns = list(board.pieces(chess.PAWN, True))
        if not pawns:
            if board.pieces(chess.QUEEN, True) or board.pieces(chess.ROOK, True):
                piece = next(iter(board.pieces(chess.QUEEN, True) | board.pieces(chess.ROOK, True)))
                moves = list(board.legal_moves)
                return int(board.is_checkmate() or bool(moves) and all(m.to_square != piece for m in moves))
            return 0
        return int(self.win[index(W if board.turn else B, board.king(True), board.king(False), pawns[0])])


@functools.lru_cache(4096)
def table(bans=()):
    """Cached results; the 16 MB of successors per ban are not kept."""
    out = Table(bans)
    out.succ = None
    return out


def result(fen, uci, bans=()):
    """White's result after a move, best play, ban in force from the next move on."""
    b = chess.Board(fen)
    b.push_uci(uci)
    return table(tuple(sorted(bans))).value(b)


def explains(fen, better, worse, bans):
    """Does the ban remove the difference in result between the two moves?"""
    return result(fen, better, bans) == result(fen, worse, bans)
