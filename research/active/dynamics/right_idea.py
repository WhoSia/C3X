"""Is a played mistake often the right idea at the wrong moment?

Preregistered 2026-12-24 (Claude) before any search on these games. Target:
Human transfer. Sentence at stake: "a4 is the right idea, one move too early:
h3 first, and a4 comes next." Found on one real position (Lamb-Southam 1992,
17.a4); in the stored lines of two_lines.py the worse move comes back later in
the better move's line in 66 of 250 pairs, at the mover's next turn in 24.

Two questions. Can the sentence be said often enough to matter? And does it say
something about human moves, or would any equally bad move become playable?

Games: rozim/ChessData aaadf90e, Chessopolis.com BRIT60 and BRIT70 (British
tournaments), read by no earlier study. Games of >= 30 plies, one mistake each:
positions from ply 12 on in order of SHA-256(SEED | moves | ply), at most 20 per
game, not in check, until the played move B is a mistake. SF16, new game per search:
  loss at depth 14 (best root move against B alone) 50 to 300 cp, at depth 16 at
  least 40, and the best score within 400 cp. A is the best move at depth 14.
Twin C: an unplayed legal move, not A, with a loss at depth 14 between .7 and
1.3 of B's; the closest, ties by hash; never the same from-to as A or B.

Test, the same for X = B and X = C. After A take the opponent's three best
replies (MultiPV 3, depth 14). At each the mover's loss by playing X there
(best against X alone, depth 14), "gone" if X is illegal. RIGHT_IDEA(X): after
the best reply X is legal and loses at most max(15 cp, a quarter of its first
loss), and the same holds after at least two of the three replies (of all, if
there are fewer). Mate scores: that reply counts as not holding.

Main rule: D = share(B) - share(C) over games, paired bootstrap, 95%.
  HUMAN: low end > 0. NOT_HUMAN: high end < .05. Else UNCLEAR.
  FREQUENT: Wilson low end of share(B) >= .10. RARE: high end < .05. Else SOME.
Fewer than 150 mistakes with a twin: HOLD.
Second engine: Stockfish 17.1, depth 14, unmodified: among RIGHT_IDEA(B) of
SF16, share where 17.1 also finds B a loss >= 40 cp now and RIGHT_IDEA after the
same A. CONFIRMED if the Wilson low end >= .60 (needs 20 cases).
Reported: tie to a refutation (the best reply to B is then illegal or no longer
best against B after A), by phase, forcing A (check or capture) against quiet A.
Use: FREQUENT or SOME, with CONFIRMED: the sentence goes into the product, said
only when the test holds in that position. HUMAN allows "typical of human
mistakes"; without it that may not be said.
Gates (else HOLD): bench 2,593,605 and 2,030,154; ten games repeated identically.
Scope: one node ahead, three replies; no history; nobody's intention is known.
"""
import argparse
import hashlib
import json
import os
import random
import re
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import chess
import chess.engine
import chess.pgn

SEED = "C3X-right-idea-20261224"
FILES = {"BRIT60.pgn": "5d0d98a49d5e1094fff3cfa3aab3a3392f2ef23935846c772e037fbc6370daa7", "BRIT70.pgn": "01689d440f845e8bb3e940e69f9154bcc632cae2302acf17848e918c304b03b5"}
DEPTH, DEEP, TRIES = 14, 16, 20


def games(folder):
    out = {}
    for name, sha in FILES.items():
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != sha:
            raise ValueError(f"SHA {name}")
        with (folder / name).open(encoding="latin-1") as f:
            while (g := chess.pgn.read_game(f)) is not None:
                moves = [m.uci() for m in g.mainline_moves()]
                if not g.errors and "FEN" not in g.headers and len(moves) >= 30:
                    out[" ".join(moves)] = moves
    return sorted(out.values())


def order(*parts):
    return hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()


def value(engine, board, move=None, depth=DEPTH):
    """(cp for the side to move or None, first move)"""
    i = engine.analyse(board, chess.engine.Limit(depth=depth), root_moves=[move] if move else None, game=object())
    return i["score"].pov(board.turn).score(), i["pv"][0] if i.get("pv") else None


def twin(engine, board, a, b, loss, best):
    """An unplayed move about as bad as b."""
    rows = []
    for i in engine.analyse(board, chess.engine.Limit(depth=DEPTH), multipv=board.legal_moves.count(), game=object()):
        m, v = i["pv"][0], i["score"].pov(board.turn).score()
        if v is not None and m not in (a, b) and (m.from_square, m.to_square) != (b.from_square, b.to_square) and .7 * loss <= best - v <= 1.3 * loss:
            rows.append((abs(best - v - loss), order(SEED, board.fen(), m.uci()), m))
    for _, _, m in sorted(rows, key=lambda r: r[:2])[:4]:
        v = value(engine, board, m)[0]  # the same kind of search as for b
        if v is not None and .7 * loss <= best - v <= 1.3 * loss:
            return m, best - v
    return None


def holds(loss_now, loss_then):
    return loss_then is not None and loss_then <= max(15, loss_now / 4)


def right_idea(checks):
    """checks: per reply, best reply first, True or False."""
    return bool(checks) and checks[0] and sum(checks) >= min(2, len(checks))


def later(engine, board, a, x, loss):
    """What x costs after a and each of the three best replies."""
    after = board.copy(stack=False)
    after.push(a)
    if after.is_game_over():
        return []
    out = []
    for i in engine.analyse(after, chess.engine.Limit(depth=DEPTH), multipv=3, game=object()):
        reply = i["pv"][0]
        at = after.copy(stack=False)
        at.push(reply)
        row = {"reply": reply.uci(), "san": after.san(reply), "loss_cp": None}
        if x in at.legal_moves:
            top, own = value(engine, at)[0], value(engine, at, x)[0]
            row["loss_cp"] = max(0, top - own) if None not in (top, own) else None
        out.append({**row, "holds": holds(loss, row["loss_cp"])})
    return out


def mistake(engine, moves):
    """The first played mistake of a game in hash order, or None."""
    game = " ".join(moves)
    for ply in sorted(range(12, len(moves)), key=lambda p: order(SEED, game, p))[:TRIES]:
        board = chess.Board()
        for m in moves[:ply]:
            board.push_uci(m)
        board = chess.Board(board.fen())
        b = chess.Move.from_uci(moves[ply])
        if board.is_check() or board.legal_moves.count() < 3:
            continue
        (best, a), (own, _) = value(engine, board), value(engine, board, b)
        if None in (best, own) or a == b or abs(best) > 400 or not 50 <= best - own <= 300:
            continue
        deep, own_deep = value(engine, board, None, DEEP)[0], value(engine, board, b, DEEP)[0]
        if None not in (deep, own_deep) and deep - own_deep >= 40:
            return ply, board, a, b, best, best - own
    return None


def study(make, moves):
    with make() as engine:
        found = mistake(engine, moves)
        if not found:
            return None
        ply, board, a, b, best, loss = found
        c = twin(engine, board, a, b, loss, best)
        row = {"game": order(SEED, " ".join(moves)), "ply": ply, "fen": board.fen(), "a": a.uci(), "b": b.uci(), "san": [board.san(a), board.san(b)], "best_cp": best, "loss_cp": loss,
               "forcing": board.is_capture(a) or board.gives_check(a), "pieces": chess.popcount(board.occupied)}
        row["played"] = later(engine, board, a, b, loss)
        row["idea"] = right_idea([r["holds"] for r in row["played"]])
        if c:
            row["twin"] = {"move": c[0].uci(), "san": board.san(c[0]), "loss_cp": c[1], "later": later(engine, board, a, c[0], c[1])}
            row["twin"]["idea"] = right_idea([r["holds"] for r in row["twin"]["later"]])
        after = board.copy(stack=False)
        after.push(b)
        r = value(engine, after)[1]
        row["refutation"] = after.san(r) if r else None
        return row


def second(make, row):
    """The same sentence asked of another engine."""
    with make() as engine:
        board, a, b = chess.Board(row["fen"]), chess.Move.from_uci(row["a"]), chess.Move.from_uci(row["b"])
        va, vb = value(engine, board, a)[0], value(engine, board, b)[0]
        if None in (va, vb) or va - vb < 40:
            return {"loss_cp": None if None in (va, vb) else va - vb, "idea": False}
        checks = later(engine, board, a, b, va - vb)
        return {"loss_cp": va - vb, "later": checks, "idea": right_idea([r["holds"] for r in checks])}


def wilson(k, n, z=1.959964):
    if not n:
        return [0.0, 1.0]
    p, d = k / n, 1 + z * z / n
    m, w = p + z * z / (2 * n), z * ((p * (1 - p) + z * z / (4 * n)) / n) ** .5
    return [(m - w) / d, (m + w) / d]


def summary(rows, draws=10000):
    pairs = [(r["idea"], r["twin"]["idea"]) for r in rows if "twin" in r]
    n = len(pairs)
    out = {"mistakes": len(rows), "with_twin": n, "played": sum(p for p, _ in pairs), "twin": sum(t for _, t in pairs), "all_played": sum(r["idea"] for r in rows)}
    out["played_wilson"] = wilson(out["all_played"], len(rows))
    if n < 150:
        return {**out, "human": "HOLD", "often": "HOLD"}
    rng, got = random.Random(20261224), []
    for _ in range(draws):
        s = rng.choices(pairs, k=n)
        got.append(sum(p - t for p, t in s) / n)
    got.sort()
    low, high = got[int(.025 * draws)], got[int(.975 * draws) - 1]
    lo, hi = out["played_wilson"]
    return {**out, "difference": (out["played"] - out["twin"]) / n, "low": low, "high": high,
            "human": "HUMAN" if low > 0 else "NOT_HUMAN" if high < .05 else "UNCLEAR", "often": "FREQUENT" if lo >= .10 else "RARE" if hi < .05 else "SOME"}


def confirm(rows):
    asked = [r for r in rows if "second" in r]
    k, n = sum(r["second"]["idea"] for r in asked), len(asked)
    w = wilson(k, n)
    return {"asked": n, "also": k, "wilson": w, "verdict": "HOLD" if n < 20 else "CONFIRMED" if w[0] >= .60 else "NOT_CONFIRMED"}


def engine_of(path):
    from contextlib import contextmanager

    @contextmanager
    def make():
        e = chess.engine.SimpleEngine.popen_uci(str(path), timeout=30)
        try:
            e.configure({"Threads": 1, "Hash": 64})
            yield e
        finally:
            e.quit()
    return make


def bench(path):
    text = subprocess.run([str(path), "bench"], capture_output=True, text=True).stderr
    return int(re.search(r"Nodes searched\s*:\s*(\d+)", text).group(1))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--stock", type=Path, default=os.environ.get("C3X_STOCKFISH"))
    p.add_argument("--second", type=Path, required=True)
    p.add_argument("--threads", type=int, default=2)
    p.add_argument("--limit", type=int)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    start, first, other = time.time(), engine_of(a.stock), engine_of(a.second)
    gates = {"bench16": bench(a.stock) == 2593605, "bench171": bench(a.second) == 2030154}
    work = games(a.folder)[:a.limit]
    with ThreadPoolExecutor(a.threads) as pool:
        done = list(pool.map(lambda g: study(first, g), work))
        gates["repeat"] = all(study(first, g) == r for g, r in list(zip(work, done))[:10])
        rows = [r for r in done if r]
        asked = [r for r in rows if r["idea"]]
        for r, s in zip(asked, pool.map(lambda r: second(other, r), asked)):
            r["second"] = s
    out = {"schema": "c3x-right-idea-v1", "gates": gates, "games": len(work), "minutes": (time.time() - start) / 60, "main": summary(rows), "confirm": confirm(rows), "rows": rows}
    if not all(gates.values()):
        out["main"]["human"] = out["main"]["often"] = out["confirm"]["verdict"] = "HOLD"
    a.out.write_text(json.dumps(out))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
