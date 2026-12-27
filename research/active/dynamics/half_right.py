"""Is half of a human mistake often right: the square but not the piece, or the piece?

Preregistered 2026-12-28 (Claude) before any search on these games. Target: Human
transfer. Sentences at stake, the form of COMMENTARY_GUIDE that has not been tried:
"taking on c3 is right, but with the queen, not the pawn", "the bishop has to move, but
to e3, not h4". `story` so far names the better move and not what it has in common with
the played one.

Product code under test: c3x_half_right (SQUARE, PIECE; NEEDED: the best move without the
shared half loses at least half as much, at depths 14, 15 and 16; look there). A sentence
is TOLD if NEEDED, and for PIECE only if the piece was not attacked anyway.

Games: rozim/ChessData aaadf90e, ChessNostalgia.com/2006_part_01.pgn, read by no earlier
study. Same eligibility, order and choice of one mistake per game as only_reply.py: Elo
1000 to 2900, 30 plies, places where the score drops by 70 cp at depth 10, the first that
loses >= 80 at each of depths 14 to 16 with the best score within 400 and the mover not
still winning by 300. Until 1800 mistakes or 90 minutes, in complete blocks of 40 games.
Development: the 1515 stored mistakes of only_reply_20261225.json, all SQUARE and a third
of PIECE measured: about 2.0% SQUARE and 7.5% PIECE NEEDED, attacked pieces included; the
sentences read there led to the exception for attacked pieces. The runner was tried on 80
games of 1997-1998_part_01.pgn (41 mistakes; the preregistration said 43 by error).

Twin: an unplayed legal move C, not A and not B, as bad as B: loss >= 80 at each depth,
mean loss .7 to 1.3 of B's, not still winning by 300; from one MultiPV search over all
moves at depth 10 the four closest in loss are tried in order, ties by hash. It is judged
against the same A in the same way.

Rules, for SQUARE and PIECE separately, over all mistakes:
  USE: USEFUL if the lower Wilson end of the TOLD share >= .02; RARE: upper end < .02;
    else SOME.
  TRUST: Stockfish 17.1 measures the first 80 TOLD mistakes again with its own best move.
    Asked where it finds a loss too; it agrees if it also says TOLD with the same half
    and the same better move OR another better move sharing that half. TRUST: lower Wilson
    end >= .60 and at least 20 asked; NOT_TRUSTED: upper end < .60; HOLD under 20 asked;
    else UNCLEAR.
  HUMAN: over mistakes with a twin, share of TOLD for B minus that for C, 95% paired
    bootstrap (10000 draws, seed 20261228): HUMAN if low > 0, NOT_HUMAN if high < .01,
    else UNCLEAR.
Fewer than 400 mistakes: everything HOLD. Fewer than 200 twins: HUMAN HOLD.
Use fixed in advance: a kind that is not RARE and has TRUST goes into `story` as one
sentence before the better move, only where measure() says it of the very better move that
`story` names. "People often get half of it right" may be said in the guide only with
HUMAN. RARE closes the kind. Thirty sentences are read first; an empty sort found by
reading is removed and counted, never added.
Gates (else HOLD): bench 2,593,605 and 2,030,154; three mistakes repeated identically.
Reported without a rule: captures among SQUARE, ATTACKED and FREE cases, Elo below and
from 2200.
Scope: finite searches of one engine family, no game history. NEEDED says that everything
outside the half is bad; where A is the only good move at all, that is true of its square
and of its piece alike. Nothing is known about what the player had in mind.
"""
import argparse
import hashlib
import json
import random
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import chess
import chess.engine

import only_reply as W  # sets the import paths
import c3x_half_right as H
import c3x_reason_check as R
from refutation_words import bench, wilson

SOURCE = "a4c87715cc5041042771665857ff48f1db0ea2a820fac9aafd7089c6c1a0631b"
WANT, MOST, MINUTES, BLOCK, SECOND, SCAN = 1800, 8000, 90, 40, 80, 10
KINDS = ("SQUARE", "PIECE")


def bad(best, own):
    """Loss at each depth if this is a mistake by the rules above, else None."""
    if None in (*best, *own) or max(map(abs, best)) > 400 or min(own) >= 300:
        return None
    lost = [x - y for x, y in zip(best, own)]
    return lost if min(lost) >= H.LOSS else None


def twin(engine, board, card):
    """Card of an unplayed move about as bad as the played one, or None."""
    a, b, best = card["better"][0], card["move"], card["best_cp"]
    loss, rows = statistics.mean(card["loss_cp"]), []
    infos = engine.analyse(board, chess.engine.Limit(depth=SCAN), multipv=board.legal_moves.count(), game=object())
    score = lambda i: i["score"].pov(board.turn).score(mate_score=100000)
    top = max(map(score, infos))
    for i in infos:
        m = i["pv"][0]
        if m.uci() not in (a, b):
            rows.append((abs(top - score(i) - loss), W.sha(W.SEED, board.fen(), m.uci()), m))
    for _, _, m in sorted(rows, key=lambda r: r[:2])[:4]:
        lost = bad(best, H.scores(engine, board, [m])[0])
        if lost and .7 * loss <= statistics.mean(lost) <= 1.3 * loss:
            return {"move": m.uci(), "san": board.san(m), "loss_cp": lost, **H.judge(engine, board, m, chess.Move.from_uci(a), best, lost)}
    return None


def mistake(engine, g):
    for i in W.places(engine, g["moves"]):
        board = chess.Board()
        for uci in g["moves"][:i]:
            board.push_uci(uci)
        board = chess.Board(board.fen())
        if board.legal_moves.count() < 2:
            continue
        card = H.measure(engine, board, chess.Move.from_uci(g["moves"][i]))
        if card["status"] in ("HOLD", "NO_LOSS") and card["half"] is None or bad(card["best_cp"], card["own_cp"]) is None:
            continue
        return {**card, "told": H.told(card), "words": H.words(board, card), "ply": i, "elo": g["elo"][not board.turn], "twin": twin(engine, board, card)}
    return None


def told(card, k):
    return card["half"] == k and H.told(card)


def difference(pairs, draws=10000):
    """Mean of x - y over pairs of truth values, with a 95% paired bootstrap interval."""
    d, rng = [int(x) - int(y) for x, y in pairs], random.Random(20261228)
    if not d:
        return None
    means = sorted(sum(rng.choices(d, k=len(d))) / len(d) for _ in range(draws))
    return [sum(d) / len(d), means[int(.025 * draws)], means[int(.975 * draws) - 1]]


def summary(rows):
    n, out = len(rows), {"mistakes": len(rows), "twins": sum(bool(r["twin"]) for r in rows)}
    for k in KINDS:
        mine = [r for r in rows if r["half"] == k]
        hits = [r for r in mine if told(r, k)]
        share = wilson(len(hits), n) if n else [0, 1]
        pairs = [(told(r, k), told(r["twin"], k)) for r in rows if r["twin"]]
        asked = [r["second_engine"]["yes"] for r in hits if r.get("second_engine") and r["second_engine"]["asked"]]
        second = wilson(sum(asked), len(asked)) if asked else [0, 1]
        d = difference(pairs)
        status = {}
        for r in mine:
            status[r["status"]] = status.get(r["status"], 0) + 1
        out[k] = {"shared": len(mine), "status": status, "needed_but_attacked": sum(r["status"] == "NEEDED" and not H.told(r) for r in mine), "told": len(hits), "told_share": share,
                  "captures": sum(chess.Board(r["fen"]).is_capture(chess.Move.from_uci(r["move"])) for r in hits),
                  "elo_below_2200": [sum(r["elo"] < 2200 for r in hits), sum(r["elo"] < 2200 for r in rows)],
                  "played_twin": [sum(x for x, _ in pairs), sum(y for _, y in pairs), len(pairs)], "difference": d, "second": [sum(asked), len(asked), *second],
                  "use": "HOLD" if n < 400 else "USEFUL" if share[0] >= .02 else "RARE" if share[1] < .02 else "SOME",
                  "trust": "HOLD" if n < 400 or len(asked) < 20 else "TRUST" if second[0] >= .60 else "NOT_TRUSTED" if second[1] < .60 else "UNCLEAR",
                  "human": "HOLD" if n < 400 or len(pairs) < 200 else "HUMAN" if d[1] > 0 else "NOT_HUMAN" if d[2] < .01 else "UNCLEAR"}
    return out


def hold(out):
    for k in KINDS:
        out[k].update(use="HOLD", trust="HOLD", human="HOLD")
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path, help="ChessNostalgia.com/2006_part_01.pgn")
    p.add_argument("--engine", type=Path, required=True)
    p.add_argument("--second", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    from c3x_explain_two_moves import evaluation_profile
    start, profile = time.time(), evaluation_profile("engine-default", threads=1, hash_mib=64)
    make, other = R.sessions(a.engine, profile), R.sessions(a.second, profile)
    gates = {"bench16": bench(a.engine) == 2593605, "bench171": bench(a.second) == 2030154}
    print(gates, flush=True)
    pool_games = W.games(a.source, SOURCE)[:MOST]
    check = a.out.with_suffix(".jsonl")
    done = [json.loads(x) for x in check.read_text().splitlines()] if check.exists() else []

    def one(job):
        i, text = job
        g = W.parse(text)
        if g is None:
            return {"i": i, "row": None, "why": "NOT_ELIGIBLE"}
        with make() as (engine, _):
            row = mistake(engine, g)
        return {"i": i, "row": row and {"game": g["game"], **row}, "why": None if row else "NO_MISTAKE"}

    def again(row):
        with other() as (engine, _):
            c = H.measure(engine, chess.Board(row["fen"]), chess.Move.from_uci(row["move"]))
        asked = c["status"] != "NO_LOSS" and c.get("loss_cp") is not None
        return {"asked": asked, "yes": asked and told(c, row["half"]), "same_move": c["better"] == row["better"], "card": c}

    while len(done) < len(pool_games) and sum(bool(d["row"]) for d in done) < WANT and time.time() - start < MINUTES * 60:
        with ThreadPoolExecutor(2) as pool:
            got = list(pool.map(one, list(enumerate(pool_games))[len(done):len(done) + BLOCK]))
        with check.open("a") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in got)
        done += got
        print(len(done), sum(bool(d["row"]) for d in done), round((time.time() - start) / 60, 1), flush=True)
    rows = [d["row"] for d in done if d["row"]]
    ask = [r for k in KINDS for r in [r for r in rows if told(r, k)][:SECOND]]
    with ThreadPoolExecutor(2) as pool:
        for r, got in zip(ask, pool.map(again, ask)):
            r["second_engine"] = got
    with make() as (engine, _):
        fresh = [H.measure(engine, chess.Board(r["fen"]), chess.Move.from_uci(r["move"])) for r in rows[:3]]
    gates["repeat"] = len(fresh) == 3 and all(f[k] == r[k] for f, r in zip(fresh, rows) for k in f)
    out = {"summary": summary(rows), "gates": gates, "games": len(done), "not_eligible": sum(d["why"] == "NOT_ELIGIBLE" for d in done), "minutes": (time.time() - start) / 60, "rows": rows}
    if not all(gates.values()):
        hold(out["summary"])
    text = json.dumps(out, ensure_ascii=False, indent=1)
    a.out.write_text(text, encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, ensure_ascii=False, indent=1))
    print("sha256", hashlib.sha256(text.encode()).hexdigest())


if __name__ == "__main__":
    main()
