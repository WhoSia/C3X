"""What does the move that refutes a mistake actually do?

c3x_scene_facts names a tactic when the refutation is one: fork, pin, open line,
free capture. Most refutations are none of these. They attack something, prepare
a blow, or win a pawn that was guarded. Three more answers, each of which a
search or a line can refuse:

  THREAT  the mistake's side passes after the refutation X; T is what X's side
          plays then. T gains at least 100 cp and was not there before X.
  NEXT    no such T, or X is a check: T is X's side's next move in the line.
          For both, forbidding T alone, with X allowed, must give back at least
          half of the loss at every depth: X works because T follows.
  TAKES   X captures, and at the quiet end of the line its side still has at
          least a pawn more than before X. A recapture is not told.

Reading the first 120 answers removed two empty kinds of NEXT: T that only takes
back what was just captured, and T that only answers a check. TAKES was not
confirmed often enough to be told; `story` leaves it out.

How X makes T possible (the piece that moved plays T, a line opened, a guard
was captured, a square is covered) is read from the board. Finite searches of one
engine, no history. Rules and results: REFUTATION_WORDS_20261224 (depths 18 to 20, and
12 to 15 for the replies that c3x_better_move names).
"""
import chess

import c3x_move_idea as M
import c3x_scene_facts as F
from c3x_reason_check import recapture

PASS_DEPTH = 14
FORCING = ("DOUBLE_CHECK", "DISCOVERED_CHECK", "FORK", "DISCOVERED_ATTACK")


def after(board, *moves):
    b = board.copy(stack=False)
    for m in moves:
        b.push(m)
    return b


def passed(board):
    """The position after a pass, or None where a pass is impossible."""
    if board.is_check() or board.is_game_over():
        return None
    b = after(board, chess.Move.null())
    b = chess.Board(b.fen())
    return b if b.is_valid() and any(b.legal_moves) else None


def threat(engine, at, x, depth=PASS_DEPTH):
    """(T, position after the pass, gain) if X threatens something new."""
    idle = passed(after(at, x))
    if idle is None:
        return None
    here = M.curve(engine, at, [x], depth)[depth]
    best = M.curve(engine, idle, list(idle.legal_moves), depth)[depth]
    if here is None or best is None or best[0] - here[0] < M.THREAT:
        return None
    t = chess.Move.from_uci(best[1][0])
    if t in at.legal_moves:
        now = M.curve(engine, at, [t], depth)[depth]
        if now is None or now[0] > (best[0] + here[0]) / 2:
            return None
    return t, idle, best[0] - here[0]


def link(at, x, t, before_t):
    """How X makes T possible, from the rules, or None. before_t: board on which T is played."""
    if t.from_square == x.to_square:
        return "SAME_PIECE"
    piece = before_t.piece_at(t.from_square)
    if at.piece_at(t.from_square) != piece:
        return None
    if at.is_capture(x) and x.to_square in at.attackers(not at.turn, t.to_square):
        return "GUARD_TAKEN"
    if piece.piece_type != chess.PAWN and t.to_square not in at.attacks(t.from_square) and x.from_square in chess.SquareSet(chess.between(t.from_square, t.to_square)):
        return "LINE_OPENED"
    if x.to_square in before_t.attackers(at.turn, t.to_square) and x.from_square not in at.attackers(at.turn, t.to_square):
        return "SQUARE_COVERED"
    return None


def purpose(make, board, move, line, ply, gap, depths, closes=None):
    """{kind, ...} for the refutation at line[ply], or None when nothing is confirmed.

    gap: {depth: played minus best} of the mistake; closes(codes) may replace the
    search with that move forbidden (tests).
    """
    at = board.copy(stack=False)
    for uci in line[:ply]:
        at.push_uci(uci)
    x = chess.Move.from_uci(line[ply])
    closes = closes or (lambda codes: restored(make, board, move, codes, gap, depths))
    tried = []
    for kind, t, on, gain in candidates(make, at, x, line, ply):
        codes = M.option_moves(on, t)
        if set(codes) & set(M.option_moves(at, x)):
            continue
        got = closes(codes)
        tried.append({"kind": kind, "uci": t.uci(), "fen": on.fen(), "codes": codes, **got})
        if got["yes"]:
            return {"kind": kind, "uci": t.uci(), "san": on.san(t), "fen": on.fen(), "codes": codes, "gain_cp": gain, "link": link(at, x, t, on), "tried": tried}
    back = ply > 1 and at.is_capture(x) and chess.Move.from_uci(line[ply - 1]).to_square == x.to_square  # part of an exchange
    kept = None if back else keeps(at, x, line[ply:])
    if kept:
        return {"kind": "TAKES", "points": kept, "piece": F.NAMES[at.piece_type_at(x.to_square) or chess.PAWN], "tried": tried}
    return {"kind": None, "tried": tried}


def candidates(make, at, x, line, ply):
    with make() as (engine, _):
        got = threat(engine, at, x)
    if got:
        yield "THREAT", *got
    if len(line) > ply + 2:
        on = after(at, x, chess.Move.from_uci(line[ply + 1]))
        t = chess.Move.from_uci(line[ply + 2])
        # Taking back or answering a check is no point of its own.
        if (not got or t != got[0]) and not on.is_check() and not recapture(at, line[ply:], 2):
            yield "NEXT", t, on, None


def restored(make, board, move, codes, gap, depths):
    """The same rule as for the refutation itself, at the depths of its verdict."""
    deep = max(depths)
    with make(codes) as (engine, _):
        new = M.gaps(M.curve(engine, board, [move], deep), M.curve(engine, board, M.rivals(board, move), deep))
    left = [new[d] for d in depths]
    loss = -sum(gap[d] for d in depths) / len(depths)
    return {"yes": None not in left and all(new[d] >= gap[d] + max(M.STEP, loss / 2) for d in depths), "left_cp": left}


def keeps(at, x, line):
    """Points a capturing X still has at the quiet end of its line, at least 1, or None."""
    if not at.is_capture(x):
        return None
    got = F.outcome(at, F.settle(at, line), at.turn)
    return got["material"] if not got["mate_by"] and got["material"] >= 1 else None


def second_move(p):
    """The confirmed second move, where it may be told: TAKES may not."""
    return p["san"] if p and p["kind"] in ("THREAT", "NEXT") else None


def words(p, at, x):
    """Korean sentence about X, or None."""
    if not p or not p["kind"]:
        return None
    if p["kind"] == "TAKES":
        return f"{F.with_(p['piece'], '을', '를')} 잡고, 이어지는 교환이 끝나도 {F.with_(F.loss_words(p['points']), '이', '가')} 남습니다"
    on, t = chess.Board(p["fen"]), chess.Move.from_uci(p["uci"])
    end = after(on, t)
    name = lambda b, s: f"{chess.square_name(s)} {F.NAMES[b.piece_type_at(s)]}"
    how = {"SAME_PIECE": None, "LINE_OPENED": f"{name(on, t.from_square)}의 길을 열어",
           "GUARD_TAKEN": f"{chess.square_name(t.to_square)}의 수비를 없애", "SQUARE_COVERED": f"{M.josa(chess.square_name(t.to_square), '을', '를')} 받쳐"}.get(p["link"])
    lead = f"{how} " if how else ""
    san = "폰의 승격" if t.promotion else p["san"]
    if p["kind"] == "THREAT":
        text = f"{lead}다음에 {F.with_(san, '을', '를') if t.promotion else M.josa(san, '을', '를')} 노립니다"
    else:
        text = f"{lead}뒤따르는 {san}까지 있어야 통합니다"
    if end.is_checkmate():
        text += " (외통)"
    elif on.is_capture(t) and on.piece_type_at(t.to_square) not in (None, chess.PAWN):
        text += f" ({name(on, t.to_square)} 잡기)"
    facts = [f for f in F.motifs(on, t) if f[0] in FORCING]
    if facts and not end.is_checkmate():
        text += f". {M.josa(p['san'], '은', '는')} {F.tell(on, t, facts)}"
    return text
