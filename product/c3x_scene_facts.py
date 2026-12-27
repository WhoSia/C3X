"""Exact chess facts for telling a scene: no engine, no evaluation.

Everything here follows from the rules of chess and the moves of a line:
what a move does (double check, fork, discovered attack, pin, free capture),
what a line wins or loses, and how a position stands (material, pieces still
at home, the king's surroundings).
"""
import chess

NAMES = {chess.PAWN: "폰", chess.KNIGHT: "나이트", chess.BISHOP: "비숍", chess.ROOK: "룩", chess.QUEEN: "퀸", chess.KING: "킹"}
WORTH = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 100}
HOME = {chess.KNIGHT: ("b1", "g1"), chess.BISHOP: ("c1", "f1"), chess.ROOK: ("a1", "h1"), chess.QUEEN: ("d1",)}
SIDE = {True: "백", False: "흑"}
PAIR_MEN = 24


def with_(word, closed, open_):
    """Korean particle after a word ending in Hangul."""
    code = ord(word[-1]) - 0xAC00
    return word + (closed if 0 <= code < 11172 and code % 28 else open_)


def balance(board, colour):
    return sum(WORTH[t] * (len(board.pieces(t, colour)) - len(board.pieces(t, not colour))) for t in WORTH if t != chess.KING)


def sliders(board, colour):
    return [s for t in (chess.BISHOP, chess.ROOK, chess.QUEEN) for s in board.pieces(t, colour)]


def motifs(board, move):
    """What the move does, as (name, squares) facts on the board after it."""
    me, out = board.turn, []
    victim = board.piece_type_at(move.to_square)
    guards = board.attackers(not me, move.to_square)
    after = board.copy(stack=False)
    after.push(move)
    king = after.king(not me)
    if after.is_checkmate():
        out.append(("MATE", [king]))
    checkers = after.checkers()
    if len(checkers) > 1:
        out.append(("DOUBLE_CHECK", list(checkers)))
    elif checkers and move.to_square not in checkers and not board.is_castling(move):
        out.append(("DISCOVERED_CHECK", list(checkers)))
    if victim and not guards:
        out.append(("FREE_CAPTURE", [move.to_square]))
    piece = after.piece_type_at(move.to_square)
    hits = [s for s in after.attacks(move.to_square) if after.color_at(s) == (not me) and after.piece_type_at(s) != chess.PAWN
            and (after.piece_type_at(s) == chess.KING or WORTH[after.piece_type_at(s)] > WORTH[piece] or not after.attackers(not me, s))]
    if len(hits) > 1 and not after.is_checkmate():
        out.append(("FORK", sorted(hits, key=lambda s: -WORTH[after.piece_type_at(s)])))
    # A line piece that did not move and now attacks something new and valuable.
    for s in sliders(after, me):
        if s == move.to_square or board.color_at(s) != me or board.is_castling(move):
            continue
        for t in after.attacks(s) & ~board.attacks(s):
            if after.color_at(t) == (not me) and t != king and (WORTH[after.piece_type_at(t)] > WORTH[after.piece_type_at(s)] or not after.attackers(not me, t)) and after.piece_type_at(t) != chess.PAWN:
                out.append(("DISCOVERED_ATTACK", [s, t]))
    was = {s for s in chess.SquareSet(board.occupied_co[not me]) if board.is_pinned(not me, s)}
    for s in chess.SquareSet(after.occupied_co[not me]):
        if after.is_pinned(not me, s) and s not in was and after.piece_type_at(s) != chess.PAWN:
            out.append(("PIN", [s]))
    return out


def tell(board, move, facts):
    """Korean clause for the strongest motif, or None."""
    after = board.copy(stack=False)
    after.push(move)
    at = lambda s: f"{chess.square_name(s)} {NAMES[after.piece_type_at(s)]}"
    found = {}
    for name, squares in facts:
        found.setdefault(name, squares)
    if "MATE" in found:
        return "외통"
    if "DOUBLE_CHECK" in found:
        return "이중 체크라 막거나 잡아서는 풀 수 없고 킹이 움직여야 합니다"
    if "FORK" in found:
        return f"{with_(at(found['FORK'][0]), '과', '와')} {with_(at(found['FORK'][1]), '을', '를')} 함께 공격합니다"
    if "DISCOVERED_CHECK" in found:
        return f"길이 열리면서 {with_(at(found['DISCOVERED_CHECK'][0]), '이', '가')} 체크를 겁니다"
    if "DISCOVERED_ATTACK" in found:
        a, b = found["DISCOVERED_ATTACK"]
        return f"길이 열리면서 {with_(at(a), '이', '가')} {with_(at(b), '을', '를')} 공격합니다"
    if "FREE_CAPTURE" in found:
        return f"지키는 기물이 없는 {with_(NAMES[board.piece_type_at(move.to_square)], '을', '를')} 잡습니다"
    if "PIN" in found:
        return f"{with_(at(found['PIN'][0]), '을', '를')} 킹에 묶습니다"
    return None


def settle(board, line, limit=9):
    """Shorten a line to its last quiet point, so no exchange is cut in half.

    Quiet: not in check and the last capture cannot be answered on its square.
    What is shown to the reader and what is counted are then the same moves.
    """
    b, keep, at_keep, me = board.copy(stack=False), 0, 0, board.turn
    for i, uci in enumerate(line[:limit + 5]):
        m = chess.Move.from_uci(uci)
        capture = b.is_capture(m)
        b.push(m)
        if b.is_checkmate():
            return list(line[:i + 1])
        open_ = capture and any(b.is_capture(x) and x.to_square == m.to_square for x in b.legal_moves)
        # Go past the limit only when something large is still being won.
        if not open_ and not b.is_check() and (i < limit or abs(balance(b, me) - at_keep) >= 3):
            keep, at_keep = i + 1, balance(b, me)
    return list(line[:keep or limit])


def outcome(board, line, colour):
    """Material won or lost for colour at the end of a settled line, mate, draw.

    The moves already played count for repetition when the board carries them.
    """
    b, start = board.copy(), balance(board, colour)
    for uci in line:
        m = chess.Move.from_uci(uci)
        b.push(m)
    draw = not b.is_checkmate() and (b.is_stalemate() or b.is_insufficient_material() or b.halfmove_clock >= 100 or b.is_repetition(3))
    return {"mate_by": SIDE[not b.turn] if b.is_checkmate() else None, "draw": draw, "material": balance(b, colour) - start, "end": balance(b, colour)}


def loss_words(points):
    """Points as pieces, the way players say it."""
    p = abs(points)
    return {0: None, 1: "폰 하나", 2: "폰 둘 값", 3: "기물 하나 값", 4: "기물 하나와 폰 하나 값", 5: "룩 하나 값", 6: "기물 둘 값", 7: "룩과 폰 둘 값", 8: "룩과 기물 하나 값", 9: "퀸 하나 값"}.get(p, "퀸 하나가 넘는 값")


def shape(board, colour):
    """Counts of features that SF16's network prices (CONCEPT_PRICES_20261223).

    Only features confirmed there are used. They are named as differences
    between two positions, never as the cause of a score. Rooks on open files
    were removed when the price did not survive moving one pawn
    (PAIR_AND_FILE_20261224). The bishop pair is named only with at most PAIR_MEN
    men on the board: with more, two bishops of one colour bring the network as
    much as a pair, so it is not the pair that counts (BISHOP_PAIR_MEN_20261228).
    """
    pawns, files = board.pieces(chess.PAWN, colour), [chess.square_file(p) for p in board.pieces(chess.PAWN, colour)]
    k = board.king(colour)
    ahead = lambda s: (chess.square_rank(s) - chess.square_rank(k)) * (1 if colour else -1)
    return {"doubled": sum(files.count(f) - 1 for f in set(files)), "isolated": sum(1 for f in files if f - 1 not in files and f + 1 not in files),
            "pair": int(len(board.pieces(chess.BISHOP, colour)) > 1),
            "shield": sum(1 for s in pawns if abs(chess.square_file(s) - chess.square_file(k)) <= 1 and 0 < ahead(s) <= 2) if board.queens else None,
            "loose": sum(1 for t in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN) for s in board.pieces(t, colour) if board.attackers(not colour, s) and not board.attackers(colour, s))}


def shape_words(own, other, colour):
    """How the end of the played line is worse for colour than the other line."""
    out, me, you = [], SIDE[colour], SIDE[not colour]
    a, b, x, y = shape(own, colour), shape(other, colour), shape(own, not colour), shape(other, not colour)
    if a["doubled"] > b["doubled"]:
        out.append(f"{me}에게 겹친 폰이 생깁니다")
    if a["isolated"] > b["isolated"]:
        out.append(f"{me}에게 외톨이 폰이 {a['isolated'] - b['isolated']}개 더 생깁니다")
    few = len(own.piece_map()) <= PAIR_MEN
    if few and a["pair"] < b["pair"]:
        out.append(f"{me}이 비숍 쌍을 잃습니다")
    if few and x["pair"] > y["pair"]:
        out.append(f"{you}이 비숍 쌍을 유지합니다")
    if None not in (a["shield"], b["shield"]) and a["shield"] < b["shield"]:
        out.append(f"{me} 킹 앞의 폰이 {b['shield'] - a['shield']}개 적습니다")
    if a["loose"] > b["loose"]:
        out.append(f"{me}의 기물이 지켜지지 않은 채 공격받습니다")
    return out[:3]


def standing(board):
    """Material, undeveloped pieces and king surroundings for both sides."""
    out = {}
    for colour in (True, False):
        flip = 0 if colour else 56
        home = [chess.square_name(chess.parse_square(n) ^ flip) for t in (chess.KNIGHT, chess.BISHOP) for n in HOME[t]
                if board.piece_at(chess.parse_square(n) ^ flip) == chess.Piece(t, colour)]
        k = board.king(colour)
        f = chess.square_file(k)
        zone = chess.SquareSet(chess.BB_KING_ATTACKS[k]) | chess.SquareSet([k])
        attackers = {a for s in zone for a in board.attackers(not colour, s) if board.piece_type_at(a) not in (chess.PAWN, chess.KING)}
        shield = sum(1 for s in board.pieces(chess.PAWN, colour) if abs(chess.square_file(s) - f) <= 1 and 0 < (chess.square_rank(s) - chess.square_rank(k)) * (1 if colour else -1) <= 2)
        out[SIDE[colour]] = {"balance": balance(board, colour), "at_home": home, "king": chess.square_name(k),
                             "king_in_centre": f in (3, 4) and chess.square_rank(k) in ((0, 1) if colour else (6, 7)), "king_attackers": len(attackers), "king_shield": shield}
    return out


def standing_words(board, mover):
    """Clauses on what matters in the position."""
    if board.occupied.bit_count() <= 12:
        return []
    s, me, you = standing(board), SIDE[mover], SIDE[not mover]
    parts = []
    lead = s[me]["balance"]
    if abs(lead) >= 2:
        parts.append(f"{me if lead > 0 else you}이 재료에서 {loss_words(lead)}만큼 앞서 있습니다")
    for side in (me, you):
        x = s[side]
        if len(x["at_home"]) >= 2:
            parts.append(f"{side}의 {', '.join(x['at_home'])} 기물이 아직 제자리에 있습니다")
        if board.queens and x["king_attackers"] >= 3:
            parts.append(f"{side}의 킹({x['king']}) 주변을 상대 기물 {x['king_attackers']}개가 노리고 있습니다")
        elif board.queens and x["king_in_centre"] and board.fullmove_number > 10:
            parts.append(f"{side}의 킹이 아직 가운데({x['king']})에 있습니다")
    return parts
