"""Do the ideas C3X reads into human mistakes belong to human moves?

Preregistered 2026-12-23 (Claude) before any search on the selected positions.
Five famous games were read while building the module and are excluded by their
players and year (list EXPOSED).

Target: Human transfer. Learner sentence: "They played ...b5 to win the bishop;
down to depth 8 it looks best, but it overlooks Nxb5."

Background. Errors tend to look good at low depth: Biswas & Regan (2015) on
1.08 million modern moves. Attraction as such is therefore a replication, here
on masters and their opponents from 1840 to 1972. New is whether a named aim
and a named overlooked reply, each checked by forbidding the move, are more
than decoration that any bad move would get.

Data (frozen): rozim/ChessData at aaadf90e (mirror of pgnmentor.com), files of
Morphy, Anderssen, Capablanca, Alekhine, Tal, Fischer and the world
championships 1886-1972; standard starts, >= 40 plies, year 1840-1972, distinct
move text, in order of SHA-256(SEED | moves). One position per game, before
ply 12 + h mod (plies - 12), at least five legal moves. The played move is used
if product/c3x_move_idea.py calls it a MISTAKE (>= 80 cp worse than the best
alternative at depths 12, 13 and 14, not still winning by 300, not already
lost by 300). First 150 mistakes. Games are read in blocks of 100 until then;
at most 3000.

Control: a legal move of the same position that was not played and is an
equally bad MISTAKE: loss within 30% of the played one. Moves are tried in hash
order, at most 15; mistakes without a control are kept for E and dropped from
A, I and O. Both moves get identical treatment.

  PULL      best at two consecutive depths within 2-10
  THREAT    a new follow-up worth 100 cp if the opponent passes, gone without it
  OVERSIGHT an opposing move, absent from the shallow line, whose absence
            restores half of the loss
  STORY     (PULL or THREAT) and OVERSIGHT

Gates (failure -> HOLD): G1 bench 2,593,605; G2 capability probe; G3 first ten
positions repeated identically; G4 placebo: the rule for OVERSIGHT applied to
the unblocked position at halfmove clocks +1, +2, +3 fires in <= 5%.

Paired differences played minus control, 95% interval, 10,000 bootstrap draws
over positions; at least 60 pairs, else HOLD.
  A  PULL. Low end > 0: HUMAN_PULL; high end < .05: NO_PULL; else INCONCLUSIVE.
  I  THREAT, same labels HUMAN_AIM / NO_AIM.
  O  STORY, same labels HUMAN_STORY / NO_STORY.
  E  share of all mistakes with a STORY. Low end >= .5 BROAD; high end < .25
     NARROW; else PARTIAL.
If I is not HUMAN_AIM, "aim" may not be offered as what the player wanted, only
as what the move threatens. If O is not HUMAN_STORY the "may have overlooked"
sentence is withdrawn.
Reported: rates of each part; share with neither pull nor threat; "hidden"
good moves and their POINT among all positions read; loss sizes; mistakes by
year before / from 1900.

Second study (added 2026-12-23 after the first, before any search on its
positions). The first gave HUMAN_PULL, HUMAN_AIM (narrowly), HUMAN_STORY and
PARTIAL, with neither pull nor aim for 58% of the mistakes. --study 2 repeats it
with TRAP in the module, on other files (FILES2, games of the first pool
excluded by move text) and its own seed. Everything else is unchanged. STORY
keeps its first definition, so O is a replication. New:
  T  TRAP, played minus control: low end > 0 HUMAN_TRAP; high end < .05
     NO_TRAP; else INCONCLUSIVE.
  M  any motive (PULL, THREAT or TRAP), played minus control: HUMAN_MOTIVE,
     NO_MOTIVE_LINK or INCONCLUSIVE by the same limits.
If T is not HUMAN_TRAP, the sentence "may have hoped the opponent would miss
it" is withdrawn; the bait may still be described as a fact about the position.
Reported: motives found by TRAP alone; TRAP among sound moves of the first 300
positions, as a base rate.

Scope: positions without history, one engine. It tests whether the comment
fits played moves better than equally bad unplayed ones, not what anyone
thought. Both could share a cause, e.g. captures and checks attract people and
shallow searches alike; the shares of captures and checks are reported.
"""
import argparse
import hashlib
import json
import random
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "product"), str(ROOT / "research/active/rule_state")]
import c3x_move_idea as M
from c3x_castling_claim import world

SEED, MISTAKES, BLOCK, MOST, TRIES = "C3X-human-ideas-20261223", 150, 100, 3000, 15
SOURCE = "aaadf90e11862bc6f207fed407a70e7017df26bd"
FILES = ("Morphy", "Anderssen", "Capablanca", "Alekhine", "Tal", "Fischer")
EXPOSED = {("Isouard", "1858"), ("Kieseritzky", "1851"), ("Dufresne", "1852"), ("Chigorin", "1892"), ("Spassky", "1972")}
SEED2 = "C3X-human-ideas-2-20261223"
FILES2 = ("Steinitz", "Zukertort", "Blackburne", "Chigorin", "Pillsbury", "Janowski", "Marshall", "Spielmann", "Tarrasch", "Lasker", "Nimzowitsch", "Reti",
          "Rubinstein", "Tartakower", "Keres", "Bronstein", "Spassky", "Stein")
sha = lambda *x: hashlib.sha256("|".join(map(str, x)).encode()).hexdigest()


def games(folder, files=FILES, championships=True):
    """{move text: (year, moves)} of eligible games, duplicates merged."""
    import chess.pgn
    out = {}
    for path in sorted(folder.glob("*.pgn")):
        year = re.fullmatch(r"WorldChamp(\d{4})[ab]?", path.stem)
        if path.stem not in files and not (championships and year and int(year[1]) <= 1972):
            continue
        with path.open(encoding="latin-1") as f:
            while (g := chess.pgn.read_game(f)) is not None:
                y = g.headers.get("Date", "")[:4]
                names = g.headers.get("White", "") + g.headers.get("Black", "")
                if g.errors or "FEN" in g.headers or not y.isdigit() or not 1840 <= int(y) <= 1972 or any(n in names and y == e for n, e in EXPOSED):
                    continue
                moves = [m.uci() for m in g.mainline_moves()]
                if len(moves) >= 40:
                    out.setdefault(" ".join(moves), (int(y), moves))
    return out


def position(text, year, moves, seed=SEED):
    import chess
    key = sha(seed, text)
    ply = 12 + int(key, 16) % (len(moves) - 12)
    board = chess.Board()
    for m in moves[:ply]:
        board.push_uci(m)
    return {"case": key, "year": year, "fen": board.fen(), "played": moves[ply]} if board.legal_moves.count() >= 5 else None


def parts(r):
    p, t, o = r["pull_until"] is not None, r["threat"] is not None, r["oversight"] is not None
    s = r.get("trap") is not None
    return {"PULL": p, "THREAT": t, "OVERSIGHT": o, "STORY": (p or t) and o, "TRAP": s, "MOTIVE": p or t or s}


def nature(fen, uci):
    import chess
    b, m = chess.Board(fen), chess.Move.from_uci(uci)
    return "capture" if b.is_capture(m) else "check" if b.gives_check(m) else "quiet"


def measure(make, root):
    """Explain the played move; for a mistake also placebo and control."""
    import chess
    r = M.explain(make, root["fen"], root["played"], root.get("base", False))
    out = {**root, "result": r}
    if r["kind"] != "MISTAKE":
        return out
    board, move = chess.Board(root["fen"]), chess.Move.from_uci(root["played"])
    out["placebo"] = []
    with make() as (engine, _):
        for c in (1, 2, 3):
            b = chess.Board(world(root["fen"], root["fen"].split()[2], c))
            out["placebo"].append(M.restored(r["gap_cp"], M.gaps(M.curve(engine, b, [move]), M.curve(engine, b, M.rivals(b, move)))))
        others = sorted(M.rivals(board, move), key=lambda m: sha(root["case"], m.uci()))[:TRIES]
        control = None
        for m in others:
            own, other = M.curve(engine, board, [m]), M.curve(engine, board, M.rivals(board, m))
            p = M.profile(M.gaps(own, other), own[M.DEPTH][0] if own[M.DEPTH] else 0, other[M.DEPTH][0] if other[M.DEPTH] else 0)
            if p["kind"] == "MISTAKE" and abs(p["loss_cp"] - r["loss_cp"]) <= .3 * r["loss_cp"]:
                control = m
                break
    out["control"] = M.explain(make, root["fen"], control.uci()) if control else None
    return out


def interval(values, draws=10000):
    rng = random.Random(0)
    means = sorted(sum(rng.choices(values, k=len(values))) / len(values) for _ in range(draws)) if values else [None] * draws
    return {"mean": sum(values) / len(values) if values else None, "low": means[int(.025 * draws)], "high": means[int(.975 * draws) - 1], "n": len(values)}


def analyze(rows, gates, draws=10000):
    wrong = [r for r in rows if r["result"]["kind"] == "MISTAKE"][:MISTAKES]
    pairs = [r for r in wrong if r["control"]]
    fakes = [x for r in wrong for x in r["placebo"]]
    gates = {**gates, "G4": {"fired": sum(fakes), "placebos": len(fakes), "pass": len(fakes) > 0 and sum(fakes) <= .05 * len(fakes)}}
    ok = all(g["pass"] for g in gates.values())
    out = {}
    for name, part, label in (("A", "PULL", "PULL"), ("I", "THREAT", "AIM"), ("O", "STORY", "STORY")):
        e = interval([parts(r["result"])[part] - parts(r["control"])[part] for r in pairs], draws)
        e["status"] = "HOLD" if not ok or len(pairs) < 60 else f"HUMAN_{label}" if e["low"] > 0 else f"NO_{label}" if e["high"] < .05 else "INCONCLUSIVE"
        out[name] = e
    if any("trap" in r["result"] for r in wrong):
        for name, part, yes, no in (("T", "TRAP", "HUMAN_TRAP", "NO_TRAP"), ("M", "MOTIVE", "HUMAN_MOTIVE", "NO_MOTIVE_LINK")):
            e = interval([parts(r["result"])[part] - parts(r["control"])[part] for r in pairs], draws)
            e["status"] = "HOLD" if not ok or len(pairs) < 60 else yes if e["low"] > 0 else no if e["high"] < .05 else "INCONCLUSIVE"
            out[name] = e
    e = interval([int(parts(r["result"])["STORY"]) for r in wrong], draws)
    e["status"] = "HOLD" if not ok or len(wrong) < 60 else "BROAD" if e["low"] >= .5 else "NARROW" if e["high"] < .25 else "PARTIAL"
    out["E"] = e
    rate = lambda rs: {k: sum(parts(r)[k] for r in rs) for k in ("PULL", "THREAT", "TRAP", "OVERSIGHT", "STORY", "MOTIVE")} | {
        "TRAP_ONLY": sum(parts(r)["TRAP"] and not parts(r)["PULL"] and not parts(r)["THREAT"] for r in rs), "n": len(rs)}
    kinds = [r["result"]["kind"] for r in rows]
    hidden = [r["result"] for r in rows if r["result"].get("hidden_until")]
    count = lambda rs: {k: sum(nature(r["fen"], r["move"]) == k for r in rs) for k in ("capture", "check", "quiet")}
    sound = [r["result"] for r in rows[:300] if r["result"]["kind"] == "SOUND"]
    return {"sound_moves_with_trap": [sum(r.get("trap") is not None for r in sound), len(sound)], "gates": gates, "verdicts": out, "read": len(rows), "kinds": {k: kinds.count(k) for k in sorted(set(kinds))},
            "mistakes": rate([r["result"] for r in wrong]), "paired_played": rate([r["result"] for r in pairs]), "paired_control": rate([r["control"] for r in pairs]),
            "nature": {"played": count([r["result"] for r in pairs]), "control": count([r["control"] for r in pairs])},
            "by_period": {n: rate([r["result"] for r in wrong if (r["year"] < 1900) == early]) for n, early in (("before 1900", True), ("from 1900", False))},
            "hidden_good_moves": {"n": len(hidden), "with_point": sum(r["point"] is not None for r in hidden)},
            "median_loss_cp": sorted(r["result"]["loss_cp"] for r in wrong)[len(wrong) // 2] if wrong else None}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", type=Path, help="checkout of rozim/ChessData")
    p.add_argument("engine", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--checkpoint", type=Path, required=True)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--study", type=int, choices=(1, 2), default=1)
    a = p.parse_args()
    from c3x_explain_two_moves import evaluation_profile
    from castling_claim_fresh import resume
    if subprocess.run(["git", "-C", str(a.source), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() != SOURCE:
        raise ValueError("SOURCE_COMMIT")
    nodes = int(re.search(r"Nodes searched\s*:\s*(\d+)", subprocess.run([str(a.engine), "bench"], capture_output=True, text=True).stderr).group(1))
    gates = {"G1": {"bench": nodes, "pass": nodes == 2593605}, "G2": M.capability(a.engine)}
    if not all(g["pass"] for g in gates.values()):
        raise ValueError("ENGINE_GATE")
    make = M.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))
    pool_, seed = games(a.source / "PgnMentor"), SEED
    if a.study == 2:
        first, seed = pool_, SEED2
        pool_ = {t: v for t, v in games(a.source / "PgnMentor", FILES2, False).items() if t not in first}
    roots = [x for x in (position(t, *pool_[t], seed) for t in sorted(pool_, key=lambda t: sha(seed, t))[:MOST]) if x]
    for r in roots[:300] if a.study == 2 else ():
        r["base"] = True
    print("games", len(pool_), "positions", len(roots), flush=True)
    digest, lock = hashlib.sha256(a.engine.read_bytes()).hexdigest(), threading.Lock()
    saved = resume(a.checkpoint, digest)

    def one(job):
        root, repeat = job
        if (root["case"], repeat) not in saved:
            row = json.loads(json.dumps(measure(make, root)))
            with lock, a.checkpoint.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"engine": digest, "case": root["case"], "repeat": repeat, "row": row}) + "\n")
            saved[root["case"], repeat] = row
        return saved[root["case"], repeat]
    rows = []
    with ThreadPoolExecutor(a.jobs) as pool:
        for i in range(0, len(roots), BLOCK):
            rows += pool.map(one, [(r, 0) for r in roots[i:i + BLOCK]])
            found = sum(r["result"]["kind"] == "MISTAKE" for r in rows)
            print("read", len(rows), "mistakes", found, flush=True)
            if found >= MISTAKES:
                break
        again = list(pool.map(one, [(r, 1) for r in roots[:10]]))
    gates["G3"] = {"mismatched": sum(x != y for x, y in zip(rows, again)), "pass": rows[:10] == again}
    result = {"schema": "c3x-human-ideas-v1", "engine_sha256": digest, "source": SOURCE, "study": a.study, **analyze(rows, gates)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": rows}, f, indent=1, sort_keys=True); f.write("\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
