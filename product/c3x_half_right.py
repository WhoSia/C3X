"""Was half of a mistake right: the square but not the piece, or the piece but not the square?

COMMENTARY_GUIDE, the form "자리는 맞는데 기물이 틀렸다". B is the played mistake, A the
best other move, L what B loses against A.

  SQUARE  A goes to the same square with another piece
  PIECE   A moves the same piece to another square

That A and B share something is a coincidence until the shared part is shown to matter:
the best move that does NOT share it (another square, another piece) must lose at least
half of L too, at every depth of DEPTHS. Then the half is NEEDED. If such a move is as
good, it is not (FREE); if the depths disagree, UNCLEAR. If the rules leave no move
outside (a king in check, one square to go to), the half was FORCED and saying it is empty.
It is empty too that an ATTACKED piece had to move (attacked by something cheaper, or
attacked and unguarded): everybody sees that, so told() leaves it out.

The sentence speaks about these searches, never about what the player had in mind.
Castling moves king and rook and is neither kind; nor is a promotion to another piece.
"""
import chess

import c3x_move_idea as M
import c3x_scene_facts as F
from c3x_only_reply import DEPTHS, LOSS, keeps, scores


def kind(board, a, b):
    """SQUARE, PIECE or None for best move a and played move b."""
    if board.is_castling(a) or board.is_castling(b) or (a.from_square == b.from_square) == (a.to_square == b.to_square):
        return None
    return "SQUARE" if a.to_square == b.to_square else "PIECE"


def outside(board, b, which):
    """Legal moves that do not share the half in question with b."""
    part = (lambda m: m.to_square) if which == "SQUARE" else (lambda m: m.from_square)
    return [m for m in board.legal_moves if part(m) != part(b)]


def attacked(board, b):
    """Did the piece of b have to move anyway, as anybody sees?"""
    me, at = board.turn, b.from_square
    hits = board.attackers(not me, at)
    worth = F.WORTH[board.piece_type_at(at)]
    return bool(hits) and (not board.attackers(me, at) or any(F.WORTH[board.piece_type_at(s)] < worth for s in hits))


def judge(engine, board, b, a, best, lost):
    """Card for a mistake b with best other move a; best and lost are lists over DEPTHS."""
    which = kind(board, a, b)
    card = {"half": which, "status": None, "attacked": attacked(board, b)}
    if which is None:
        return card
    rest = outside(board, b, which)
    if not rest:
        return {**card, "status": "FORCED"}
    other, line = scores(engine, board, rest)
    if None in (*other, *best, *lost):
        return {**card, "status": "HOLD"}
    # The best move outside is a mistake as well if the opponent keeps half of L after it.
    verdict = keeps(best, [-x for x in other], lost)
    return {**card, "outside": line[:1], "outside_cp": other, "status": {"PUNISHES": "NEEDED", "FAILS": "FREE"}.get(verdict, "UNCLEAR")}


def measure(engine, board, b, loss=LOSS):
    """Search b and its rivals, then judge. NO_LOSS if b is no mistake at every depth."""
    best, line = scores(engine, board, M.rivals(board, b))
    own, _ = scores(engine, board, [b])
    card = {"fen": board.fen(), "move": b.uci(), "san": board.san(b), "best_cp": best, "own_cp": own, "better": line[:1]}
    if None in (*best, *own) or not line:
        return {**card, "half": None, "status": "HOLD"}
    lost = [x - y for x, y in zip(best, own)]
    card["loss_cp"] = lost
    if min(lost) < loss:
        return {**card, "half": None, "status": "NO_LOSS"}
    a = chess.Move.from_uci(line[0])
    return {**card, "better_san": board.san(a), **judge(engine, board, b, a, best, lost)}


def told(card):
    return bool(card) and card.get("status") == "NEEDED" and not (card["half"] == "PIECE" and card["attacked"])


def words(board, card):
    """One sentence, or None. Only the square is told (HALF_RIGHT_20261228).

    "The rook has to move, but to c6" was removed after reading: equally bad moves that
    nobody played fit it as often, and mostly no third square works either, so that it
    says no more than the name of the better move.
    """
    if not told(card) or card["half"] != "SQUARE":
        return None
    a, b = (chess.Move.from_uci(x) for x in (card["better"][0], card["move"]))
    pa, pb = (F.NAMES[board.piece_type_at(m.from_square)] for m in (a, b))
    here = chess.square_name(b.to_square)
    if pa == pb:  # two rooks, two knights: name them by where they stand
        pa, pb = (f"{chess.square_name(m.from_square)} {p}" for m, p in ((a, pa), (b, pb)))
    does = f"{here}에서 잡는 것" if board.is_capture(b) else f"{here}에 두는 것"
    return f"{does}은 맞지만 {F.with_(pb, '이', '가')} 아니라 {F.with_(pa, '이어야', '여야')} 합니다. 다른 칸으로 가는 수는 적어도 이 손해의 절반을 봅니다"
