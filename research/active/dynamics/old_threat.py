"""Did the player overlook a threat that was there, or let a new one in?

Preregistered 2026-12-28 (Claude) before any search on these games. Target: Product, the
scenes of `story`. Sentences at stake, for column 3 of COMMENTARY_GUIDE: "...Ng4 was a
threat before 17.a4 already, and a4 does not stop it", "...Rxc5 was no threat before
29.Nd2: the knight on b3 guarded c5". `story` so far names the reply and leaves open which
question the player should have asked: "what does he want?" or "what does my move leave?"

Product code under test: c3x_old_threat (STOOD, NEW, told(); look there).

Games: rozim/ChessData aaadf90e, ChessNostalgia.com/2007.pgn, a file read by no earlier
study (its Corus 2007 games were read in REFUTATION_WORDS, for another question). Order,
eligibility and choice of one mistake per game as in only_reply.py: Elo 1000 to 2900, 30
plies, places where the score drops by 70 cp at depth 10, the first that loses >= 80 at
each of depths 14 to 16 with the best score within 400 and the mover not still winning by
300. Until 1000 mistakes, 4000 games or 80 minutes, in complete blocks of 40 games.
Development: 160 games of 1997-1998_part_01.pgn, 95 mistakes: 34 STOOD and 27 NEW before
the filter of told(), which was made by reading them; with it 8 STOOD and 5 NEW of the first 43 mistakes are told. The
reply after the better move was STOOD in 3 of 34 against 17 of the same 34; 17.1 agreed in
46 of 48 (both counts before the filter).

Twin: an unplayed legal move as bad as the played one (mean loss .7 to 1.3 of it, >= 80 at
each depth), chosen as in half_right.py, measured with its own punishing reply.
Control: the opponent's best reply to the BETTER move, if it is another move. It punishes
nothing. It is asked in the same way whether it was a threat before.

Rules, a sentence counts only if told():
  USE, for STOOD and NEW: USEFUL if the lower Wilson end of its share among all mistakes
    >= .10; RARE: upper end < .02; else SOME.
  TRUST, for each: Stockfish 17.1 is asked about the same reply to the same mistake, first
    80 of the kind; asked where it sees a loss of 80 with that reply at each depth. TRUST:
    lower Wilson end of the same told() verdict >= .70, at least 40 asked; NOT_TRUSTED:
    upper end < .70; else UNCLEAR.
  SPECIFIC, for STOOD: over mistakes where both replies have a clear class or UNCLEAR, share
    of STOOD told for the punishing reply minus TWICE that for the control, 95% paired
    bootstrap (10000 draws, seed 20261228): SPECIFIC if low > 0, NOT_SPECIFIC if high < 0,
    else UNCLEAR. At least 200 pairs, else HOLD.
  HUMAN, for each: share for the played move minus share for its twin, same bootstrap.
    MORE if low > 0, LESS if high < 0, SAME if the interval lies within +-.05, else UNCLEAR.
Fewer than 400 mistakes: everything HOLD. Fewer than 200 twins: HUMAN HOLD.
Use fixed in advance: a kind that is not RARE and has TRUST, and for STOOD also SPECIFIC,
goes into `story` as one sentence after the reply it is about, only where measure() finds
the very reply that the scene has named. "Players overlook standing threats more than
chance would" may be said only with MORE. Forty sentences are read first; an empty sort
found by reading is removed and counted, never added.
Gates (else HOLD): bench 2,593,605 and 2,030,154; three mistakes repeated identically.
Reported without a rule: signs, Elo below 2200, how often the opponent punished.
Scope: finite searches of one engine family, no game history, rated players. A pass is a
thought experiment. STOOD does not say that the player failed to see the threat: he may
have judged it harmless.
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
import c3x_old_threat as T
import c3x_only_reply as O
import c3x_reason_check as R
from half_right import bad, difference
from refutation_words import bench, wilson

SOURCE = "fd67aa1cdc1244eaed4409e1c5e69cfa08f2b03b19a9e0086250446917dc9ed1"
WANT, MOST, MINUTES, BLOCK, SECOND, SCAN, LEAST = 1000, 4000, 80, 40, 80, 10, 400
KINDS = T.TOLD


def twin(engine, board, card):
    """An unplayed move about as bad as the played one, with its own punishing reply, or None."""
    a, b, loss, rows = card["better"][0], card["move"], statistics.mean(card["loss_cp"]), []
    infos = engine.analyse(board, chess.engine.Limit(depth=SCAN), multipv=board.legal_moves.count(), game=object())
    score = lambda i: i["score"].pov(board.turn).score(mate_score=100000)
    top = max(map(score, infos))
    for i in infos:
        m = i["pv"][0]
        if m.uci() not in (a, b):
            rows.append((abs(top - score(i) - loss), W.sha(W.SEED, board.fen(), m.uci()), m))
    for _, _, m in sorted(rows, key=lambda r: r[:2])[:4]:
        own = O.scores(engine, board, [m])[0]
        lost = bad(card["best_cp"], own)
        if not lost or not .7 * loss <= statistics.mean(lost) <= 1.3 * loss:
            continue
        c, got = T.measure(engine, board, m)
        if got:
            return {"san": c["san"], "reply_san": c["reply_san"], "loss_cp": c["loss_cp"], **got}
    return None


def control(engine, board, card):
    """The opponent's best answer to the BETTER move, asked as if it had been the threat."""
    a, b = chess.Move.from_uci(card["better"][0]), chess.Move.from_uci(card["move"])
    at = board.copy(stack=False)
    at.push(a)
    x = None if at.is_game_over() else (O.scores(engine, at, list(at.legal_moves))[1] or [None])[0]
    if x is None or x == card["reply"]:
        return None
    return {"reply": x, **T.judge(engine, board, a, chess.Move.from_uci(x), card["best_cp"], card["loss_cp"])}


def mistake(engine, g):
    for i in W.places(engine, g["moves"]):
        board = chess.Board()
        for uci in g["moves"][:i]:
            board.push_uci(uci)
        board = chess.Board(board.fen())
        if board.legal_moves.count() < 2:
            continue
        move, answer = (chess.Move.from_uci(u) for u in g["moves"][i:i + 2])
        card, got = T.measure(engine, board, move)
        if got is None or max(map(abs, card["best_cp"])) > 400 or -min(card["reply_cp"]) >= 300:
            continue
        found, _ = O.judge(engine, board, card, answer)
        return {**card, "old": got, "words": T.words(card, got), "ply": i, "elo": g["elo"][not board.turn], "found": found,
                "twin": twin(engine, board, card), "control": control(engine, board, card)}
    return None


def is_(card, k):
    return T.told(card, k)


def summary(rows):
    n, pairs = len(rows), [r for r in rows if r["twin"]]
    clear = lambda c: c["status"] in ("STOOD", "NEW", "UNCLEAR")
    asked_control = [r for r in rows if r["control"] and clear(r["old"]) and clear(r["control"])]
    tally = lambda cards: {s: sum(c["status"] == s for c in cards) for s in ("STOOD", "NEW", "TAKEN", "TRADE", "CHECK", "UNCLEAR", "HOLD")}
    x, y = (sum(is_(r[k], "STOOD") for r in asked_control) for k in ("old", "control"))
    extra = difference([(is_(r["old"], "STOOD"), is_(r["control"], "STOOD")) for r in asked_control])
    # STOOD must be said at least twice as often of the punishing reply as of the control reply.
    double = twice([(is_(r["old"], "STOOD"), is_(r["control"], "STOOD")) for r in asked_control])
    out = {"mistakes": n, "status": tally([r["old"] for r in rows]), "signs": {f"{k} {g}": sum(r["old"]["status"] == k and r["old"]["sign"] == g for r in rows) for k in KINDS for g in ("TAKES", "CHECKS", "PREPARES", "OPENED", "UNGUARDED", None) if k == "STOOD" and g in ("TAKES", "CHECKS", "PREPARES", None) or k == "NEW" and g in ("OPENED", "UNGUARDED", None)},
           "twins": len(pairs), "twin_status": tally([r["twin"] for r in pairs]),
           "control": [x, y, len(asked_control)], "control_difference": extra, "control_double": double,
           "specific": "HOLD" if n < LEAST or len(asked_control) < 200 else "SPECIFIC" if double[1] > 0 else "NOT_SPECIFIC" if double[2] < 0 else "UNCLEAR"}
    for k in KINDS:
        hits = [r for r in rows if is_(r["old"], k)]
        share = wilson(len(hits), n) if n else [0, 1]
        yes = [r["second_engine"]["yes"] for r in hits if r.get("second_engine") and r["second_engine"]["asked"]]
        second = wilson(sum(yes), len(yes)) if yes else [0, 1]
        d = difference([(is_(r["old"], k), is_(r["twin"], k)) for r in pairs])
        known = [r for r in hits if r["found"] != "UNCLEAR"]
        out[k] = {"told": len(hits), "share": share, "difference": d, "second": [sum(yes), len(yes), *second],
                  "found": [sum(r["found"] == "PUNISHES" for r in known), len(known)],
                  "elo_below_2200": [sum(r["elo"] < 2200 for r in hits), sum(r["elo"] < 2200 for r in rows)],
                  "use": "HOLD" if n < LEAST else "USEFUL" if share[0] >= .10 else "RARE" if share[1] < .02 else "SOME",
                  "trust": "HOLD" if n < LEAST or len(yes) < 40 else "TRUST" if second[0] >= .70 else "NOT_TRUSTED" if second[1] < .70 else "UNCLEAR",
                  "human": "HOLD" if n < LEAST or len(pairs) < 200 else "MORE" if d[1] > 0 else "LESS" if d[2] < 0 else "SAME" if -.05 < d[1] and d[2] < .05 else "UNCLEAR"}
    return out


def twice(pairs, draws=10000):
    """Mean of x - 2y over pairs of truth values, with a 95% paired bootstrap interval."""
    d, rng = [int(x) - 2 * int(y) for x, y in pairs], random.Random(20261228)
    if not d:
        return None
    means = sorted(sum(rng.choices(d, k=len(d))) / len(d) for _ in range(draws))
    return [sum(d) / len(d), means[int(.025 * draws)], means[int(.975 * draws) - 1]]


def hold(out):
    out["specific"] = "HOLD"
    for k in KINDS:
        out[k].update(use="HOLD", trust="HOLD", human="HOLD")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path, help="ChessNostalgia.com/2007.pgn")
    p.add_argument("--engine", type=Path, required=True)
    p.add_argument("--second", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--development", type=int, default=0, help="another file, first games only, no verdict")
    a = p.parse_args()
    from c3x_explain_two_moves import evaluation_profile
    start, profile = time.time(), evaluation_profile("engine-default", threads=1, hash_mib=64)
    make, other = R.sessions(a.engine, profile), R.sessions(a.second, profile)
    gates = {} if a.development else {"bench16": bench(a.engine) == 2593605, "bench171": bench(a.second) == 2030154}
    print(gates, flush=True)
    pool_games = W.games(a.source, None if a.development else SOURCE)[:a.development or MOST]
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
        """The same sentence about the same reply, asked of the second engine."""
        with other() as (engine, _):
            c, got = T.measure(engine, chess.Board(row["fen"]), chess.Move.from_uci(row["move"]), chess.Move.from_uci(row["reply"]))
        return {"asked": got is not None, "yes": is_(got, row["old"]["status"]), "card": c, "old": got}

    while len(done) < len(pool_games) and sum(bool(d["row"]) for d in done) < WANT and time.time() - start < MINUTES * 60:
        with ThreadPoolExecutor(2) as pool:
            got = list(pool.map(one, list(enumerate(pool_games))[len(done):len(done) + BLOCK]))
        with check.open("a") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in got)
        done += got
        print(len(done), sum(bool(d["row"]) for d in done), round((time.time() - start) / 60, 1), flush=True)
    rows = [d["row"] for d in done if d["row"]]
    ask = [r for k in KINDS for r in [r for r in rows if is_(r["old"], k)][:SECOND]]
    with ThreadPoolExecutor(2) as pool:
        for r, got in zip(ask, pool.map(again, ask)):
            r["second_engine"] = got
    if not a.development:
        with make() as (engine, _):
            fresh = [T.measure(engine, chess.Board(r["fen"]), chess.Move.from_uci(r["move"])) for r in rows[:3]]
        gates["repeat"] = len(fresh) == 3 and all(got == r["old"] and all(c[k] == r[k] for k in c) for (c, got), r in zip(fresh, rows))
    out = {"summary": summary(rows), "gates": gates, "games": len(done), "not_eligible": sum(d["why"] == "NOT_ELIGIBLE" for d in done), "minutes": (time.time() - start) / 60, "rows": rows}
    if not all(gates.values()):
        hold(out["summary"])
    text = json.dumps(out, ensure_ascii=False, indent=1)
    a.out.write_text(text, encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, ensure_ascii=False, indent=1))
    print("sha256", hashlib.sha256(text.encode()).hexdigest())


if __name__ == "__main__":
    main()
