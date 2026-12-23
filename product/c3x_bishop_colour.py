"""Name the bishop-colour cost only where it is confirmed on this very position.

docs/research/BISHOP_COLOUR_SWAP_20261223.md found an average price for own
pawns on a bishop's colour. An average is no reason in one position. Here two
candidate moves that leave a different number of own pawns on the colour of an
unmoved own bishop are compared with that bishop replaced by a knight and by
a rook. The cost is named only if
  - the move with fewer pawns on the colour gains at least 5 cp through the
    bishop against both replacements, and
  - the bishop reaches as many squares and defends as many pawns after either
    move, so that a blocked diagonal cannot be the real cause.
Static network values from the engine's `eval` command (SF16, 1 cp
resolution), not search. The size is reported next to the searched gap.
"""
import re
import subprocess

LEAST = 5
NNUE = re.compile(r"NNUE evaluation\s+([+-]?\d+\.\d+)")


def network_values(exe, boards):
    """NNUE value in cp for White of boards that are not in check."""
    script = "".join(f"position fen {b.fen()}\neval\n" for b in boards) + "quit\n"
    out = subprocess.run([str(exe)], input=script, capture_output=True, text=True, timeout=120).stdout
    values = [round(100 * float(v)) for v in NNUE.findall(out)]
    if len(values) != len(boards):
        raise ValueError("BISHOP_EVAL_COUNT")
    return values


def facts(board, square):
    import chess
    colour, hits = board.color_at(square), board.attacks(square)
    pawns = board.pieces(chess.PAWN, colour)
    shade = lambda s: (chess.square_file(s) + chess.square_rank(s)) % 2
    return {"same": sum(shade(p) == shade(square) for p in pawns), "reach": len(hits - chess.SquareSet(board.occupied_co[colour])),
            "defends": len(hits & pawns)}


def swapped(board, square, kind):
    import chess
    x = board.copy(stack=False)
    x.castling_rights, x.ep_square = 0, None
    x.set_piece_at(square, chess.Piece(kind, board.color_at(square)))
    return x if x.is_valid() and not x.is_check() else None


def check(exe, fen, pair, values=network_values):
    """One row per own bishop whose colour count differs between the moves."""
    import chess
    board = chess.Board(fen)
    after = []
    for uci in pair:
        x = board.copy(stack=False)
        x.push_uci(uci)
        after.append(x)
    rows = []
    for square in board.pieces(chess.BISHOP, board.turn):
        if any(x.piece_at(square) != board.piece_at(square) for x in after):
            continue
        a, b = (facts(x, square) for x in after)
        if a["same"] == b["same"]:
            continue
        row = {"bishop": chess.square_name(square), "same_colour_pawns": [a["same"], b["same"]]}
        rows.append(row)
        if (a["reach"], a["defends"]) != (b["reach"], b["defends"]) or chess.popcount(after[0].occupied) != chess.popcount(after[1].occupied):
            row["status"] = "WITHHELD_GEOMETRY_DIFFERS"
            continue
        grid = [swapped(x, square, k) for k in (chess.BISHOP, chess.KNIGHT, chess.ROOK) for x in after]
        if None in grid:
            row["status"] = "HOLD_CHECK"
            continue
        v = values(exe, grid)
        sign = 1 if board.turn else -1
        bishop, knight, rook = (sign * (v[i] - v[i + 1]) for i in (0, 2, 4))
        fewer = 1 if a["same"] < b["same"] else -1
        row["through_bishop_cp"] = [fewer * (bishop - knight), fewer * (bishop - rook)]
        row["favours"] = pair[0] if fewer == 1 else pair[1]
        row["status"] = "CONFIRMED" if min(row["through_bishop_cp"]) >= LEAST else "WITHHELD_NOT_CONFIRMED"
    return rows


def sentences(rows, report):
    names = {report["better"]: report["san"][0], report["worse"]: report["san"][1]}
    known = report["gap_cp"] and None not in report["gap_cp"]
    out = []
    for r in rows:
        if r["status"] == "CONFIRMED":
            text = (f"비숍 {r['bishop']}: {names[r['favours']]} 쪽이 비숍과 같은 색 칸의 자기 폰이 적고, 이 국면에서 평가망이 그 차이를 비숍을 통해 "
                    f"{min(r['through_bishop_cp'])}cp 이상으로 봅니다(정적 평가)")
            out.append(text + (f". 전체 차이는 {round(sum(report['gap_cp']) / len(report['gap_cp']))}cp입니다." if known else "."))
    return out
