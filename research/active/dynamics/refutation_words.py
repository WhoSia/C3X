"""What does the move that refutes a mistake do, when it is no fork, pin or free capture?

Preregistered 2026-12-24 (Claude) before any search on these games. Target:
Chess concepts. Sentence at stake: "22.Qc1 runs into ...Rg5, which threatens
...Rxg2+." Today a story ends at the name: of 28 refutations in Corus 2003, used
for development, c3x_scene_facts had a word for 2 at depth 14. The new module spoke
for 17 of 22 silent ones there at depth 20; no fake passed in 23.

Product code under test: product/c3x_reply_purpose.py. X is the refutation that
c3x_game_story.deepen names for a played mistake at depths 18 to 20.
  THREAT  what X's side plays after a pass, if new and worth 100 cp;
  NEXT    otherwise X's side's next move in the line. Both count only if
          forbidding that move alone gives back half of the loss at 18, 19, 20;
  TAKES   X captures and keeps a pawn or more at the quiet end of the line.

Games: rozim/ChessData aaadf90e, Corus/2004 to 2010 (Wijk aan Zee), read by no
earlier study, order by SHA-256(SEED | moves), both sides, from ply 12. A position
is a candidate if the played move is 70 cp or more behind at depth 10 and the game
is open (best within 400, played below 300). Candidates of a game in order of
hash go through c3x_move_idea.explain and deepen until one is a MISTAKE with a
refutation: one per game. Stop at 120 refutations or 420 games.

Per refutation:
  OLD    c3x_scene_facts.tell has a clause for X;
  NEW    a kind is confirmed (THREAT, NEXT, TAKES);
  FAKE   for every T that was tested, one other legal move of the same position by
         hash is forbidden instead: does any of them pass the same test?
  STRONG the opponent's best answer to the better move, where it can be played in
         T's place and is neither X nor T: does forbidding it pass?
Second engine: Stockfish 17.1, same depths. THREAT and NEXT: where it also finds
50 cp or more of loss at all three depths, does forbidding T give back half?
TAKES: does its own line after X keep a pawn or more?

Rules:
  USEFUL: lower Wilson end of NEW among those without OLD >= .30. MARGINAL: upper
    end < .15. Else SOME.
  TRUST: upper Wilson end of FAKE < .15, and lower Wilson end of the 17.1 share
    >= .60 for THREAT and NEXT together (at least 25 asked). NOT_TRUSTED: lower end of
    FAKE > .15 or upper end of the share < .60. Else UNCLEAR.
  TAKES by the same 17.1 limits, at least 15 asked, else HOLD.
Fewer than 60 refutations: HOLD.
Use fixed in advance: each part that is trusted, and not MARGINAL, is told in
`story` after the refutation. A part that is not stays out. No limit is changed.
Reported without a rule: STRONG against the real T in the same cases; links; how
often OLD fits an average legal reply in the same place (a word that fits any move
says nothing); the first ten texts as they come out.
Gates (else HOLD): bench 2,593,605 and 2,030,154, both engines can forbid moves,
three refutations repeated identically.
Scope: masters, one tournament series, finite searches, no history. "Needed" means
in this engine's search, not in chess.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import chess
import chess.pgn

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "product")]
import c3x_game_story as S
import c3x_move_idea as M
import c3x_reply_purpose as P
import c3x_scene_facts as F

SEED, WANT, MOST = "C3X-refutation-words-20261224", 120, 420
YEARS = range(2004, 2011)
sha = lambda *x: hashlib.sha256("|".join(map(str, x)).encode()).hexdigest()


def games(folder, years=YEARS):
    out = {}
    for y in years:
        with (folder / f"{y}.pgn").open(encoding="latin-1") as f:
            while (g := chess.pgn.read_game(f)) is not None:
                moves = [m.uci() for m in g.mainline_moves()]
                if not g.errors and "FEN" not in g.headers and len(moves) >= 30:
                    out[" ".join(moves)] = (f"{g.headers.get('White')} - {g.headers.get('Black')}, {y}", moves)
    return [out[k] for k in sorted(out, key=lambda k: sha(SEED, k))]


def candidates(make, moves):
    board, out = chess.Board(), []
    with make() as (engine, _):
        for i, uci in enumerate(moves):
            m = chess.Move.from_uci(uci)
            if i >= 12 and board.legal_moves.count() > 1:
                own, best = (M.curve(engine, board, x, 10)[10] for x in ([m], M.rivals(board, m)))
                if own and best and best[0] - own[0] >= 70 and abs(best[0]) < 400 and own[0] < 300:
                    out.append((board.fen(), uci))
            board.push(m)
    return sorted(out, key=lambda x: sha(SEED, *x))


def refutation(make, moves):
    """First candidate that is a mistake with a refutation at depths 18 to 20."""
    mistakes = 0
    for fen, uci in candidates(make, moves):
        r = M.explain(make, fen, uci, traps=False)
        if r["kind"] != "MISTAKE":
            continue
        r = S.deepen(make, chess.Board(fen), r, correct=True)
        if r["kind"] == "MISTAKE" and r.get("late_gap"):
            mistakes += 1
            if r["oversight"]:
                return r, mistakes
    return None, mistakes


def place(r):
    """(board before X, X)."""
    at = S.play(chess.Board(r["fen"]), r["deep_line"][:r["oversight"]["ply"]])
    return at, chess.Move.from_uci(r["oversight"]["uci"])


def tactic(at, x):
    return F.tell(at, x, F.motifs(at, x))


def ask(make, r):
    board, move, k = chess.Board(r["fen"]), chess.Move.from_uci(r["move"]), r["oversight"]["ply"]
    at, x = place(r)
    test = lambda codes: P.restored(make, board, move, codes, r["late_gap"], S.LATE)
    p = P.purpose(make, board, move, r["deep_line"], k, r["late_gap"], S.LATE)
    own = set(M.option_moves(at, x))
    fake = []
    for t in p["tried"]:
        on = where(at, x, r["deep_line"][k:], t["kind"])
        free = [m for m in on.legal_moves if not set(M.option_moves(on, m)) & (own | set(t["codes"]))]
        if free:
            m = min(free, key=lambda m: sha(SEED, r["fen"], on.fen(), m.uci()))
            fake.append({"uci": m.uci(), **test(M.option_moves(on, m))})
    strong = None
    if p["kind"] in ("THREAT", "NEXT"):
        on, better = chess.Board(p["fen"]), S.play(board, [r["best_other"]])
        if any(better.legal_moves):
            with make() as (engine, _):
                m = chess.Move.from_uci(M.curve(engine, better, list(better.legal_moves))[M.DEPTH][1][0])
            codes = M.option_moves(better, m)
            if m in on.legal_moves and on.piece_at(m.from_square) == better.piece_at(m.from_square) and not set(codes) & (own | set(p["codes"])):
                strong = {"uci": m.uci(), **test(codes)}
    said = [tactic(at, m) is not None for m in at.legal_moves]
    return {"old": tactic(at, x), "purpose": p, "text": P.words(p, at, x), "fake": fake, "strong": strong, "old_base": sum(said) / len(said)}


def where(at, x, line, kind):
    return P.passed(P.after(at, x)) if kind == "THREAT" else P.after(at, x, chess.Move.from_uci(line[1]))


def second(make, r):
    p, k = r["ask"]["purpose"], r["oversight"]["ply"]
    board, move = chess.Board(r["fen"]), chess.Move.from_uci(r["move"])
    if p["kind"] == "TAKES":
        at, x = place(r)
        with make() as (engine, _):
            got = M.curve(engine, at, [x], S.LATE_DEPTH)[S.LATE_DEPTH]
        return {"asked": got is not None, "yes": bool(got and P.keeps(at, x, got[1]))}
    if p["kind"] is None:
        return None
    with make() as (engine, _):
        gap = M.gaps(*(M.curve(engine, board, m, S.LATE_DEPTH) for m in ([move], M.rivals(board, move))))
    if any(gap[d] is None or gap[d] > -M.STEP for d in S.LATE):
        return {"asked": False, "yes": False}
    return {"asked": True, **P.restored(make, board, move, p["codes"], gap, S.LATE)}


def wilson(k, n, z=1.959964):
    if not n:
        return [0.0, 1.0]
    p, d = k / n, 1 + z * z / n
    m, w = p + z * z / (2 * n), z * ((p * (1 - p) + z * z / (4 * n)) / n) ** .5
    return [(m - w) / d, (m + w) / d]


def trust(fake, k, n, least):
    also = wilson(k, n)
    if n < least:
        return "HOLD"
    if fake[0] > .15 or also[1] < .60:
        return "NOT_TRUSTED"
    return "TRUST" if fake[1] < .15 and also[0] >= .60 else "UNCLEAR"


def summary(rows):
    n = len(rows)
    silent = [r for r in rows if not r["ask"]["old"]]
    new = [r for r in silent if r["ask"]["purpose"]["kind"]]
    tested = [r for r in rows if r["ask"]["fake"]]
    fakes = sum(any(f["yes"] for f in r["ask"]["fake"]) for r in tested)
    count = {}
    for r in rows:
        count[str(r["ask"]["purpose"]["kind"])] = count.get(str(r["ask"]["purpose"]["kind"]), 0) + 1
    out = {"refutations": n, "old": n - len(silent), "old_base": sum(r["ask"]["old_base"] for r in rows) / max(n, 1), "silent": len(silent), "new_among_silent": len(new),
           "new_share": wilson(len(new), len(silent)), "kinds": count, "fake": [fakes, len(tested), *wilson(fakes, len(tested))]}
    strong = [r["ask"]["strong"]["yes"] for r in rows if r["ask"]["strong"]]
    out["strong"] = [sum(strong), len(strong)]
    ask_ = lambda kinds: [r["second"] for r in rows if r["ask"]["purpose"]["kind"] in kinds and (r.get("second") or {}).get("asked")]
    a, b = ask_(("THREAT", "NEXT")), ask_(("TAKES",))
    out["second"] = {"moves": [sum(x["yes"] for x in a), len(a), *wilson(sum(x["yes"] for x in a), len(a))], "takes": [sum(x["yes"] for x in b), len(b), *wilson(sum(x["yes"] for x in b), len(b))]}
    if n < 60:
        return {**out, "use": "HOLD", "trust": "HOLD", "trust_takes": "HOLD"}
    out["use"] = "USEFUL" if out["new_share"][0] >= .30 else "MARGINAL" if out["new_share"][1] < .15 else "SOME"
    out["trust"] = trust(out["fake"][2:], *out["second"]["moves"][:2], 25)
    out["trust_takes"] = trust([0, 0], *out["second"]["takes"][:2], 15)
    return out


def bench(path):
    text = subprocess.run([str(path), "bench"], capture_output=True, text=True).stderr
    return int(re.search(r"Nodes searched\s*:\s*(\d+)", text).group(1))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path, help="folder Corus of ChessData")
    p.add_argument("--engine", type=Path, default=os.environ.get("C3X_CASTLING_ENGINE"))
    p.add_argument("--second", type=Path, help="patched Stockfish 17.1")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--development", type=int, default=0, help="games of 2003, no verdict")
    a = p.parse_args()
    from c3x_explain_two_moves import evaluation_profile
    import c3x_reason_check as R
    start, profile = time.time(), evaluation_profile("engine-default", threads=1, hash_mib=64)
    make = R.sessions(a.engine, profile)
    other = R.sessions(a.second, profile) if a.second else None
    gates = {}
    if not a.development:
        gates = {"bench16": bench(a.engine) == 2593605, "bench171": bench(a.second) == 2030154, "can_forbid": R.capability(a.engine)["pass"] and R.capability(a.second)["pass"]}
    pool_games = games(a.source, range(2003, 2004))[:a.development] if a.development else games(a.source)[:MOST]
    check = a.out.with_suffix(".jsonl")
    done = [json.loads(x) for x in check.read_text().splitlines()] if check.exists() else []

    def one(job):
        i, (name, moves) = job
        r, mistakes = refutation(make, moves)
        if r is None:
            return {"i": i, "game": name, "mistakes": mistakes}
        r = {**r, "late_gap": {int(d): v for d, v in r["late_gap"].items()}}
        r["ask"] = ask(make, r)
        r["second"] = second(other, r) if other else None
        return {"i": i, "game": name, "mistakes": mistakes, **r}

    # Whole blocks, so that the stop does not depend on which game is quick.
    while len(done) < len(pool_games) and sum("ask" in r for r in done) < WANT:
        block = list(enumerate(pool_games))[len(done):len(done) + 20]
        with ThreadPoolExecutor(2) as pool:
            got = list(pool.map(one, block))
        with check.open("a") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in got)
        done += got
        s = summary([r for r in done if "ask" in r])
        print(len(done), round((time.time() - start) / 60, 1), {k: s[k] for k in ("refutations", "old", "silent", "new_among_silent", "kinds")}, flush=True)
    rows = [r for r in done if "ask" in r][:WANT]
    if not a.development:
        plain = lambda x: json.loads(json.dumps(x, ensure_ascii=False))
        gates["repeat"] = all(plain(ask(make, {**r, "late_gap": {int(d): v for d, v in r["late_gap"].items()}})) == plain(r["ask"]) for r in rows[:3])
    out = {"summary": summary(rows), "gates": gates, "games": len(done), "mistakes": sum(r["mistakes"] for r in done), "minutes": (time.time() - start) / 60, "rows": rows}
    if not all(gates.values()):
        out["summary"].update(use="HOLD", trust="HOLD", trust_takes="HOLD")
    text = json.dumps(out, ensure_ascii=False, indent=1)
    a.out.write_text(text, encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, ensure_ascii=False, indent=1))
    print("sha256", hashlib.sha256(text.encode()).hexdigest())


if __name__ == "__main__":
    main()
