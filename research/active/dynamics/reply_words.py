"""What does the reply do that a small mistake runs into?

Preregistered 2026-12-24 (Claude) before any search on these games. Target:
Product. Sentence at stake: "17...Bh6 allows d5, which threatens d6." In the
survey of c3x_better_move 24 of 67 texts ended at the name of the reply. The words of
c3x_reply_purpose passed for refutations at depths 18 to 20 (REFUTATION_WORDS);
these replies belong to smaller losses and are read at depths 12 to 15, where a
half of the gap is nearer to the noise. That is why the test is repeated.
Development on 40 games of Corus 2003: 14 replies, 2 fakes passed in 13.

Product code under test: c3x_better_move.serves. For the told reply X of a pair,
THREAT and NEXT as in c3x_reply_purpose; the ban of T, with X allowed, must close
the gap by the rule that named X (R.judge: half at every depth, beyond the noise).
TAKES is counted with the silent ones: it was not trusted and is not told.

Games: rozim/ChessData aaadf90e, ChessNostalgia.com/1991-1993.pgn, read by no
earlier study, order by SHA-256(SEED | moves). One mistake per game: positions from
ply 12, not in check, in order of hash, at most 20 tried; the played move loses 50
to 300 cp at depth 14 and at least 40 at depth 16, best score within 400. The best
move at depth 14 is the better one. Blocks of 20 games until 100 told replies or
500 games.

Per told reply:
  OLD   the text already says what X does (c3x_scene_facts.tell);
  NEW   THREAT or NEXT is confirmed;
  FAKE  for every T tested, another legal move of the same position by hash is
        forbidden instead: does any pass?
Second engine, Stockfish 17.1: where it prefers the same move beyond its noise, does
the ban of T close the gap?

Rules, as for the refutations:
  USEFUL: lower Wilson end of NEW among those without OLD >= .30. MARGINAL: upper
    end < .15. Else SOME.
  TRUST: upper Wilson end of FAKE < .15 and lower Wilson end of the 17.1 share >= .60
    (at least 25 asked). NOT_TRUSTED: lower end of FAKE > .15 or upper end of the share
    < .60. Else UNCLEAR.
Fewer than 60 told replies: HOLD.
Use fixed in advance: with TRUST and not MARGINAL the sentence follows the reply in
`story`; otherwise nothing changes. All texts are read before that; an empty kind
found by reading is removed and counted, never added.
Gates (else HOLD): bench 2,593,605 and 2,030,154, both engines can forbid moves,
three cases repeated identically.
Scope: finite searches, no history, one engine family.
"""
import argparse
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import chess
import chess.engine
import chess.pgn

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "product"), str(Path(__file__).resolve().parent)]
import c3x_better_move as B
import c3x_move_idea as M
import c3x_reason_check as R
import c3x_reply_purpose as P
from refutation_words import bench, tactic, trust, wilson

SEED, WANT, MOST, TRIES = "C3X-reply-words-20261224", 100, 500, 20
SOURCE = "d474c61ba1f0363b86b45205a3401e21d08d83169a72fae1fd745caa0b9ed204"
sha = lambda *x: hashlib.sha256("|".join(map(str, x)).encode()).hexdigest()


def games(path, want=SOURCE):
    if want and hashlib.sha256(path.read_bytes()).hexdigest() != want:
        raise ValueError("SHA")
    out = {}
    with path.open(encoding="latin-1") as f:
        while (g := chess.pgn.read_game(f)) is not None:
            moves = [m.uci() for m in g.mainline_moves()]
            if not g.errors and "FEN" not in g.headers and len(moves) >= 30:
                out[" ".join(moves)] = (f"{g.headers.get('White')} - {g.headers.get('Black')}, {g.headers.get('Date', '')[:4]}", moves)
    return [out[k] for k in sorted(out, key=lambda k: sha(SEED, k))]


def mistake(engine, moves):
    """{fen, better, worse, loss_cp} of the first position by hash, or None."""
    board, places = chess.Board(), []
    for i, uci in enumerate(moves):
        if i >= 12 and not board.is_check() and board.legal_moves.count() > 1:
            places.append((board.fen(), uci))
        board.push_uci(uci)

    def value(b, moves, depth):
        i = engine.analyse(b, chess.engine.Limit(depth=depth), root_moves=moves, game=object())
        return i["score"].pov(b.turn).score(), i["pv"][0]
    for fen, uci in sorted(places, key=lambda p: sha(SEED, *p))[:TRIES]:
        b, m = chess.Board(fen), chess.Move.from_uci(uci)
        best, a = value(b, None, 14)
        if a == m or best is None or abs(best) > 400:
            continue
        own = value(b, [m], 14)[0]
        if own is None or not 50 <= best - own <= 300:
            continue
        late = [value(b, [x], 16)[0] for x in (a, m)]
        if None not in late and late[0] - late[1] >= 40:
            return {"fen": fen, "better": a.uci(), "worse": uci, "loss_cp": best - own}
    return None


def ask(make, card):
    """serves() and as many fake bans as it tried."""
    p = B.serves(make, card)
    board, x = chess.Board(card["fen"]), chess.Move.from_uci(card["reason"]["uci"])
    at = B.after(board, chess.Move.from_uci(card["worse"]))
    own, fake = set(M.option_moves(at, x)), []
    for t in p["tried"]:
        on = chess.Board(t["fen"])
        free = [m for m in on.legal_moves if not set(M.option_moves(on, m)) & (own | set(t["codes"]))]
        if free:
            m = min(free, key=lambda m: sha(SEED, card["fen"], on.fen(), m.uci()))
            left = R.blocked_gaps(make, card["fen"], [card["better"], card["worse"]], M.option_moves(on, m), R.DEPTHS)
            fake.append({"uci": m.uci(), "yes": R.judge(card["gap_cp"], left, card["bands_cp"])["status"] == "EXPLAINS", "left_cp": left})
    return {"old": tactic(at, x), "purpose": p, "text": P.words(p, at, x) if told(p) else None, "fake": fake}


def told(p):
    return p["kind"] in ("THREAT", "NEXT")


def second(make, card, p):
    if not told(p):
        return None
    pair = [card["better"], card["worse"]]
    with make() as (engine, _):
        gaps, bands, _ = R.measure(engine, card["fen"], pair, R.DEPTHS)
    if R.judge(gaps, gaps, bands)["status"] in ("HOLD_INCOMPLETE", "NOT_SEPARATED"):
        return {"asked": False, "yes": False}
    left = R.blocked_gaps(make, card["fen"], pair, p["codes"], R.DEPTHS)
    return {"asked": True, "yes": R.judge(gaps, left, bands)["status"] == "EXPLAINS", "gap_cp": gaps, "left_cp": left}


def summary(rows):
    n, silent = len(rows), [r for r in rows if not r["ask"]["old"]]
    new = [r for r in silent if told(r["ask"]["purpose"])]
    tested = [r for r in rows if r["ask"]["fake"]]
    fakes = sum(any(f["yes"] for f in r["ask"]["fake"]) for r in tested)
    asked = [r["second"]["yes"] for r in rows if r.get("second") and r["second"]["asked"]]
    share, fake = wilson(len(new), len(silent)), wilson(fakes, len(tested))
    out = {"replies": n, "old": n - len(silent), "silent": len(silent), "new": len(new), "new_share": share, "told_in_all": sum(told(r["ask"]["purpose"]) for r in rows),
           "fake": [fakes, len(tested), *fake], "second": [sum(asked), len(asked), *wilson(sum(asked), len(asked))]}
    if n < 60:
        return {**out, "use": "HOLD", "trust": "HOLD"}
    return {**out, "use": "USEFUL" if share[0] >= .30 else "MARGINAL" if share[1] < .15 else "SOME", "trust": trust(fake, sum(asked), len(asked), 25)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path, help="ChessNostalgia.com/1991-1993.pgn")
    p.add_argument("--engine", type=Path, default=os.environ.get("C3X_CASTLING_ENGINE"))
    p.add_argument("--second", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--development", type=int, default=0, help="another file, first games only, no verdict")
    a = p.parse_args()
    from c3x_explain_two_moves import evaluation_profile
    start, profile = time.time(), evaluation_profile("engine-default", threads=1, hash_mib=64)
    make, other = R.sessions(a.engine, profile), R.sessions(a.second, profile)
    gates = {} if a.development else {"bench16": bench(a.engine) == 2593605, "bench171": bench(a.second) == 2030154, "can_forbid": R.capability(a.engine)["pass"] and R.capability(a.second)["pass"]}
    pool_games = games(a.source, None if a.development else SOURCE)[:a.development or MOST]
    check = a.out.with_suffix(".jsonl")
    done = [json.loads(x) for x in check.read_text().splitlines()] if check.exists() else []

    def one(job):
        i, (name, moves) = job
        with make() as (engine, _):
            pair = mistake(engine, moves)
        if pair is None:
            return {"i": i, "game": name, "status": "NO_MISTAKE"}
        card = B.explain(make, pair["fen"], pair["better"], pair["worse"])
        out = {"i": i, "game": name, "loss_cp": pair["loss_cp"], "status": card["status"], "card": card}
        if card["status"] == "EXPLAINED":
            out["ask"] = ask(make, card)
            out["second"] = second(other, card, out["ask"]["purpose"])
        return out

    while len(done) < len(pool_games) and sum("ask" in r for r in done) < WANT:
        block = list(enumerate(pool_games))[len(done):len(done) + 20]
        with ThreadPoolExecutor(2) as pool:
            got = list(pool.map(one, block))
        with check.open("a") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in got)
        done += got
        s = summary([r for r in done if "ask" in r])
        print(len(done), round((time.time() - start) / 60, 1), {k: s[k] for k in ("replies", "old", "silent", "new")}, flush=True)
    rows = [r for r in done if "ask" in r][:WANT]
    if not a.development:
        plain = lambda x: json.loads(json.dumps(x, ensure_ascii=False))
        gates["repeat"] = all(plain(ask(make, r["card"])) == plain(r["ask"]) for r in rows[:3])
    counts = {}
    for r in done:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    out = {"summary": summary(rows), "gates": gates, "games": counts, "minutes": (time.time() - start) / 60, "rows": rows}
    if not all(gates.values()):
        out["summary"].update(use="HOLD", trust="HOLD")
    text = json.dumps(out, ensure_ascii=False, indent=1)
    a.out.write_text(text, encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, ensure_ascii=False, indent=1))
    print("sha256", hashlib.sha256(text.encode()).hexdigest())


if __name__ == "__main__":
    main()
