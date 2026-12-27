"""What the 42 refutations without a word are, and what Stockfish 17.1 says.

After REFUTATION_WORDS_20261224 (after-reading column): of 113 refutations 18
have an old tactic word, 53 of 95 others get THREAT or NEXT, and 42 are
silent: 33 with no answer and 9 whose only answer is TAKES, held back.
Reading suggested trades into a better ending and squares taken away; nothing
was counted.

This module reads two stored files and counts, without any search:
  refutation_words_20261224.json    the 120 rows, rerun 2026-12-26 from the
                                    public Corus 2004-2010 games with the
                                    patched Stockfish 16 (bench 2,593,605);
  silent_refutations_20261226.json  the 42 silent rows asked again in the
                                    patched Stockfish 17.1 (bench 2,015,154;
                                    historical typo — official sf_17.1 bench is 2,030,154).

Rules fixed before the counts:
  AFTER READING  drop the refutations that are themselves recaptures; a row is
                 silent when it has no old tactic (ask.old) and its new answer
                 (ask.purpose.kind) is None or TAKES.
  X_KIND         capture / check / king / pawn / quiet piece, read from the
                 board before and after the refutation X.
  SETTLED        the line from X to its quiet point (c3x_scene_facts.settle).
  TRADE          in that line the count of non-pawn pieces falls by at least
                 2, no queens are left at the quiet point, and X's side has at
                 least as much material there as before X.
  SAME_X         17.1 names the refutation at the same ply and square as 16.
  A WORD IN 17.1 c3x_reply_purpose.purpose on 17.1's own deep line names
                 THREAT, NEXT or TAKES by the same depths 18 to 20.

No product sentence and no verdict are made here: the sample is the one that
was read, so the counts are a diagnosis and the 17.1 answers are the second
engine's own, not confirmations.
"""
import json
import sys
from pathlib import Path

import chess

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "product"), str(ROOT / "research/active/rule_state")]

import c3x_scene_facts as F
from c3x_reason_check import recapture

HERE = Path(__file__).resolve().parent
ROWS = HERE / "refutation_words_20261224.json"
REASK = HERE / "silent_refutations_20261226.json"


def load(path=ROWS):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def after_reading(rows):
    """Rows left once the 7 refutations that are themselves recaptures are dropped."""
    return [r for r in rows if not recapture(chess.Board(r["fen"]), r["deep_line"], r["oversight"]["ply"])]


def silent(rows):
    return [r for r in rows if not r["ask"]["old"] and r["ask"]["purpose"]["kind"] in (None, "TAKES")]


def x_board(r):
    """(board before X, X, board after X)."""
    b = chess.Board(r["fen"])
    line = r["deep_line"]
    for u in line[:r["oversight"]["ply"]]:
        b.push(chess.Move.from_uci(u))
    at = b.copy(stack=False)
    x = chess.Move.from_uci(line[r["oversight"]["ply"]])
    at.push(x)
    return b, x, at


def x_kind(r):
    b, x, at = x_board(r)
    if b.is_capture(x):
        return "CAPTURE"
    if at.is_check():
        return "CHECK"
    piece = b.piece_type_at(x.from_square)
    return "KING" if piece == chess.KING else "PAWN" if piece == chess.PAWN else "QUIET_PIECE"


def settled(r):
    """Quiet point after X: queens, material change of X's side, pairs of pieces gone."""
    b, x, at = x_board(r)
    b2 = b.copy(stack=False)
    for u in F.settle(b, r["deep_line"][r["oversight"]["ply"]:]):
        b2.push(chess.Move.from_uci(u))
    pieces = lambda board: sum(len(board.pieces(t, c)) for t in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN) for c in (True, False))
    return {"queens": bool(b2.queens), "material": F.balance(b2, b.turn) - F.balance(b, b.turn), "pairs": (pieces(b) - pieces(b2)) // 2}


def is_trade(r):
    s = settled(r)
    return s["pairs"] >= 1 and not s["queens"] and s["material"] >= 0


def same_x(r, a):
    return r["oversight"]["uci"] == a.get("x17_uci") and r["oversight"]["ply"] == a.get("x17_ply")


def counts(rows, reask):
    """Every number the report prints, from the stored rows."""
    kept = after_reading(rows)
    silent_rows = silent(kept)
    by_id = {a["n"]: a for a in reask}

    old = sum(1 for r in kept if r["ask"]["old"])
    kinds = {}
    for r in kept:
        k = str(r["ask"]["purpose"]["kind"])
        kinds[k] = kinds.get(k, 0) + 1
    others = kept.__len__() - old
    answered = sum(1 for r in kept if not r["ask"]["old"] and r["ask"]["purpose"]["kind"] in ("THREAT", "NEXT"))
    none_silent = [r for r in silent_rows if r["ask"]["purpose"]["kind"] is None]
    takes_silent = [r for r in silent_rows if r["ask"]["purpose"]["kind"] == "TAKES"]

    threats = sum(1 for r in none_silent if any(t["kind"] == "THREAT" for t in r["ask"]["purpose"]["tried"]))
    nexts = sum(1 for r in none_silent if any(t["kind"] == "NEXT" for t in r["ask"]["purpose"]["tried"]))
    nothing_tried = sum(1 for r in none_silent if not r["ask"]["purpose"]["tried"])

    xkinds = {}
    for r in silent_rows:
        k = x_kind(r)
        xkinds[k] = xkinds.get(k, 0) + 1
    ends = sum(1 for r in silent_rows if not settled(r)["queens"])
    trades = sum(1 for r in silent_rows if is_trade(r))

    out17 = {"ALL": {}, "SAME_X": {}, "OTHER_X": {}}
    for tag, cond in (("ALL", None), ("SAME_X", True), ("OTHER_X", False)):
        sub = [by_id[i] for i, r in enumerate(silent_rows) if cond is None or same_x(r, by_id[i]) == cond]
        for key in ("kind17", "purpose"):
            for a in sub:
                v = a["kind17"] if key == "kind17" else str((a.get("purpose17") or {}).get("kind"))
                d = out17[tag].setdefault(key, {})
                d[v] = d.get(v, 0) + 1

    second = {"THREAT_NEXT": [0, 0], "TAKES": [0, 0]}
    for r in kept:
        if r["ask"]["purpose"]["kind"] in ("THREAT", "NEXT", "TAKES") and r.get("second") and r["second"].get("asked"):
            key = "TAKES" if r["ask"]["purpose"]["kind"] == "TAKES" else "THREAT_NEXT"
            second[key][1] += 1
            second[key][0] += bool(r["second"]["yes"])

    return {
        "rows": len(rows), "after_reading": len(kept), "old": old, "others": others, "answered": answered,
        "kinds": kinds, "silent": len(silent_rows), "silent_none": len(none_silent), "silent_takes": len(takes_silent),
        "tried": {"threat": threats, "next": nexts, "none": nothing_tried},
        "x_kind": xkinds, "ending_no_queens": ends, "trade": trades, "in_17_1": out17, "second_17_1": second,
    }


def main():
    doc, reask = load(), load(REASK)
    rows = doc["rows"]
    print(json.dumps(counts(rows, reask["rows"]), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
