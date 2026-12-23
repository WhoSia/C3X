"""Does the game story stop at the moves a strong annotator criticised?

Preregistered 2026-12-23 (Claude) after reading only the list of games in the
book, before reading any of its notes and before telling any of the games.
Target: Human transfer. Learner sentence at stake: the choice of scenes itself.
Until now nobody but the author of the code has judged it.

Source: J. R. Capablanca, Chess Fundamentals (1921, public domain in the USA),
Project Gutenberg 33870, the fourteen illustrative games of Part II. Scores
come from rozim/ChessData aaadf90e by players and year, not from the book.

Notes. The text is read twice by a language model with these two questions,
once per section of the page:
  Q1 "For each game list every note on a move: game number, move number,
     colour, the move in the book's notation, whether the note criticises it,
     approves it or neither, a better move if the note names one, and the
     reason in at most 12 words of your own."
  Q2 "List every move in the illustrative games that the author calls bad,
     weak, an error, a mistake, not best, or for which he names a better move:
     game number, move number, colour, move, better move, no quotations."
CRITICISED: in both answers (Q1 as criticised or with a better move), and the
move given is the one played at that number in the score. Everything else is
dropped and counted. Better moves count only if legal there. No text of the
book is stored, only these labels.

Story: product tell_game, seven scenes, engine of build_castling_engine.py.
  R  recall = criticised moves that are scenes, minus the chance level: the
     mean over games' criticised moves of scenes of that colour / moves of that
     colour. 95% interval, bootstrap of games. Low end > 0: ABOVE_CHANCE; high
     end < .10: NO_BETTER; else INCONCLUSIVE.
  L  the same recall minus that of a plain list: the seven moves of the game
     with the largest loss at depth 14. Low end > 0 STORY_ADDS; high end < 0
     STORY_LOSES; else NO_DIFFERENCE_SHOWN.
  Fewer than 25 criticised moves or 10 games with one: HOLD for both.
Reported without a rule: what the engine says of criticised moves (kind and
loss at depth 14); how often the better move named in the book is within 30 cp
of the engine's best; scenes on moves the book does not mention.
Negative control: the same score with criticised moves of each game shifted by
three moves (six plies, same colour); it must not be ABOVE_CHANCE, else HOLD.

Scope: one annotator, who won or drew most of these games and wrote for
learners; he criticises plans that cost no centipawns. Disagreement is not an
error of either side. No claim about learning.
"""
import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "product")]
SCENES, NEAR, SHIFT = 7, 30, 6


def ply_of(number, white):
    return 2 * (number - 1) + (0 if white else 1)


def agreed(first, second, games):
    """Criticised plies per game named by both readings and really played.

    first, second: [{game, number, white, uci, better}] with moves already
    turned into UCI by the caller; games: {game: [uci]}.
    """
    key = lambda n: (n["game"], ply_of(n["number"], n["white"]), n["uci"])
    other = {key(n): n for n in second}
    kept, dropped = {}, 0
    for n in first:
        g, ply, uci = key(n)
        if key(n) in other and g in games and 0 <= ply < len(games[g]) and games[g][ply] == uci:
            kept.setdefault(g, {})[ply] = n.get("better") or other[key(n)].get("better")
        else:
            dropped += 1
    return kept, dropped + len({key(n) for n in second} - {key(n) for n in first})


def by_game(marked, chosen, lengths):
    """{game: [(hit, chance)]} for criticised plies; chance within one colour."""
    out = {}
    for g, plies in marked.items():
        n = lengths[g]
        for p in plies:
            same = [q for q in range(n) if q % 2 == p % 2]
            out.setdefault(g, []).append((int(p in chosen[g]), sum(q in chosen[g] for q in same) / len(same)))
    return out


def interval(groups, draws=10000):
    """Mean over notes with whole games resampled."""
    groups, rng = [g for g in groups if g], random.Random(0)
    mean = lambda gs: sum(map(sum, gs)) / sum(map(len, gs))
    boot = sorted(mean(rng.choices(groups, k=len(groups))) for _ in range(draws))
    return {"mean": mean(groups), "low": boot[int(.025 * draws)], "high": boot[int(.975 * draws) - 1]}


def analyze(marked, scenes, plain, lengths, draws=10000):
    n, support = sum(map(len, marked.values())), sum(map(len, marked.values())) >= 25 and len(marked) >= 10
    if not n:
        return {"R": {"status": "HOLD"}, "L": {"status": "HOLD"}, "criticised": 0}
    story, listed = by_game(marked, scenes, lengths), by_game(marked, plain, lengths)
    over = lambda x: [[h - c for h, c in x[g]] for g in x]
    r = interval(over(story), draws)
    moved = {g: [p + SHIFT for p in ps if p + SHIFT < lengths[g]] for g, ps in marked.items()}
    control = interval(over(by_game({g: p for g, p in moved.items() if p}, scenes, lengths)), draws)
    valid = support and control["low"] <= 0
    r["status"] = "HOLD" if not valid else "ABOVE_CHANCE" if r["low"] > 0 else "NO_BETTER" if r["high"] < .1 else "INCONCLUSIVE"
    l = interval([[a[0] - b[0] for a, b in zip(story[g], listed[g])] for g in story], draws)
    l["status"] = "HOLD" if not valid else "STORY_ADDS" if l["low"] > 0 else "STORY_LOSES" if l["high"] < 0 else "NO_DIFFERENCE_SHOWN"
    hits = lambda x: sum(h for v in x.values() for h, _ in v)
    return {"criticised": n, "games": len(marked), "hits": {"story": hits(story), "plain_list": hits(listed), "chance": sum(c for v in story.values() for _, c in v)}, "R": r, "L": l, "shifted_control": control}


def plain_list(rows, k=SCENES):
    real = [r for r in rows if "value_cp" in r and r["loss_cp"] > 0]
    return {r["index"] for r in sorted(real, key=lambda r: -r["loss_cp"])[:k]}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("games", type=Path, help="JSON {game: PGN}")
    p.add_argument("notes", type=Path, help="JSON {Q1: [...], Q2: [...]}")
    p.add_argument("engine", type=Path)
    p.add_argument("--stories", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    import io
    from concurrent.futures import ThreadPoolExecutor
    import chess
    import chess.pgn
    import c3x_game_story as S
    import c3x_move_idea as M
    from c3x_explain_two_moves import evaluation_profile
    pgns, notes = json.loads(a.games.read_text()), json.loads(a.notes.read_text())
    moves = {g: [m.uci() for m in chess.pgn.read_game(io.StringIO(t)).mainline_moves()] for g, t in pgns.items()}
    a.stories.mkdir(parents=True, exist_ok=True)

    def tell(g):
        path = a.stories / f"game{g}.json"
        if not path.exists():
            path.write_text(json.dumps(S.tell_game(a.engine, pgns[g], SCENES)), encoding="utf-8")
            print("told", g, flush=True)
        return json.loads(path.read_text(encoding="utf-8"))
    with ThreadPoolExecutor(2) as pool:
        stories = dict(zip(pgns, pool.map(tell, pgns)))
    marked, dropped = agreed(notes["Q1"], notes["Q2"], moves)
    # A scene is found by the position it starts from.
    scenes = {g: {next(r["index"] for r in s["moves"] if r["fen"] == x["fen"]) for x in s["scenes"]} for g, s in stories.items()}
    # Losses at depth 14 come from a fresh reading: tell_game may replace them.
    make = M.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))

    def fresh(g):
        b, rows = chess.Board(), []
        for i, u in enumerate(moves[g]):
            m = chess.Move.from_uci(u)
            if b.legal_moves.count() > 1:
                with make() as (engine, _):
                    own, other = M.curve(engine, b, [m]), M.curve(engine, b, M.rivals(b, m))
                gap = M.gaps(own, other)
                prof = M.profile(gap, own[14][0], other[14][0])
                if prof["kind"] != "HOLD":
                    rows.append({"index": i, "value_cp": own[14][0], "best_other_cp": other[14][0], "kind": prof["kind"], "loss_cp": prof["loss_cp"]})
            b.push(m)
        return rows
    with ThreadPoolExecutor(2) as pool:
        rows = dict(zip(pgns, pool.map(fresh, pgns)))
    result = analyze(marked, scenes, {g: plain_list(r) for g, r in rows.items()}, {g: len(m) for g, m in moves.items()})
    better, detail = [], []
    with make() as (engine, _):
        for g, plies in marked.items():
            for ply, named in plies.items():
                row = next((r for r in rows[g] if r["index"] == ply), None)
                b = chess.Board()
                for u in moves[g][:ply]:
                    b.push_uci(u)
                x = {"game": g, "ply": ply, "scene": ply in scenes[g], "kind": row and row["kind"], "loss_cp": row and row["loss_cp"], "better": named}
                if named and chess.Move.from_uci(named) in b.legal_moves:
                    top = max(row["value_cp"], row["best_other_cp"]) if row else None
                    x["better_gap_cp"] = None if top is None else top - M.curve(engine, b, [chess.Move.from_uci(named)])[14][0]
                    better.append(x["better_gap_cp"])
                detail.append(x)
    good = [x for x in better if x is not None]
    result.update(schema="c3x-annotator-match-v1", dropped=dropped, better_named=len(good), better_within_30=sum(x <= NEAR for x in good),
                  engine_kinds={k: sum(x["kind"] == k for x in detail) for k in sorted({str(x["kind"]) for x in detail})}, scenes_total=sum(map(len, scenes.values())), notes=detail)
    with a.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
    print(json.dumps({k: v for k, v in result.items() if k != "notes"}, indent=1))


if __name__ == "__main__":
    main()
