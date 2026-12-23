"""What does a move that explains a difference do: win, threaten, or stop something?

c3x_reason_check names a move R whose ban closes the gap between two moves.
This module asks three questions about R itself. Each answer is a claim that a
search can refuse:
  WINS      at every depth the line with R ends with at least a pawn more for
            R's side than the line the engine finds when R is forbidden. Lines
            are cut at a quiet point (c3x_scene_facts.settle).
  THREATENS after R the opponent passes; T is what R's side plays then. It is
            said only if forbidding T, with R allowed, also closes the gap.
  STOPS     R's side passes instead of playing R; P is what the opponent plays
            then. It is said only if P is impossible or costs ANSWERED cp once
            R stands, and if forbidding P makes R unnecessary: with both
            forbidden most of the gap is back.
A side in check cannot pass, so a check has no THREATENS and an answer to a
check no STOPS. Finite searches of one engine, no game history.
"""
import c3x_reason_check as R
import c3x_scene_facts as S

POINT = 1


def boards(item):
    """Boards before and after the named move."""
    import chess
    o = item["option"]
    before = chess.Board(item["fen"])
    for m in item["lines"][0 if o["line"] == "better" else 1][:o["ply"]]:
        before.push_uci(m)
    after = before.copy()
    after.push_uci(o["uci"])
    return before, after


def passed(board):
    """The same position after a pass, or None in check."""
    import chess
    if board.is_check():
        return None
    b = board.copy(stack=False)
    b.push(chess.Move.null())
    return chess.Board(b.fen())


def idea(make, board, avoid, depth):
    """Best move after a pass: {uci, san, moves, fen}, or None."""
    import chess
    b = passed(board)
    if b is None or b.is_game_over():
        return None
    with make() as (engine, _):
        best = R.observe(engine, b.fen(), list(b.legal_moves), depth)["best"]
    if best is None:
        return None
    move = chess.Move.from_uci(best)
    moves = R.option_moves(b, move)
    return None if set(moves) & set(avoid) else {"uci": best, "san": b.san(move), "moves": moves, "fen": b.fen()}


def closes(make, item, moves, depths=R.DEPTHS):
    """Does the ban leave at most half of the gap? Stops at the first depth that says no."""
    got = blocked(make, item, moves, depths, lambda i, g: g <= R.HALF * item["gap_cp"][i])
    return {"yes": R.judge(item["gap_cp"], got, item["bands_cp"])["status"] == "EXPLAINS", "blocked_cp": got}


def restores(make, item, moves, depths=R.DEPTHS):
    """With R and these moves forbidden, is more than half of the gap back at every depth?"""
    back = lambda i, g: g > R.HALF * item["gap_cp"][i] and g - item["option"]["blocked_cp"][i] > item["bands_cp"][i]
    got = blocked(make, item, item["option"]["moves"] + list(moves), depths, back)
    return {"yes": len(got) == len(depths) and got[-1] is not None and back(len(got) - 1, got[-1]), "blocked_cp": got}


def blocked(make, item, moves, depths, fine):
    import chess
    pair, got = [chess.Move.from_uci(m) for m in item["pair"]], []
    with make(moves) as (engine, _):
        for i, d in enumerate(depths):
            got.append(R.gap(*(R.observe(engine, item["fen"], [m], d) for m in pair)))
            if got[-1] is None or not fine(i, got[-1]):
                break
    return got


def material(item, line):
    """Points R's side has gained at the last quiet point of a line; mate is 100."""
    import chess
    board, side = chess.Board(item["fen"]), item["option"]["side"] == "white"
    end = S.outcome(board, S.settle(board, line, max(9, item["option"]["ply"] + 7)), side)
    return end["material"] if end["mate_by"] is None else 100 if end["mate_by"] == S.SIDE[side] else -100


def points(make, item, moves=(), depths=R.DEPTHS):
    """material() at each depth in the line of the move R belongs to; None without a score."""
    import chess
    move = chess.Move.from_uci(item["pair"][0 if item["option"]["line"] == "better" else 1])
    out = []
    with make(moves) as (engine, _):
        for d in depths:
            x = R.observe(engine, item["fen"], [move], d)
            out.append(material(item, x["pv"]) if x["exact"] else None)
    return out


def won(free, without):
    """Smallest advantage over the depths, 0 when signs differ or a score is missing."""
    if None in free or None in without:
        return 0
    d = [a - b for a, b in zip(free, without)]
    return min(d) if min(d) >= POINT else max(d) if max(d) <= -POINT else 0


def strength(make, item, depths=R.DEPTHS):
    """item: fen, pair (better, worse), lines, gap_cp, bands_cp, option (a reason that EXPLAINS)."""
    before, after = boards(item)
    named = item["option"]["moves"]
    free = points(make, item, (), depths)
    n = won(free, points(make, item, named, depths))
    out = {"free_points": free, "WINS": {"yes": n >= POINT, "points": n}, "THREATENS": {"yes": False}, "STOPS": {"yes": False}}
    t = idea(make, after, named, depths[-1])
    if t:
        out["THREATENS"] = {**t, **closes(make, item, t["moves"], depths)}
    p = idea(make, before, named, depths[-1])
    if p:
        test = restores(make, item, p["moves"], depths)
        fate = R.fate(make, before.fen(), item["option"]["uci"], p["moves"], depths) if test["yes"] else None
        out["STOPS"] = {**p, **test, "restored": test["yes"], "after": fate, "yes": bool(fate) and fate["fate"] in ("GONE", "ANSWERED")}
    return out
