"""Why is the better move better: which reply does it take out of the opponent's hands?

COMMENTARY_GUIDE, columns 3 and 6. For a worse move B and a better move A:

1. Collect what the opponent might want: his best replies to B, and his best
   replies to the other good moves of the position (a move he wants anyway).
2. Forbid each and search A and B again (c3x_reason_check). The one that closes
   the gap most is what B runs into.
3. Say what A does about it, from the rules of chess: the piece is gone, the
   square is guarded, the way is closed, the piece is pinned, or it can be taken.
   If A does nothing visible, say nothing about it.

The two facts are independent: that X is the reason comes from the searches,
that A stops X from the board. Neither proves the other.
"""
import chess
import chess.engine

import c3x_reason_check as R
import c3x_reply_purpose as P
import c3x_scene_facts as F

REPLIES, ROOTS, DEPTH, ANSWERED = 4, 4, 14, 50


def top(engine, board, n, depth=DEPTH):
    if board.is_game_over():
        return []
    return [(i["pv"][0], i["score"].pov(board.turn).score()) for i in engine.analyse(board, chess.engine.Limit(depth=depth), multipv=n, game=object()) if i.get("pv")]


def after(board, *moves):
    b = board.copy(stack=False)
    for m in moves:
        b.push(m)
    return b


def wanted(engine, board, a, b):
    """Opponent's moves worth testing after b: {codes: (move, source)}; his replies to b come first."""
    out, at = {}, after(board, b)
    # Taking back is the rest of a trade, not a reason (c3x_reason_check.recapture).
    back = lambda m: board.is_capture(b) and at.is_capture(m) and m.to_square == b.to_square
    for m, _ in top(engine, at, REPLIES):
        if back(m):
            continue
        out.setdefault(tuple(R.option_moves(at, m)), (m, "REPLY"))
    for c, _ in top(engine, board, ROOTS):
        if c in (a, b):
            continue
        other = after(board, c)
        for m, _ in top(engine, other, 1):
            codes = tuple(R.option_moves(other, m))
            same = next((x for x in at.legal_moves if set(R.option_moves(at, x)) & set(codes)), None)
            if same and not back(same):
                out.setdefault(codes, (same, "ELSEWHERE"))
    return out


def stopped(board, a, x):
    """How a prevents x by the rules, as (kind, squares), or None if x can still be played."""
    b = after(board, a)
    if x in b.legal_moves:
        return None
    # What moved with a: castling moves the rook as well.
    piece = board.piece_at(x.from_square)
    if b.piece_at(x.from_square) != piece:
        return "PIECE_TAKEN", [x.from_square]
    if b.is_check():
        return "CHECK", [a.to_square]
    if x in b.pseudo_legal_moves:
        if piece.piece_type == chess.KING:
            return "GUARDED", list(b.attackers(not piece.color, x.to_square))
        return "PINNED", [x.from_square]
    way = chess.SquareSet(chess.between(x.from_square, x.to_square)) | chess.SquareSet([x.to_square])
    if a.to_square in way:
        return "WAY_CLOSED", [a.to_square]
    return "IMPOSSIBLE", []


def missed(board, a, b, x):
    """x takes something after b, but after a there is nothing left to take."""
    if after(board, b).is_capture(x) and not after(board, a).is_capture(x):
        return "TARGET_GONE", [x.to_square]
    return None


def punished(engine, board, a, b_move, x, depth=DEPTH):
    """x can still be played after a: does it lose, and to a move that b does not allow?

    A guard that stands there after b as well is no merit of a and is not told.
    """
    b = after(board, a)
    best = top(engine, b, 1, depth)
    rows = engine.analyse(b, chess.engine.Limit(depth=depth), root_moves=[x], game=object())
    own, line = rows["score"].pov(b.turn).score(), rows.get("pv", [])
    if not best or None in (best[0][1], own) or len(line) < 2 or best[0][1] - own < ANSWERED:
        return None
    hit, at = line[1], after(b, x)
    if hit in after(board, b_move, x).legal_moves or hit.promotion not in (None, chess.QUEEN):
        return None
    kind = "TAKEN" if hit.to_square == x.to_square else "ANSWERED"
    return kind, [hit.from_square], at.san(hit), best[0][1] - own


def explain(make, fen, better, worse, report=None, depths=R.DEPTHS, candidates=None):
    """The card for one pair, or a status that says why there is none."""
    board = chess.Board(fen)
    a, b = chess.Move.from_uci(better), chess.Move.from_uci(worse)
    if report is None:
        with make() as (engine, _):
            gaps, bands, lines = R.measure(engine, fen, [better, worse], depths)
        report = {"gap_cp": gaps, "bands_cp": bands, "lines": lines}
    gaps, bands = report["gap_cp"], report["bands_cp"]
    card = {"fen": fen, "better": better, "worse": worse, "san": [board.san(a), board.san(b)], "gap_cp": gaps, "bands_cp": bands}
    first = R.judge(gaps, gaps, bands)["status"]
    if first in ("HOLD_INCOMPLETE", "NOT_SEPARATED"):
        return {**card, "status": first}
    with make() as (engine, _):
        options = wanted(engine, board, a, b) if candidates is None else candidates
    at, found = after(board, b), []
    for codes, (x, source) in options.items():
        blocked = R.blocked_gaps(make, fen, [better, worse], list(codes), depths)
        got = R.judge(gaps, blocked, bands)
        if got["status"] == "EXPLAINS":
            found.append({"uci": x.uci(), "san": at.san(x), "codes": list(codes), "source": source, "blocked_cp": blocked, "kept": got["kept"]})
    card["tried"] = len(options)
    if not found:
        return {**card, "status": "NO_REPLY_FOUND"}
    found.sort(key=lambda f: f["kept"])
    for f in found:
        f["how"] = how(make, board, a, b, chess.Move.from_uci(f["uci"]))
    # A reply the better move visibly stops says more than one it does not.
    return {**card, "status": "EXPLAINED", "reasons": found, "reason": next((f for f in found if f["how"]), found[0])}


def how(make, board, a, b, x):
    gone = stopped(board, a, x) or missed(board, a, b, x)
    if gone:
        return {"kind": gone[0], "squares": [chess.square_name(s) for s in gone[1]], "reply": None}
    with make() as (engine, _):
        hit = punished(engine, board, a, b, x)
    return hit and {"kind": hit[0], "squares": [chess.square_name(s) for s in hit[1]], "reply": hit[2], "cost_cp": hit[3]}


def serves(make, card, depths=R.DEPTHS):
    """What the told reply threatens or needs (c3x_reply_purpose), by the rule that named the reply."""
    if card["status"] != "EXPLAINED":
        return None
    board, r = chess.Board(card["fen"]), card["reason"]
    b, x = chess.Move.from_uci(card["worse"]), chess.Move.from_uci(r["uci"])
    then = after(board, b, x)
    with make() as (engine, _):
        pv = [] if then.is_game_over() else engine.analyse(then, chess.engine.Limit(depth=DEPTH), game=object()).get("pv", [])

    def closes(codes):
        left = R.blocked_gaps(make, card["fen"], [card["better"], card["worse"]], codes, depths)
        return {"yes": R.judge(card["gap_cp"], left, card["bands_cp"])["status"] == "EXPLAINS", "left_cp": left}
    return P.purpose(make, board, b, [b.uci(), x.uci(), *(m.uci() for m in pv)], 1, None, None, closes)


def particle(san, closed, open_):
    from c3x_move_idea import josa
    return josa(san, closed, open_)


def how_words(board, a, b_move, x, h):
    """What the better move does about x, or None. The subject is the better move."""
    b, worse = after(board, a), after(board, b_move)
    name = lambda s: f"{s} {F.NAMES[b.piece_type_at(chess.parse_square(s))]}"
    mover = chess.square_name(a.to_square)
    to = chess.square_name(x.to_square)
    kind = h["kind"]
    if kind == "PIECE_TAKEN":
        return f"그 수를 둘 {F.with_(F.NAMES[board.piece_type_at(x.from_square)], '을', '를')} 먼저 잡습니다" if board.is_capture(a) else None
    if kind == "GUARDED":
        guard = mover if mover in h["squares"] else h["squares"][0]
        return f"{F.with_(name(guard), '이', '가')} {F_to(to)} 지켜 킹이 들어올 수 없습니다"
    if kind == "PINNED":
        return f"{F.with_(name(h['squares'][0]), '이', '가')} 핀에 걸려 움직이지 못합니다"
    if kind == "WAY_CLOSED":
        return f"{F.with_(name(mover), '이', '가')} 길을 막습니다"
    if kind == "TARGET_GONE":
        own = a.from_square == x.to_square
        what = F.NAMES[(board if own else worse).piece_type_at(x.to_square)]
        return f"{F.with_(what, '이', '가')} 먼저 {to}에서 비켜나 잡히지 않습니다" if own else f"{to}에 잡힐 {F.with_(what, '이', '가')} 없습니다"
    if kind == "CHECK":
        return "체크라 상대가 그 수를 둘 틈이 없습니다"
    if kind == "TAKEN":
        s = h["squares"][0]
        return f"{F.with_(name(s), '이', '가')} {F_to(to)} 지키고 있어 {particle(h['reply'], '으로', '로')} 잡습니다"
    if kind == "ANSWERED":
        then = after(board, a, x)
        hit = then.parse_san(h["reply"])
        victim = then.piece_type_at(hit.to_square) if then.is_capture(hit) and not then.is_en_passant(hit) else None
        if victim:
            return f"{F.with_(name(chess.square_name(hit.from_square)), '이', '가')} {chess.square_name(hit.to_square)} {F.with_(F.NAMES[victim], '을', '를')} 노리므로 그 수를 둘 틈이 없습니다. 두면 {particle(h['reply'], '으로', '로')} 잡힙니다"
        return f"그 수에는 {particle(h['reply'], '이', '가')} 있습니다"
    return None


def F_to(square):
    """A square with the object particle, as read aloud: g6를, g7을."""
    return square + ("을" if square[-1] in "13678" else "를")


def words(card):
    """Two sentences a person can use, or None."""
    if card["status"] != "EXPLAINED":
        return None
    board, r = chess.Board(card["fen"]), card["reason"]
    a, b, x = (chess.Move.from_uci(u) for u in (card["better"], card["worse"], r["uci"]))
    good, bad = card["san"]
    at = after(board, b)
    does = F.tell(at, x, F.motifs(at, x))
    # A quiet reply is a good move for the opponent, not something one runs into.
    sharp = does or at.is_capture(x) or at.gives_check(x) or r["how"] and r["how"]["kind"] == "TAKEN"
    text = f"{bad}에는 **{particle(r['san'], '**이', '**가')} " + ("걸립니다." if sharp else "좋은 응수가 됩니다.") + (f" {does}." if does and does != "외통" else " 외통입니다." if does else "")
    if P.second_move(card.get("serves")):
        text += f" {P.words(card['serves'], at, x)}."
    then = r["how"] and how_words(board, a, b, x, r["how"])
    return text + (f" {good}라면 {then}." if then else "")
