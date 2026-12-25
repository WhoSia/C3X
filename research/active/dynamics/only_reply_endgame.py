"""Does the tablebase agree when `story` says a reply is the only one? More endgames.

Preregistered 2026-12-25 (Claude) before any search on the games below. Target: Human
transfer, column 8 of COMMENTARY_GUIDE. Sentence at stake: "64...Bg4 punishes this,
and nothing else does". With seven men or fewer the tablebase knows every reply, so
the sentence can be checked against exact truth. A first look (ONLY_REPLY_20261225,
"Against exact truth") had 11 such positions: 9 agree, 1 not, 1 without contrast.
Too few for a rate. This unit asks the same question of more games, nothing else.

Same design as only_reply.py, unchanged: same file and SHA, same SEED and order, same
eligibility, same one-mistake-per-game rule, same product code (c3x_only_reply), same
engine (SF16 patched, bench 2,593,605). New: the games after the first 2560 in that
order (indices 2560 to 10559), none of which the first run read.

Shortcut, exact for this question: a game whose main line never has a position of at
most seven men right after a candidate mistake (ply 12 to the second-last) cannot
give a row of this set, so it is skipped without search. All others go through
only_reply.mistake() as before; most of them give a middlegame mistake and no row.
Hence no new denominator of all mistakes is claimed.

Set: rows whose position after the mistake has at most seven men, status ONLY, look
not RECAPTURE (the 11 of the first run came out by the same filter).
Truth per row, from the Lichess tablebase for that position (via MCP-Hub, answers kept
verbatim in a file): result for the replier of every legal reply, win > draw > loss,
cursed-win and blessed-loss as draws (50-move rule); maybe-win, maybe-loss or a
missing reply leave the row HOLD.
  AGREE        the named reply is the only one with the best result
  OTHERS       the named reply has the best result, and other replies too
  WORSE        the named reply does not have the best result
  NO_CONTRAST  every reply has the same result
Rules, on the first-run 11 plus the new rows together (both drawn by the same design):
comparable = AGREE + OTHERS + WORSE. AGREE share, Wilson 95%:
  TRUSTED      lower end >= .60
  NOT_TRUSTED  upper end < .60
  UNCLEAR      otherwise; fewer than 20 comparable: HOLD, counts only.
The new rows alone are reported beside it.
Use fixed in advance: TRUSTED leaves `story` as it is. Otherwise `story` should say
"only" in a position of seven men or fewer only where the tablebase agrees (a later
unit), and the report says so.
Stop: index 10560, or 120 minutes, whichever first; rows of complete blocks of 40.
Gates (else HOLD): bench 2,593,605; the first-run 11 recomputed from its result file
(SHA-256 687f1fd1...) by the same filter; their tablebase verdicts kept with the rest.
Scope: rated players of 2005, over the board; searches at depths 14 to 16; the
tablebase ignores the game's halfmove clock and history. "Only" in `story` is about
half of the loss at those depths, the tablebase about the result: a reply can keep the
win while the engine's margin says otherwise. That gap is what is measured.
"""
import argparse
import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parent))
import only_reply as Q  # noqa: E402  (sets the product paths)
from refutation_words import bench, wilson  # noqa: E402

START, STOP, MINUTES, BLOCK, MEN, LEAST = 2560, 10560, 120, 40, 7, 20
FIRST = "687f1fd18eb8c7eb3b2096842069588f21e1a72ccc2fe8362d1efb7e648c680d"
VALUE = {"win": 2, "cursed-win": 1, "draw": 1, "blessed-loss": 1, "loss": 0}


def after(row):
    board = chess.Board(row["fen"])
    board.push_uci(row["move"])
    return board


def in_set(row):
    return len(after(row).piece_map()) <= MEN and row["status"] == "ONLY" and row["look"] != "RECAPTURE"


def reaches(moves):
    """Is there a position of at most MEN men right after a candidate mistake?"""
    board = chess.Board()
    for i, uci in enumerate(moves[:-1]):
        board.push_uci(uci)
        if i >= 12 and len(board.piece_map()) <= MEN:
            return True
    return False


def verdict(answer, reply):
    """AGREE, OTHERS, WORSE, NO_CONTRAST or HOLD from one tablebase answer."""
    if not answer or answer.get("status") != "ok" or answer.get("source") != "tablebase":
        return "HOLD"
    moves = answer.get("moves") or []
    if len(moves) != answer.get("legal_moves") or not moves:
        return "HOLD"
    value = {m["uci"]: VALUE.get(m["result_for_mover"]) for m in moves}
    if None in value.values() or reply not in value:
        return "HOLD"
    best = max(value.values())
    if min(value.values()) == best:
        return "NO_CONTRAST"
    if value[reply] < best:
        return "WORSE"
    return "AGREE" if sum(v == best for v in value.values()) == 1 else "OTHERS"


def judge(rows, answers):
    out = {"AGREE": 0, "OTHERS": 0, "WORSE": 0, "NO_CONTRAST": 0, "HOLD": 0}
    for r in rows:
        r["truth"] = verdict(answers.get(after(r).fen()), r["reply"])
        out[r["truth"]] += 1
    n = out["AGREE"] + out["OTHERS"] + out["WORSE"]
    share = wilson(out["AGREE"], n) if n else [0, 1]
    rule = "HOLD" if n < LEAST else "TRUSTED" if share[0] >= .60 else "NOT_TRUSTED" if share[1] < .60 else "UNCLEAR"
    return {**out, "comparable": n, "agree_share": share, "verdict": rule}


def first_run(path):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != FIRST:
        raise ValueError("FIRST_SHA")
    return [r for r in json.loads(data)["rows"] if in_set(r)]


def search(a):
    from c3x_explain_two_moves import evaluation_profile
    start, profile = time.time(), evaluation_profile("engine-default", threads=1, hash_mib=64)
    make = Q.R.sessions(a.engine, profile)
    gates = {"bench16": bench(a.engine) == 2593605}
    pool_games = Q.games(a.source)[START:STOP]
    check = a.out.with_suffix(".jsonl")
    done = [json.loads(x) for x in check.read_text().splitlines()] if check.exists() else []

    def one(job):
        i, text = job
        g = Q.parse(text)
        if g is None:
            return {"i": i, "row": None, "why": "NOT_ELIGIBLE"}
        if not reaches(g["moves"]):
            return {"i": i, "row": None, "why": "NO_ENDGAME"}
        with make() as (engine, _):
            row = Q.mistake(engine, g)
        return {"i": i, "row": row and {"game": g["game"], **row}, "why": None if row else "NO_MISTAKE"}

    while len(done) < len(pool_games) and time.time() - start < MINUTES * 60:
        jobs = list(enumerate(pool_games, START))[len(done):len(done) + BLOCK]
        with ThreadPoolExecutor(a.threads) as pool:
            got = list(pool.map(one, jobs))
        with check.open("a") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in got)
        done += got
        rows = [d["row"] for d in done if d["row"]]
        print(len(done), len(rows), sum(map(in_set, rows)), round((time.time() - start) / 60, 1), flush=True)
    rows = [d["row"] for d in done if d["row"]]
    why = {k: sum(d["why"] == k for d in done) for k in ("NOT_ELIGIBLE", "NO_ENDGAME", "NO_MISTAKE")}
    out = {"gates": gates, "games": len(done), "last_index": START + len(done) - 1, "why": why, "mistakes_in_endgame_games": len(rows),
           "small": [r for r in rows if len(after(r).piece_map()) <= MEN], "set": [r for r in rows if in_set(r)], "minutes": (time.time() - start) / 60}
    a.out.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k not in ("small", "set")}, indent=1), "set", len(out["set"]))


def report(a):
    """Tablebase verdicts; answers: JSON object FEN -> chess_position answer, verbatim."""
    found = json.loads(a.out.read_text(encoding="utf-8"))
    answers = json.loads(a.answers.read_text(encoding="utf-8"))
    old, new = first_run(a.first), found["set"]
    gates = {**found["gates"], "first11": len(old) == 11}
    out = {"gates": gates, "first": judge(old, answers), "new": judge(new, answers), "all": judge(old + new, answers),
           "rows": [{k: r[k] for k in ("game", "fen", "move", "san", "reply", "reply_san", "look", "elo", "found", "truth")} for r in old + new]}
    if not all(gates.values()):
        out["all"]["verdict"] = "HOLD"
    text = json.dumps(out, ensure_ascii=False, indent=1)
    a.report.write_text(text, encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))
    print("sha256", hashlib.sha256(text.encode()).hexdigest())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, help="ChessNostalgia.com/2005_part_01.pgn")
    p.add_argument("--engine", type=Path)
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--first", type=Path, help="only_reply_20261225.json (first run)")
    p.add_argument("--answers", type=Path, help="tablebase answers, FEN -> answer")
    p.add_argument("--report", type=Path)
    a = p.parse_args()
    report(a) if a.answers else search(a)


if __name__ == "__main__":
    main()
