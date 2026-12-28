"""Was the move that punishes a mistake a threat already, or did the mistake let it in?

COMMENTARY_GUIDE, column 3. B is the mistake, X the reply that punishes it, L what B
loses against the best other move A. The mover passes instead of playing B, and the
opponent plays X. What X costs then, against A, says whether X was a threat before B:

  STOOD   at least FLOOR cp and at least half of L, at every depth: the threat was there,
          and B does nothing about it
  NEW     less than that at every depth, or X is no legal move after the pass: B lets it in
  TAKEN   X takes the piece that B has just moved: nothing to ask, everybody sees it
  TRADE   X takes back, or captures in answer to a capture: the rest of a trade
  CHECK   no pass is possible; UNCLEAR the depths disagree; HOLD a score is missing

told() asks more, because reading 61 sentences of development games found two empty sorts.
A good move is no threat merely because a pass is slow (Be2, Kf8): X must take, give
check, or prepare something worth another 100 cp (c3x_reply_purpose.threat). And "B lets
it in" is told only where the board shows how: B's piece opened the way or left a guard.
Reading 77 such sentences of the test found 6 guards in name only (the pawn on g7 "guards"
h6, but taking there loses): the guard must also be a good answer to X after the pass.

Only NEW goes into a text (OLD_THREAT_20261228). STOOD holds in a second engine too, but
the harmless reply to the better move was a threat before almost half as often, and the
rule fixed in advance asked for less than half.

A pass is not a legal chess move; it is how people ask what the opponent wants. That a
threat stood says nothing about whether the player saw it.
"""
import chess

import c3x_move_idea as M
import c3x_scene_facts as F
import c3x_only_reply as O
from c3x_reply_purpose import passed, threat

FLOOR, NEAR = O.LOSS, 50
TOLD = ("STOOD", "NEW")


def verdict(best, own, lost):
    """best: the mover's score after A; own: the opponent's score of X after the pass."""
    if None in (*best, *own, *lost):
        return "HOLD"
    costly = [a + x >= max(FLOOR, l / 2) for a, x, l in zip(best, own, lost)]
    return "STOOD" if all(costly) else "UNCLEAR" if any(costly) else "NEW"


def judge(engine, board, b, x, best, lost):
    """{status, idle_cp, legal} for the reply x to the mistake b."""
    out = {"status": None, "idle_cp": None, "legal": None, "sign": None}
    at = board.copy(stack=False)
    at.push(b)
    if at.is_capture(x) and board.is_capture(b):
        return {**out, "status": "TRADE"}
    if x.to_square == b.to_square or at.is_en_passant(x):
        return {**out, "status": "TAKEN"}
    idle = passed(board)
    if idle is None:
        return {**out, "status": "CHECK"}
    if x not in idle.legal_moves:
        return {**out, "status": "NEW", "legal": False, "sign": how(board, b, x)}
    own, _ = O.scores(engine, idle, [x])
    status = verdict(best, own, lost)
    sign = how(board, b, x) if status == "NEW" else force(engine, idle, x) if status == "STOOD" else None
    if sign == "UNGUARDED" and not guards(engine, idle, b, x):
        sign = None
    return {"status": status, "idle_cp": own, "legal": True, "sign": sign}


def force(engine, idle, x):
    """What makes x a threat and not just a good move: TAKES, CHECKS, PREPARES or None."""
    if idle.is_capture(x) or x.promotion:
        return "TAKES"
    if idle.gives_check(x):
        return "CHECKS"
    return "PREPARES" if threat(engine, idle, x) else None


def guards(engine, idle, b, x):
    """After the pass and x: is taking with b's piece as good as the best answer, within NEAR?"""
    at = idle.copy(stack=False)
    at.push(x)
    takes = [m for m in at.legal_moves if (m.from_square, m.to_square) == (b.from_square, x.to_square)]
    if not takes:
        return False
    best, own = O.scores(engine, at, list(at.legal_moves))[0], O.scores(engine, at, takes)[0]
    return None not in (*best, *own) and all(p - q <= NEAR for p, q in zip(best, own))


def told(got, status=None):
    """Is there a sentence, and of the given kind?"""
    return bool(got) and got["status"] in (TOLD if status is None else (status,)) and got["sign"] is not None


def how(board, b, x):
    """How b lets x in, from the rules: UNGUARDED, OPENED or None."""
    at = board.copy(stack=False)
    at.push(b)
    if board.is_castling(b):
        return None
    if b.from_square in chess.SquareSet(chess.between(x.from_square, x.to_square)):
        return "OPENED"
    me = board.turn
    if b.from_square in board.attackers(me, x.to_square) and b.to_square not in at.attackers(me, x.to_square):
        return "UNGUARDED"
    return None


def words(card, got):
    """One sentence about the reply of an only_reply card, or None."""
    if not told(got, "NEW") or card.get("status") not in ("ONLY", "SEVERAL"):
        return None
    board, b, x = chess.Board(card["fen"]), chess.Move.from_uci(card["move"]), chess.Move.from_uci(card["reply"])
    san = card["reply_san"]
    piece, to = F.NAMES[board.piece_type_at(b.from_square)], chess.square_name(x.to_square)
    why = {"OPENED": f"{F.with_(piece, '이', '가')} 비키면서 길이 열렸습니다", "UNGUARDED": f"{chess.square_name(b.from_square)}의 {F.with_(piece, '이', '가')} {M.josa(to, '을', '를')} 지키고 있었습니다"}[got["sign"]]
    before = f"{M.josa(san, '이', '가')} 통하지 않았습니다" if got["legal"] else f"{M.josa(san, '을', '를')} 둘 수 없었습니다"
    return f"이 수를 두기 전에는 {before}. {why}"


def measure(engine, board, b, x=None):
    """Loss of b and the status of the reply x (default: the engine's best)."""
    card = O.measure(engine, board, b)
    if x is not None and card.get("reply") != x.uci():
        at = board.copy(stack=False)
        at.push(b)
        own, _ = O.scores(engine, at, [x])
        lost = None if None in (*card["best_cp"], *own) else [a + r for a, r in zip(card["best_cp"], own)]
        card = {**card, "reply": x.uci(), "reply_san": at.san(x), "reply_cp": own, "loss_cp": lost,
                "status": "HOLD" if lost is None else "NO_LOSS" if min(lost) < O.LOSS else "GIVEN"}
    if card["status"] in ("HOLD", "NO_LOSS"):
        return card, None
    return card, judge(engine, board, b, chess.Move.from_uci(card["reply"]), card["best_cp"], card["loss_cp"])
