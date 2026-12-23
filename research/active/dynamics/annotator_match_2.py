"""Does the corrected choice of scenes agree better with a second annotator?

Preregistered 2026-12-23 (Claude) after reading only the list of games in the
book, before reading any note in it and before running the engine on them.
Target: Product. Learner sentence at stake: which moves of a game are worth
stopping at.

The first comparison (annotator_match.py, Capablanca) was lost: of 56 moves he
criticised the story showed 1, a plain list of the largest losses 16. Cause:
54 of 69 scenes were sound moves that looked bad at a low depth. The choice
was changed (c3x_game_story.ranking): errors first, inaccuracies included, at
most two good moves and only with a price or a point, no filling. Capablanca's
games are exposed by that and count for nothing here.

Source: Edward Lasker, Chess Strategy (2nd ed. 1915, public domain in the USA),
Project Gutenberg 5614, the 48 games of Part II, notes by the author. Scores
from rozim/ChessData aaadf90e (PgnMentor tournament files dated 1889 to 1914
and the files of the named players), by both names and a year within one of the
book's; exactly one distinct score, else the game is
left out. The first 16 games in order of SHA-256(SEED | number).

Notes: two readings with the questions Q1 and Q2 of annotator_match.py; the
same rules for agreement, for the move really played and for better moves.

Compared on the same reading of each game (rows of c3x_move_idea.explain):
  NEW    scenes of c3x_game_story.choose, at most seven
  OLD    the seven moves with the largest weight of the rule before today
  PLAIN  the seven largest losses at depth 14
  R  recall of NEW minus chance (annotator_match.analyze, same control and
     labels): ABOVE_CHANCE, NO_BETTER or INCONCLUSIVE
  N  recall of NEW minus OLD per note, game bootstrap: low end > 0 IMPROVED,
     high end < 0 WORSE, else NO_CHANGE_SHOWN
  L  NEW minus PLAIN: STORY_ADDS, STORY_LOSES or NO_DIFFERENCE_SHOWN
Support as before: 25 criticised moves in 10 games, else HOLD.
Also reported: precision, the share of NEW error scenes that he criticises,
beside that of PLAIN; the engine's view of the criticised moves.
Use fixed in advance: IMPROVED keeps the new choice; WORSE takes it back. If L
is STORY_LOSES again, the scenes should be the plain list and nothing cleverer.
Scope: one more annotator of the same period and school. He may criticise what
an engine does not mind. No claim about learning.
"""
import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import annotator_match as A

SEED, GAMES = "C3X-annotator-2-20261223", 16


def order(numbers):
    return sorted(numbers, key=lambda n: hashlib.sha256(f"{SEED}|{n}".encode()).hexdigest())


def old_choice(rows, boards, k=A.SCENES):
    """The rule of main 1775aab6, copied, without its later rereading."""
    import chess
    import c3x_game_story as S

    def weight(r):
        if r["kind"] == "MISTAKE":
            return min(r["loss_cp"], 500) + 400 * S.changes(r) + 150 * bool(r.get("oversight")) + 100 * bool(r["pull_until"])
        if r["kind"] != "SOUND":
            return 0
        g = S.gift(boards[r["index"]], chess.Move.from_uci(r["move"]), r["deep_line"], r["other_line"])
        return (250 + 60 * g["points"] if g else 0) + (40 * r["hidden_until"] + 100 * bool(r.get("point")) if r.get("hidden_until") else 0)
    rated = sorted(((weight(r), r["index"]) for r in rows if "value_cp" in r), key=lambda x: -x[0])
    return {i for w, i in rated[:k] if w > 0}


def compare(marked, new, old, plain, errors, lengths, draws=10000):
    out = A.analyze(marked, new, plain, lengths, draws)
    if not marked:
        return {**out, "N": {"status": "HOLD"}}
    n = A.interval([[int(p in new[g]) - int(p in old[g]) for p in marked[g]] for g in marked], draws)
    n["status"] = "HOLD" if out["R"]["status"] == "HOLD" else "IMPROVED" if n["low"] > 0 else "WORSE" if n["high"] < 0 else "NO_CHANGE_SHOWN"
    out["hits"]["old"] = sum(p in old[g] for g in marked for p in marked[g])
    hit = lambda chosen: [sum(p in marked.get(g, {}) for g in chosen for p in chosen[g]), sum(map(len, chosen.values()))]
    return {**out, "N": n, "precision": {"new_errors": hit(errors), "plain": hit(plain), "old": hit(old)}}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("games", type=Path, help="JSON {number: PGN}, all games of the book with one score")
    p.add_argument("notes", type=Path, help="JSON {Q1: [...], Q2: [...]}")
    p.add_argument("engine", type=Path)
    p.add_argument("--stories", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    import io
    import chess
    import chess.pgn
    import c3x_game_story as S
    import c3x_move_idea as M
    from c3x_explain_two_moves import evaluation_profile
    pgns, notes = json.loads(a.games.read_text()), json.loads(a.notes.read_text())
    chosen = order(pgns)[:GAMES]
    moves = {g: list(chess.pgn.read_game(io.StringIO(pgns[g])).mainline_moves()) for g in chosen}
    if not M.capability(a.engine)["pass"]:
        raise ValueError("ENGINE_GATE")
    make = M.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))
    a.stories.mkdir(parents=True, exist_ok=True)

    def one(g):
        path = a.stories / f"game{g}.json"
        if not path.exists():
            rows, boards = S.read_moves(make, moves[g], chess.Board())
            first = json.loads(json.dumps(rows))
            old = old_choice(first, boards)
            scenes = S.choose(make, rows, boards, [m.uci() for m in moves[g]], A.SCENES)
            index = {r["fen"]: r["index"] for r in rows}
            path.write_text(json.dumps({"rows": first, "old": sorted(old), "scenes": [{"index": index[s["fen"]], "kind": s["kind"], "loss_cp": s["loss_cp"]} for s in scenes]}), encoding="utf-8")
            print("told", g, flush=True)
        return json.loads(path.read_text(encoding="utf-8"))
    with ThreadPoolExecutor(2) as pool:
        told = dict(zip(chosen, pool.map(one, chosen)))
    keep = lambda q: [n for n in notes[q] if n["game"] in chosen]
    marked, dropped = A.agreed(keep("Q1"), keep("Q2"), {g: [m.uci() for m in ms] for g, ms in moves.items()})
    result = compare(marked, {g: {s["index"] for s in t["scenes"]} for g, t in told.items()}, {g: set(t["old"]) for g, t in told.items()},
                     {g: A.plain_list(t["rows"]) for g, t in told.items()}, {g: {s["index"] for s in t["scenes"] if s["kind"] in S.ERRORS} for g, t in told.items()}, {g: len(m) for g, m in moves.items()})
    kinds = [next((r["kind"] for r in told[g]["rows"] if r["index"] == q), None) for g, ps in marked.items() for q in ps]
    result.update(schema="c3x-annotator-match-v2", games_read=chosen, dropped=dropped, engine_kinds={k: kinds.count(k) for k in sorted(set(map(str, kinds)))}, marked={g: sorted(v) for g, v in marked.items()})
    with a.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
