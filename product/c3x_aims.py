"""Forbid an aim instead of a move: a reason that has substitutes.

c3x_reason_check forbids one move. If the pawn that falls can be taken by two
pieces, or the attacker has two good squares, forbidding one move changes
little and the comparison stays unexplained. An aim is wider:

  OPP_TAKES  the opponent may never capture on the square where, in the line of
             the worse move, the first capture falls (any piece, any time)
  OWN_TAKES  the same for the mover's first capture in the better line
  OPP_UNIT   the piece that answers the worse move must stay where it is
  OWN_UNIT   the piece that follows up the better move must stay

A side in check is exempt, as for single moves. A wider ban costs more by
itself, so an aim means nothing without its control: the same ban on another
square or another piece of the same side (research/active/rule_state/
aim_coverage.py). Kings are not used as units or targets.
"""
import os
import subprocess

import chess

FAMILIES = ("OPP_TAKES", "OWN_TAKES", "OPP_UNIT", "OWN_UNIT")
LAST_CAPTURE = 8


def takes(colour, square):
    """No capture on this square by this side."""
    return [("w" if colour else "b") + "x" + chess.square_name(s) + chess.square_name(square) for s in chess.SQUARES if s != square]


def stays(colour, piece_type, square):
    """This piece never leaves this square."""
    head = ("w" if colour else "b") + chess.piece_symbol(piece_type).upper() + chess.square_name(square)
    return [head + chess.square_name(s) for s in chess.SQUARES if s != square]


def forbidden(board, move, codes):
    """Does the engine switch refuse this move? For tests and gates."""
    from c3x_reason_check import code
    if board.is_check():
        return False
    exact = code(board, move)
    return exact in codes or board.is_capture(move) and exact[0] + "x" + exact[2:] in codes


def aims(board, better, worse):
    """{family: {codes, side, square, piece, ply, line}} from the two lines."""
    out = {}
    for line, first, prefix in ((worse, 1, "OPP"), (better, 2, "OWN")):
        b = board.copy(stack=False)
        for ply, uci in enumerate(line[:LAST_CAPTURE + 1]):
            m = chess.Move.from_uci(uci)
            if m not in b.legal_moves:
                raise ValueError("AIM_ILLEGAL_LINE")
            item = {"side": b.turn, "ply": ply, "fen": b.fen(), "line": "worse" if prefix == "OPP" else "better"}
            kind = b.piece_type_at(m.from_square)
            if ply == first and kind != chess.KING:
                out[prefix + "_UNIT"] = {**item, "square": m.from_square, "piece": kind, "codes": stays(b.turn, kind, m.from_square)}
            if ply >= first and (ply - first) % 2 == 0 and b.is_capture(m) and not b.is_en_passant(m) and prefix + "_TAKES" not in out:
                out[prefix + "_TAKES"] = {**item, "square": m.to_square, "piece": b.piece_type_at(m.to_square), "codes": takes(b.turn, m.to_square)}
            b.push(m)
    return out


def control(family, aim, number):
    """The same ban on another target of the same board, picked by number.

    Captures: another enemy unit that this side attacks, or any if none is.
    Units: another piece of this side that can move. None if there is none.
    """
    b, side = chess.Board(aim["fen"]), aim["side"]
    if family.endswith("TAKES"):
        pool = [s for s in sorted(chess.SquareSet(b.occupied_co[not side])) if s != aim["square"] and b.piece_type_at(s) != chess.KING]
        pool = [s for s in pool if b.is_attacked_by(side, s)] or pool
    else:
        pool = sorted({m.from_square for m in b.legal_moves if m.from_square != aim["square"] and b.piece_type_at(m.from_square) != chess.KING})
    if not pool:
        return None
    s = pool[number % len(pool)]
    return takes(side, s) if family.endswith("TAKES") else stays(side, b.piece_type_at(s), s)


# White to move in a position where both kinds of ban remove replies.
BANS = {"takes": takes(chess.BLACK, chess.E4), "stays": stays(chess.BLACK, chess.KNIGHT, chess.F6)}
BAN_FEN = "r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4"


def replies(board, codes):
    n = 0
    for m in list(board.legal_moves):
        board.push(m)
        n += sum(not forbidden(board, r, codes) for r in board.legal_moves)
        board.pop()
    return n


def capability(exe):
    """Reply counts under each ban must equal an independent count."""
    board, out = chess.Board(BAN_FEN), {}
    for name, codes in {"none": [], **BANS}.items():
        run = subprocess.run([str(exe)], input=f"position fen {BAN_FEN}\ngo perft 2\nquit\n", capture_output=True, text=True, timeout=60,
                             env={**os.environ, "C3X_BLOCK": "", "C3X_BLOCK_MOVES": ",".join(codes), "C3X_BLOCK_FROM": "1"})
        text = run.stdout.partition("Nodes searched:")[2].split()
        out[name] = {"expected": replies(board, codes), "got": int(text[0]) if text and text[0].isdigit() else None}
    counts = [x["expected"] for x in out.values()]
    return {"counts": out, "pass": all(x["got"] == x["expected"] for x in out.values()) and len(set(counts)) == len(counts)}
