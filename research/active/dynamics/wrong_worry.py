"""Did a mistake prevent something that was nothing? A count before any larger test.

Preregistered 2026-12-28 (Claude) before any search for this question. Target: Human
transfer. Sentence at stake, a form of COMMENTARY_GUIDE: "17.f4 stops ...Qg3, but that
was nothing, and it allows ...Nc5." A learner would read which of his worries was empty.

Positions: the 1815 mistakes of half_right_20261228.json (2006 games) with their stored
better move A, scores and equally bad unplayed twin C. The rows are known, this question
was not asked of them: the count decides whether a test on fresh games is worth its cost,
it confirms nothing.

WORRY: the mover passes (not in check, legal position). At depths 5 and 6 the opponent has
  the same best move T, and it costs the mover at least 100 cp against BASE, the mean of the
  stored best scores at depths 14 to 16.
STOPS(X): X is no capture and no check; after X, T is illegal or, searched alone at depth 6,
  costs at most half of what it costs after the pass.
NOTHING: T, searched alone at depth 14, costs at most 50 cp against BASE
  (a) after the pass itself, or
  (b) after A, where T is legal and at depth 6 still looks at least half as bad.
WRONG_WORRY(X) = WORRY and STOPS(X) and NOTHING. For the played move B and the twin C alike;
B and C lose at least 80 cp by selection. A mate score counts as a cost of 1000.

Rules, over all mistakes: RARE, the form is closed, if the upper Wilson end of the share for B
is below .02. Else WORTH_A_TEST if over the pairs with a twin the share for B minus that for
C has a 95% paired bootstrap low end above 0; else NOT_SPECIFIC: closed as well, because the
sentence fits any bad move. Whatever comes out, no sentence enters the product here.
Reported: the steps one by one, and examples to read.
Gates (else HOLD): bench 2,593,605; SHA-256 of the rows; three rows repeated identically.
"""
import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean

import chess

import half_right as W  # sets the import paths
import c3x_move_idea as M
import c3x_reason_check as R
from refutation_words import bench, wilson

ROWS = "6ba88a0d965524d3b346bd80350f6dc5b01121c9562d82f5b7fd9eed21d67664"
LOOK, DEEP, LARGE, SMALL = (5, 6), 14, 100, 50


def passed(board):
    """The position after a pass, or None."""
    if board.is_check():
        return None
    b = board.copy(stack=False)
    b.push(chess.Move.null())
    b = chess.Board(b.fen())
    return b if b.is_valid() and any(b.legal_moves) else None


def cost(engine, board, t, base, depth):
    """What t costs the side that is not to move, against base."""
    got = M.curve(engine, board, [t], depth)[depth]
    return None if got is None else base + got[0]


def after(board, uci):
    b = board.copy(stack=False)
    b.push_uci(uci)
    return b


def worry(engine, idle, base):
    """(T, its cost at the last shallow depth) or None."""
    c = M.curve(engine, idle, list(idle.legal_moves), LOOK[-1])
    if any(c[d] is None for d in LOOK) or len({c[d][1][0] for d in LOOK}) > 1 or min(base + c[d][0] for d in LOOK) < LARGE:
        return None
    t = chess.Move.from_uci(c[LOOK[-1]][1][0])
    alone = cost(engine, idle, t, base, LOOK[-1])
    return (t, alone) if alone is not None and alone >= LARGE else None


def stops(engine, board, uci, t, price, base):
    x = chess.Move.from_uci(uci)
    if board.is_capture(x) or board.gives_check(x):
        return False
    b = after(board, uci)
    if t not in b.legal_moves:
        return True
    now = cost(engine, b, t, base, LOOK[-1])
    return now is not None and now <= price / 2


def nothing(engine, board, idle, better, t, price, base):
    """Why T is harmless: "PASS", "BETTER" (the better move simply allows it) or None."""
    deep = cost(engine, idle, t, base, DEEP)
    if deep is not None and deep <= SMALL:
        return "PASS"
    b = after(board, better)
    if t not in b.legal_moves:
        return None
    shallow, deep = cost(engine, b, t, base, LOOK[-1]), cost(engine, b, t, base, DEEP)
    return "BETTER" if None not in (shallow, deep) and shallow >= price / 2 and deep <= SMALL else None


def study(engine, r):
    board, base = chess.Board(r["fen"]), mean(r["best_cp"])
    out = {"fen": r["fen"], "game": r["game"], "san": r["san"], "better": r["better_san"], "twin": r["twin"] and r["twin"]["san"], "worry": None, "nothing": None, "played": False, "other": False}
    idle = passed(board)
    found = idle and worry(engine, idle, base)
    if not found:
        return out
    t, price = found
    out.update(worry=idle.san(t), price=price, stops=stops(engine, board, r["move"], t, price, base), twin_stops=bool(r["twin"]) and stops(engine, board, r["twin"]["move"], t, price, base))
    if out["stops"] or out["twin_stops"]:
        out["nothing"] = nothing(engine, board, idle, r["better"][0], t, price, base)
        out.update(played=out["stops"] and bool(out["nothing"]), other=out["twin_stops"] and bool(out["nothing"]))
    return out


def summary(rows):
    n, hits = len(rows), sum(r["played"] for r in rows)
    pairs = [(r["played"], r["other"]) for r in rows if r["twin"]]
    share, d = wilson(hits, n), W.difference(pairs)
    return {"mistakes": n, "worry": sum(bool(r["worry"]) for r in rows), "played_stops": sum(bool(r.get("stops")) for r in rows), "wrong_worry": hits, "share": share,
            "why": {k: sum(r["played"] and r["nothing"] == k for r in rows) for k in ("PASS", "BETTER")},
            "twin_pairs": [sum(x for x, _ in pairs), sum(y for _, y in pairs), len(pairs)], "twin_stops": sum(bool(r.get("twin_stops")) for r in rows), "difference": d,
            "verdict": "RARE" if share[1] < .02 else "WORTH_A_TEST" if d and d[1] > 0 else "NOT_SPECIFIC"}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("rows", type=Path, help="half_right_20261228.json")
    p.add_argument("--engine", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    from c3x_explain_two_moves import evaluation_profile
    data = a.rows.read_bytes()
    gates = {"bench16": bench(a.engine) == 2593605, "rows": hashlib.sha256(data).hexdigest() == ROWS}
    make = R.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))

    def one(r):
        with make() as (engine, _):
            return study(engine, r)
    source = json.loads(data)["rows"]
    with ThreadPoolExecutor(2) as pool:
        rows = list(pool.map(one, source))
        first = [i for i, r in enumerate(rows) if r["worry"]][:3]
        gates["repeat"] = len(first) == 3 and list(pool.map(one, [source[i] for i in first])) == [rows[i] for i in first]
    out = {"summary": summary(rows), "gates": gates, "rows": rows}
    if not all(gates.values()):
        out["summary"]["verdict"] = "HOLD"
    text = json.dumps(out, ensure_ascii=False, indent=1)
    a.out.write_text(text, encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("summary", "gates")}, indent=1))
    print("sha256", hashlib.sha256(text.encode()).hexdigest())


if __name__ == "__main__":
    main()
