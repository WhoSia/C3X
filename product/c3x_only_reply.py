"""How many replies punish a mistake: one only, or several?

COMMENTARY_GUIDE, column 8. A mistake B loses L against the best other move A.
A reply punishes B when it keeps at least half of L for the opponent, at every
depth of DEPTHS; it lets B off when it keeps less than half at every depth.

  ONLY     the best reply punishes and the best of all the others lets B off
  SEVERAL  the second reply punishes too
  FORCED   there is one legal reply
  UNCLEAR  the depths disagree; NO_LOSS  no loss of LOSS cp at every depth

"One reply only" is a statement about these searches. Whether people find such a
reply is another question (docs/research, unit of 2026-12-25).
"""
import chess

import c3x_move_idea as M

DEPTHS, LOSS = (14, 15, 16), 80


def keeps(best, reply, loss):
    """PUNISHES, FAILS or UNCLEAR. best: the mover's score after A; reply: the opponent's after his reply."""
    if None in (*best, *reply, *loss):
        return "UNCLEAR"
    half = [(a + r) >= l / 2 for a, r, l in zip(best, reply, loss)]
    return "PUNISHES" if all(half) else "UNCLEAR" if any(half) else "FAILS"


def scores(engine, board, moves):
    """(scores at DEPTHS for the side to move, last line) of one search over moves."""
    if not moves:
        return [None] * len(DEPTHS), []
    c = M.curve(engine, board, moves, DEPTHS[-1])
    return [c[d] and c[d][0] for d in DEPTHS], c[DEPTHS[-1]][1] if c[DEPTHS[-1]] else []


def look(board, move, reply):
    """RECAPTURE, FORCING (capture, check, promotion), ESCAPE or QUIET, by the rules.

    ESCAPE: a quiet move of a piece (no pawn) that the mistake has just attacked, or a way
    out of its check. Everybody looks at such moves first.
    """
    at = board.copy(stack=False)
    at.push(move)
    if board.is_capture(move) and at.is_capture(reply) and reply.to_square == move.to_square:
        return "RECAPTURE"
    if at.is_capture(reply) or at.gives_check(reply) or reply.promotion:
        return "FORCING"
    fresh = at.piece_type_at(reply.from_square) != chess.PAWN and at.is_attacked_by(board.turn, reply.from_square) and not board.is_attacked_by(board.turn, reply.from_square)
    return "ESCAPE" if fresh or at.is_check() else "QUIET"


def measure(engine, board, move, loss=LOSS):
    """Card for one played move; `actual` replies are judged with reply()."""
    at = board.copy(stack=False)
    at.push(move)
    best, better = scores(engine, board, M.rivals(board, move))
    replies = list(at.legal_moves)
    first, line = scores(engine, at, replies)
    card = {"fen": board.fen(), "move": move.uci(), "san": board.san(move), "better": better[:1], "best_cp": best, "first_cp": first, "replies": len(replies)}
    if None in (*best, *first) or not line:
        return {**card, "status": "HOLD"}
    x = chess.Move.from_uci(line[0])
    own, _ = scores(engine, at, [x])
    if None in own:
        return {**card, "status": "HOLD"}
    lost = [a + r for a, r in zip(best, own)]
    card.update(reply=x.uci(), reply_san=at.san(x), reply_cp=own, loss_cp=lost, look=look(board, move, x), trade=board.is_capture(move) and at.is_capture(x), second_cp=None, second=None)
    if min(lost) < loss:
        return {**card, "status": "NO_LOSS"}
    if len(replies) == 1:
        return {**card, "status": "FORCED"}
    second, other = scores(engine, at, [m for m in replies if m != x])
    verdict = keeps(best, second, lost)
    return {**card, "second_cp": second, "second": other[:1], "status": {"PUNISHES": "SEVERAL", "FAILS": "ONLY"}.get(verdict, "UNCLEAR")}


def judge(engine, board, card, reply):
    """Did this reply punish the move of the card? (verdict, scores)"""
    if reply.uci() == card["reply"]:
        return "PUNISHES", card["reply_cp"]
    at = board.copy(stack=False)
    at.push(chess.Move.from_uci(card["move"]))
    own, _ = scores(engine, at, [reply])
    return keeps(card["best_cp"], own, card["loss_cp"]), own


def words(card, told=None):
    """Two sentences, or None. `told` is the reply the text has just named, if any.

    A capture that answers a capture is the rest of a trade, on whatever square, and
    is not mentioned (32 of 687 besides recaptures, found by reading). If the text
    has named another move than the one found here, nothing is said.
    """
    if not card or card["status"] != "ONLY" or card["look"] == "RECAPTURE" or card.get("trade") or told and told != card["reply"]:
        return None
    return f"상대는 바로 {M.josa(card['reply_san'], '으로', '로')} 받아야 합니다. 다른 수로 받으면 이득의 절반 이상이 사라집니다"
