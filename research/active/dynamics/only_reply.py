"""Is there only one reply that punishes a mistake, and do people find it?

Preregistered 2026-12-25 (Claude) before any search on these games. Target: Human
transfer. Sentences at stake, column 8 of COMMENTARY_GUIDE: "23.Nf3 is punished by
...e4 only; after any other reply half of the loss is gone", and, if the games bear
it out, "it is a quiet move, and masters missed such a reply this often". `story`
now names the reply and leaves the learner to think that the move simply loses.

Product code under test: c3x_only_reply (definitions of ONLY, SEVERAL, look there).

Games: rozim/ChessData aaadf90e, ChessNostalgia.com/2005_part_01.pgn, a file read by
no earlier study (single games may also stand in tournament files read before; this
question was not asked of them). Both players with an Elo of 1000 to 2900, at least
30 plies, order by SHA-256(SEED | moves). One mistake per game: one search to depth
10 per position from ply 12; places where the score drops by 70 cp or more, in order
of hash, the first that is a mistake at depths 14 to 16: loss >= 80 at each, best
score within 400, not still winning by 300, and the game goes on. Until 1500 mistakes,
4000 games or 150 minutes, whichever is first; the rows are then those of complete
blocks of 40 games. Development: first 120 games by hash of 1997-1998_part_01.pgn: 69
mistakes, 37 ONLY without recaptures, 25 of 27 of them the same in 17.1. ESCAPE was
split from QUIET after reading those 69; no rule or limit was changed.

Per mistake: the class; the look of the punishing reply (RECAPTURE, FORCING, ESCAPE,
QUIET); FOUND, whether the reply of the game punishes (keeps, UNCLEAR ones leave the
count); SEEN, the lowest depth from which the punishing reply stays the engine's
first choice up to 16; the opponent's Elo.
Second engine, Stockfish 17.1, on the first 120 ONLY that are no recapture: measures
the same move again. Asked where it finds a loss too; it confirms if it also says ONLY
with the same reply.

Rules:
  USEFUL: lower Wilson end of ONLY without recaptures among all mistakes >= .15.
    MARGINAL: upper end < .10. Else SOME.
  TRUST: lower Wilson end of the 17.1 share >= .60, at least 60 asked. NOT_TRUSTED:
    upper end < .60. Else UNCLEAR.
  ONLY_IS_HARD: FOUND after SEVERAL minus FOUND after ONLY (no recaptures), 95%
    Newcombe interval above 0. This is partly arithmetic: more good replies, more
    luck. It is reported, and earns no sentence.
  QUIET_IS_HARD: among ONLY, FOUND of FORCING minus FOUND of QUIET (ESCAPE left out),
    lower Newcombe end > 0, and the difference keeps its sign in both halves of the loss (split at the
    median) and in both halves of the opponent's Elo. NOT_SHOWN otherwise; EQUAL if
    the whole interval lies within +-.10. At least 60 of each, else HOLD.
  DEPTH_IS_HARD: the same rule for ONLY seen by depth 6 or lower against later.
Fewer than 300 mistakes: everything HOLD.
Use fixed in advance: with TRUST and not MARGINAL, `story` says that the reply is the
only one. With QUIET_IS_HARD as well, it adds, for a quiet one, how often players of
these games found such replies, as a count and not as a claim about the player.
Thirty sentences are read before that; an empty kind found by reading is removed and
counted, never added.
Gates (else HOLD): bench 2,593,605 and 2,030,154; three mistakes repeated identically.
Scope: rated players of 2005, over-the-board; finite searches without history; a
game may leave the right path later. A lost reply can have other causes than
difficulty: clock, a draw that is enough. FOUND says what was played, not why.
"""
import argparse
import hashlib
import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import chess
import chess.pgn

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "product"), str(Path(__file__).resolve().parent)]
import c3x_move_idea as M
import c3x_only_reply as O
import c3x_reason_check as R
from refutation_words import bench, wilson

SEED, WANT, MOST, MINUTES, BLOCK, SECOND = "C3X-only-reply-20261225", 1500, 4000, 150, 40, 120
SOURCE = "b8e6465a6abc62425c182e512d2284c4b33842621c0ff4408fb774a817f98fea"
SCAN, DROP, EARLY = 10, 70, 6
sha = lambda *x: hashlib.sha256("|".join(map(str, x)).encode()).hexdigest()


def elo(text):
    return int(text) if text.isdigit() and 1000 <= int(text) <= 2900 else None


def games(path, want=SOURCE):
    """Texts of the games in order; moves are parsed only for the games used."""
    data = path.read_bytes()
    if want and hashlib.sha256(data).hexdigest() != want:
        raise ValueError("SHA")
    parts = ["[Event " + p for p in data.decode("latin-1").split("[Event ")[1:]]
    return sorted(parts, key=lambda p: sha(SEED, " ".join(p.rpartition("]\n")[2].split())))


def parse(text):
    import io
    g = chess.pgn.read_game(io.StringIO(text))
    if g is None or g.errors or "FEN" in g.headers:
        return None
    moves = [m.uci() for m in g.mainline_moves()]
    w, b = elo(g.headers.get("WhiteElo", "")), elo(g.headers.get("BlackElo", ""))
    if len(moves) < 30 or not w or not b:
        return None
    return {"game": f"{g.headers.get('White')} - {g.headers.get('Black')}, {g.headers.get('Date', '')[:4]}", "moves": moves, "elo": [w, b]}


def places(engine, moves):
    """Plies where the score of the side that moved drops, by one search per position."""
    board, value = chess.Board(), []
    for uci in moves:
        got = M.curve(engine, board, list(board.legal_moves), SCAN)[SCAN] if len(value) >= 12 else None
        value.append(got and got[0])
        board.push_uci(uci)
    out = [i for i in range(12, len(moves) - 1) if None not in value[i:i + 2] and value[i] + value[i + 1] >= DROP and abs(value[i]) < 500]
    return sorted(out, key=lambda i: sha(SEED, i, *moves))


def seen(engine, at, reply):
    """Lowest depth from which the reply stays first up to the last one, or None."""
    c = M.curve(engine, at, list(at.legal_moves), O.DEPTHS[-1])
    first = None
    for d in range(O.DEPTHS[-1], 0, -1):
        if not c[d] or c[d][1][0] != reply:
            break
        first = d
    return first


def mistake(engine, g):
    for i in places(engine, g["moves"]):
        board = chess.Board()
        for uci in g["moves"][:i]:
            board.push_uci(uci)
        board = chess.Board(board.fen())
        move, answer = (chess.Move.from_uci(u) for u in g["moves"][i:i + 2])
        if board.legal_moves.count() < 2:
            continue
        card = O.measure(engine, board, move)
        if card["status"] in ("HOLD", "NO_LOSS") or max(map(abs, card["best_cp"])) > 400 or -min(card["reply_cp"]) >= 300:
            continue
        verdict, cp = O.judge(engine, board, card, answer)
        at = board.copy(stack=False)
        at.push(move)
        return {**card, "ply": i, "elo": g["elo"][board.turn], "answer": at.san(answer), "answer_cp": cp, "found": verdict, "seen": seen(engine, at, card["reply"])}
    return None


def newcombe(a, n, b, m):
    """Difference a/n - b/m with its 95% interval."""
    if not n or not m:
        return None
    p, q, (l1, u1), (l2, u2) = a / n, b / m, wilson(a, n), wilson(b, m)
    return [p - q, p - q - ((p - l1) ** 2 + (u2 - q) ** 2) ** .5, p - q + ((u1 - p) ** 2 + (q - l2) ** 2) ** .5]


def rate(rows):
    known = [r for r in rows if r["found"] != "UNCLEAR"]
    return sum(r["found"] == "PUNISHES" for r in known), len(known)


def contrast(easy, hard):
    """Is the second group found less often, overall and in each half of loss and Elo?"""
    a, b = rate(easy), rate(hard)
    out = {"easy": a, "hard": b, "difference": newcombe(*a, *b)}
    if min(a[1], b[1]) < 60:
        return {**out, "verdict": "HOLD"}
    signs = {}
    for name, key in (("loss", lambda r: statistics.mean(r["loss_cp"])), ("elo", lambda r: r["elo"])):
        middle = statistics.median(map(key, easy + hard))
        for half in (True, False):
            x, y = (rate([r for r in g if (key(r) <= middle) == half]) for g in (easy, hard))
            signs[f"{name} {'low' if half else 'high'}"] = [x, y, x[0] / x[1] - y[0] / y[1] if x[1] and y[1] else None]
    out["halves"] = signs
    _, low, high = out["difference"]
    same = all(s[2] is not None and s[2] > 0 for s in signs.values())
    return {**out, "verdict": "HARD" if low > 0 and same else "EQUAL" if -.10 < low and high < .10 else "NOT_SHOWN"}


def summary(rows):
    n = len(rows)
    counts = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    only = [r for r in rows if r["status"] == "ONLY" and r["look"] != "RECAPTURE"]
    several = [r for r in rows if r["status"] == "SEVERAL"]
    share = wilson(len(only), n)
    asked = [r["second_engine"]["yes"] for r in only if r.get("second_engine") and r["second_engine"]["asked"]]
    second = wilson(sum(asked), len(asked)) if asked else [0, 1]
    looks = {k: [r for r in only if r["look"] == k] for k in ("FORCING", "QUIET")}
    out = {"mistakes": n, "status": counts, "only_recapture": sum(r["status"] == "ONLY" and r["look"] == "RECAPTURE" for r in rows), "only": len(only), "only_share": share,
           "second": [sum(asked), len(asked), *second], "only_vs_several": contrast(several, only), "quiet": contrast(looks["FORCING"], looks["QUIET"]),
           "depth": contrast([r for r in only if r["seen"] and r["seen"] <= EARLY], [r for r in only if not r["seen"] or r["seen"] > EARLY])}
    out["use"] = "USEFUL" if share[0] >= .15 else "MARGINAL" if share[1] < .10 else "SOME"
    out["trust"] = "HOLD" if len(asked) < 60 else "TRUST" if second[0] >= .60 else "NOT_TRUSTED" if second[1] < .60 else "UNCLEAR"
    return hold(out) if n < 300 else out


def hold(out):
    out.update(use="HOLD", trust="HOLD")
    for k in ("only_vs_several", "quiet", "depth"):
        out[k]["verdict"] = "HOLD"
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path, help="ChessNostalgia.com/2005_part_01.pgn")
    p.add_argument("--engine", type=Path, required=True)
    p.add_argument("--second", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--development", type=int, default=0, help="another file, first games only, no verdict")
    a = p.parse_args()
    from c3x_explain_two_moves import evaluation_profile
    start, profile = time.time(), evaluation_profile("engine-default", threads=1, hash_mib=64)
    make, other = R.sessions(a.engine, profile), R.sessions(a.second, profile)
    gates = {} if a.development else {"bench16": bench(a.engine) == 2593605, "bench171": bench(a.second) == 2030154}
    pool_games = games(a.source, None if a.development else SOURCE)[:a.development or MOST]
    check = a.out.with_suffix(".jsonl")
    done = [json.loads(x) for x in check.read_text().splitlines()] if check.exists() else []

    def one(job):
        i, text = job
        g = parse(text)
        if g is None:
            return {"i": i, "row": None, "why": "NOT_ELIGIBLE"}
        with make() as (engine, _):
            row = mistake(engine, g)
        return {"i": i, "row": row and {"game": g["game"], **row}, "why": None if row else "NO_MISTAKE"}

    def again(row):
        with other() as (engine, _):
            c = O.measure(engine, chess.Board(row["fen"]), chess.Move.from_uci(row["move"]))
        asked = c["status"] not in ("HOLD", "NO_LOSS")
        return {"asked": asked, "yes": asked and c["status"] == "ONLY" and c["reply"] == row["reply"], "card": c}

    while len(done) < len(pool_games) and sum(bool(d["row"]) for d in done) < WANT and time.time() - start < MINUTES * 60:
        with ThreadPoolExecutor(2) as pool:
            got = list(pool.map(one, list(enumerate(pool_games))[len(done):len(done) + BLOCK]))
        with check.open("a") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in got)
        done += got
        print(len(done), sum(bool(d["row"]) for d in done), round((time.time() - start) / 60, 1), flush=True)
    rows = [d["row"] for d in done if d["row"]]
    ask = [r for r in rows if r["status"] == "ONLY" and r["look"] != "RECAPTURE"][:SECOND]
    with ThreadPoolExecutor(2) as pool:
        for r, got in zip(ask, pool.map(again, ask)):
            r["second_engine"] = got
    if not a.development:
        with make() as (engine, _):
            fresh = [O.measure(engine, chess.Board(r["fen"]), chess.Move.from_uci(r["move"])) for r in rows[:3]]
        gates["repeat"] = all(f[k] == r[k] for f, r in zip(fresh, rows) for k in f)
    out = {"summary": summary(rows), "gates": gates, "games": len(done), "not_eligible": sum(d["why"] == "NOT_ELIGIBLE" for d in done), "minutes": (time.time() - start) / 60, "rows": rows}
    if not all(gates.values()):
        hold(out["summary"])
    text = json.dumps(out, ensure_ascii=False, indent=1)
    a.out.write_text(text, encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, ensure_ascii=False, indent=1))
    print("sha256", hashlib.sha256(text.encode()).hexdigest())


if __name__ == "__main__":
    main()
