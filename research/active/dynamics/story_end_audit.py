"""Does a scene's closing sentence describe the position it claims to describe?

Preregistered 2026-12-23 (Claude) before any end position was evaluated.
Target: Product. Learner sentence at stake: "...21.Bd7+까지 가면 백이 이기는
국면입니다" (after this line White is winning).

Defect found by reading (raised in the ledger by GPT, confirmed in the source
of main 7d82a29e): c3x_game_story.result_words takes the verdict about the END
of the shown line from the score of the move at its START. The shown line is
cut at a quiet point and may be continued by a second search, so nothing
forces the two to agree. This measures how often they do not.

Units: every scene line that ends without mate, own line and better line, of
games told by the product as of the commit of this file. Games: rozim/ChessData
aaadf90e, PgnMentor files never read by an earlier study: Polugaevsky, Portisch,
Gligoric, Timman, Hort, Ljubojevic, Uhlmann, Andersson. Decisive, standard
start, no errors, 40-90 plies; first 14 in order of SHA-256(SEED | moves).

End verdict: the end position searched to depth 14 with all moves by the same
engine, seen from the player of the scene; stalemate, bare material and a
hundred quiet halfmoves count as 0. Words: winning at +200, losing at -200,
else level, as in the product.
  WRONG_WORDS  the verdict words differ and the scores are >= 100 cp apart (a
               difference of 1 cp across a border is not counted as wrong).
Rule: share of WRONG_WORDS over all lines, 95% interval by game bootstrap.
Low end > .05: MATERIAL; high end < .05: RARE; otherwise UNCLEAR. The sentence
is corrected in every case, because it states something that was not measured;
the share decides only how the published examples are described.
Gates: product capability probe; at least 60 lines, else HOLD; the first ten
end positions evaluated twice give equal scores; judged from the wrong side,
the same comparison must call at least a third of the decided (|cp| >= 200)
lines wrong, else the measure is blind and HOLD.
Scope: one engine; the end verdict is itself a finite search.
"""
import argparse
import hashlib
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "product")]
SEED, GAMES, NEAR, DEPTH = "C3X-story-end-20261223", 14, 100, 14
FILES = ("Polugaevsky", "Portisch", "Gligoric", "Timman", "Hort", "Ljubojevic", "Uhlmann", "Andersson")


def select(folder):
    import chess.pgn
    found = {}
    for name in FILES:
        with (folder / f"{name}.pgn").open(encoding="latin-1") as f:
            while (g := chess.pgn.read_game(f)) is not None:
                moves = " ".join(m.uci() for m in g.mainline_moves())
                if not g.errors and "FEN" not in g.headers and g.headers.get("Result") in ("1-0", "0-1") and 40 <= moves.count(" ") + 1 <= 90:
                    found.setdefault(moves, str(g))
    return [found[m] for m in sorted(found, key=lambda m: hashlib.sha256(f"{SEED}|{m}".encode()).hexdigest())[:GAMES]]


def words(cp):
    return 1 if cp >= 200 else -1 if cp <= -200 else 0


def wrong(said, end):
    return words(said) != words(end) and abs(said - end) >= NEAR


def end_cp(engine, fen, white):
    import chess
    import c3x_move_idea as M
    b = chess.Board(fen)
    if b.is_stalemate() or b.is_insufficient_material() or b.halfmove_clock >= 100:
        return 0
    cp = M.curve(engine, b, list(b.legal_moves), DEPTH)[DEPTH][0]
    return cp if b.turn == white else -cp


def lines(story):
    for s in story["scenes"]:
        for which, cp, out, frames in (("own", s["value_cp"], s["outcome"], s["frames"]), ("other", s["best_cp"], s["other_outcome"], s["other_frames"])):
            if not out["mate_by"] and (which == "own" or s["kind"] == "MISTAKE"):
                yield {"move": s["number"] + s["san"], "kind": s["kind"], "which": which, "said_cp": cp, "white": s["side"] == "백", "end_fen": frames[-1]["fen"]}


def analyze(rows, gates, draws=10000):
    by = {}
    for r in rows:
        by.setdefault(r["game"], []).append(wrong(r["said_cp"], r["end_cp"]))
    groups, rng, means = list(by.values()), random.Random(0), []
    for _ in range(draws):
        part = [x for g in rng.choices(groups, k=len(groups)) for x in g]
        means.append(sum(part) / len(part))
    means.sort()
    low, high = means[int(.025 * draws)], means[int(.975 * draws) - 1]
    decided = [r for r in rows if abs(r["end_cp"]) >= 200]
    flipped = sum(wrong(r["said_cp"], -r["end_cp"]) for r in decided)
    gates = {**gates, "support": {"lines": len(rows), "pass": len(rows) >= 60}, "wrong_side": {"decided": len(decided), "called_wrong": flipped, "pass": bool(decided) and 3 * flipped >= len(decided)}}
    n = sum(map(sum, groups))
    status = "HOLD" if not all(g["pass"] for g in gates.values()) else "MATERIAL" if low > .05 else "RARE" if high < .05 else "UNCLEAR"
    return {"gates": gates, "status": status, "wrong": n, "lines": len(rows), "share": n / len(rows), "low": low, "high": high,
            "by": {f"{k}/{w}": [sum(wrong(r["said_cp"], r["end_cp"]) for r in rows if (r["kind"], r["which"]) == (k, w)), sum((r["kind"], r["which"]) == (k, w) for r in rows)]
                   for k, w in sorted({(r["kind"], r["which"]) for r in rows})}}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", type=Path, help="folder with the PgnMentor files")
    p.add_argument("engine", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--stories", type=Path, required=True, help="new or partly filled folder; one JSON per game")
    a = p.parse_args()
    import c3x_game_story as S
    import c3x_move_idea as M
    from c3x_explain_two_moves import evaluation_profile
    a.stories.mkdir(parents=True, exist_ok=True)
    chosen = select(a.source)

    def one(job):
        i, pgn = job
        path = a.stories / f"{hashlib.sha256(pgn.encode()).hexdigest()[:16]}.json"
        if not path.exists():
            path.write_text(json.dumps({**S.tell_game(a.engine, pgn), "pgn": pgn}), encoding="utf-8")
            print("told", i, flush=True)
        return json.loads(path.read_text(encoding="utf-8"))
    with ThreadPoolExecutor(2) as pool:
        stories = list(pool.map(one, enumerate(chosen)))
    rows = [{"game": i, "title": s["title"], **x} for i, s in enumerate(stories) for x in lines(s)]
    with M.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))() as (engine, _):
        for r in rows:
            r["end_cp"] = end_cp(engine, r["end_fen"], r["white"])
        again = [end_cp(engine, r["end_fen"], r["white"]) for r in rows[:10]]
    gates = {"capability": {"pass": M.capability(a.engine)["pass"]}, "repeat": {"pass": again == [r["end_cp"] for r in rows[:10]]}}
    result = {"schema": "c3x-story-end-audit-v1", **analyze(rows, gates)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": rows}, f, indent=1, ensure_ascii=False)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
