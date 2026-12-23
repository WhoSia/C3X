"""Fresh positions: does the castling claim check do what its sentence says?

Preregistered 2026-12-23 (Claude) before any search on the selected positions.

Background. castling_mechanism.py found on 47 selected edges of 13 positions
that a right shifts a comparison through its castling move. That set was
exposed, had all four rights everywhere, and never blocked a DIFFERENT right:
an engine edit that disturbs any large shift would have looked the same.
product/c3x_castling_claim.py turns the finding into a sentence. Its rule was
fixed from the exposed set. Its noise band is new: the free search excludes
castling moves, and positions with fewer rights reuse clocks. Here it meets
new positions, as a user would meet it: actual rights, one right at a time.

Positions (frozen): twic1665g.zip (SHA-256 checked; private, positions are not
published), standard-start games in order of SHA-256(SEED | moves), skipping
the 40 games of castling_decision_ladder. One position per game, duplicates
(4 FEN fields) skipped. Filled in this order, 30 each:
  FIRST_NOW    before the game's first castling move, four rights present
  FIRST_PREP   two plies before it, four rights present
  SECOND_NOW   before the second castling move, one side already castled
  SECOND_PREP  two plies before it, after the first castling move
Pair: top two non-castling moves of the actual position, SF16, depth 12,
MultiPV 2. SF16 build of castling_mechanism.py (one executable for every arm),
Threads 1, Hash 64, new game per search, depths 14-18, no game history.

Per position: judge() for every right present. Placebo: the same first stage
with WITHOUT replaced by the actual position at halfmove clock +1, +2, +3.
For every resolved right r (first stage passed) also WRONG: another right w
blocked in both worlds (same colour other wing if present, else the first
opposing right in KQkq order, else none). kept(BLOCK) as in castling_mechanism;
kept(WRONG) = shift between the two worlds under block w / shift without block.
Sums over edges; 95% interval, 10,000 position bootstrap draws.

Gates (failure -> every verdict HOLD): G1 bench 2,593,605; G2 perft 43/42/41;
G3 repeating the first five positions gives identical gaps and bands.

  V  resolved placebos / placebos in measured positions. Above .05:
     BAND_INVALID, and N, W are HOLD. Fewer than 60 placebos: HOLD.
  N  kept(BLOCK). High end < .25 REPLICATED; low end > .75 REFUTED; else
     MIXED. HOLD with fewer than 10 edges or 6 positions.
  W  kept(WRONG). Low end > .75 BLOCK_IS_SPECIFIC; high end < .75
     NOT_SPECIFIC; else INCONCLUSIVE. Same support rule.
Reported without verdict: share of positions with a measurable band; share of
rights with a resolved effect and with a SUPPORTED claim, by group; edges that
would be called SUPPORTED if the wrong right were blocked (misattribution).
If V fails the product check is withdrawn; if W is NOT_SPECIFIC the sentence
may not name a wing.

Scope: SF16, depths 14-18, one week of mostly online blitz. The claim is about
the engine's comparison, not about good play.
"""
import argparse
import hashlib
import io
import json
import random
import sys
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT), str(ROOT / "product"), str(ROOT / "research/active/inspector")]
import c3x_castling_claim as K
import castling_decision_ladder as L

SEED, PER_GROUP = "C3X-castling-claim-fresh-20261223", 30
GROUPS = ("FIRST_NOW", "FIRST_PREP", "SECOND_NOW", "SECOND_PREP")
PLACEBO = (1, 2, 3)


def position(moves, group):
    """FEN of this game for the group, or None."""
    import chess
    b, fens, castled = chess.Board(), [], []
    for ply, m in enumerate(map(chess.Move.from_uci, moves)):
        fens.append(b.fen())
        if b.is_castling(m):
            castled.append(ply)
        b.push(m)
    which, back = int(group.startswith("SECOND")), 2 if group.endswith("PREP") else 0
    if len(castled) <= which:
        return None
    ply = castled[which] - back
    if ply < 0 or which and ply <= castled[0]:
        return None
    board = chess.Board(fens[ply])
    return fens[ply] if (board.castling_xfen() == "KQkq" if not which else board.castling_xfen() != "-") else None


def select(rows, exclude, per_group=PER_GROUP):
    """Outcome-blind; exclude holds the move texts of already used games."""
    keyed = {hashlib.sha256(f"{SEED}|{' '.join(m)}".encode()).hexdigest(): m for m in rows if " ".join(m) not in exclude}
    seen, out = set(), []
    for key in sorted(keyed):
        group = GROUPS[len(out) // per_group]
        fen = position(keyed[key], group)
        if fen is None or fen.rsplit(" ", 2)[0] in seen:
            continue
        seen.add(fen.rsplit(" ", 2)[0])
        out.append({"case": key, "group": group, "fen": fen})
        if len(out) == len(GROUPS) * per_group:
            return out
    raise ValueError("FRESH_COHORT")


def wrong_right(present, r):
    """Another right to block: same colour first, then the opponent's."""
    same = [c for c in present if c != r and c.isupper() == r.isupper()]
    return (same + [c for c in present if c.isupper() != r.isupper()] + [None])[0]


def run(make, root):
    import chess
    import chess.engine
    fen = root["fen"]
    board = chess.Board(fen)
    free = [m for m in board.legal_moves if not board.is_castling(m)]
    if len(free) < 2:
        return {**root, "status": "HOLD_ONE_MOVE"}
    with make() as (engine, _):
        top = engine.analyse(board, chess.engine.Limit(depth=12), multipv=2, root_moves=free, game=object())
        pair = [info["pv"][0].uci() for info in top]
    out = {**root, "pair": pair, **{k: v for k, v in K.check(make, fen, pair).items() if k in ("full_cp", "bands", "rights")}}
    if any(b["band_cp"] is None for b in out["bands"]) or None in out["full_cp"]:
        return {**out, "status": "HOLD_BAND_UNMEASURED"}
    out["status"] = "MEASURED"
    present = [r["right"] for r in out["rights"]]
    with make() as (engine, _):
        moved = [K.gaps(engine, K.world(fen, "".join(present), c), pair, K.DEPTHS) for c in PLACEBO]
    out["placebo"] = ["HOLD" if None in m else K.edge_evidence(list(zip(m, out["full_cp"])), out["bands"]) for m in moved]
    for r in out["rights"]:
        w = wrong_right(present, r["right"])
        if r["blocked_cp"] is None or w is None:
            continue
        with make(w) as (engine, _):
            r["wrong"] = {"right": w, "full_cp": K.gaps(engine, fen, pair, K.DEPTHS),
                          "without_cp": K.gaps(engine, K.world(fen, "".join(present).replace(r["right"], "")), pair, K.DEPTHS)}
    return out


def fraction(rows, draws=10000):
    """rows: (position, kept amount, total amount), amounts signed by total."""
    groups = {}
    for p, k, t in rows:
        g = groups.setdefault(p, [0.0, 0.0])
        g[0] += k if t > 0 else -k; g[1] += abs(t)
    out = {"edges": len(rows), "positions": len(groups)}
    if not rows:
        return out
    ratio = lambda gs: sum(k for k, _ in gs) / sum(t for _, t in gs)
    gs = [groups[k] for k in sorted(groups)]
    rng = random.Random(0)
    boot = sorted(ratio(rng.choices(gs, k=len(gs))) for _ in range(draws))
    return {**out, "kept": ratio(gs), "low": boot[int(.025 * draws)], "high": boot[int(.975 * draws) - 1]}


def analyze(rows, gates):
    measured = [r for r in rows if r["status"] == "MEASURED"]
    resolved = lambda e: e.startswith("RESOLVED")
    fakes = [x for r in measured for x in r["placebo"] if x != "HOLD"]
    v = {"resolved": sum(map(resolved, fakes)), "placebos": len(fakes), "positions_with_one": sum(any(map(resolved, r["placebo"])) for r in measured)}
    v["status"] = "HOLD" if len(fakes) < 60 else "BAND_VALID" if v["resolved"] <= .05 * len(fakes) else "BAND_INVALID"
    edges = [(r, e) for r in measured for e in r["rights"] if resolved(e.get("evidence", ""))]
    total = lambda r, e: K.mean_shift(e["without_cp"], r["full_cp"])
    block = [(r["case"], K.mean_shift(e["without_cp"], e["blocked_cp"]), total(r, e)) for r, e in edges if None not in e["blocked_cp"]]
    usable = [(r, e) for r, e in edges if "wrong" in e and None not in e["wrong"]["full_cp"] + e["wrong"]["without_cp"]]
    wrong = [(r["case"], K.mean_shift(e["wrong"]["without_cp"], e["wrong"]["full_cp"]), total(r, e)) for r, e in usable]
    n, w = fraction(block), fraction(wrong)
    hold = lambda f: v["status"] != "BAND_VALID" or f["edges"] < 10 or f["positions"] < 6
    n["status"] = "HOLD" if hold(n) else "REPLICATED" if n["high"] < .25 else "REFUTED" if n["low"] > .75 else "MIXED"
    w["status"] = "HOLD" if hold(w) else "BLOCK_IS_SPECIFIC" if w["low"] > .75 else "NOT_SPECIFIC" if w["high"] < .75 else "INCONCLUSIVE"
    if not all(g["pass"] for g in gates.values()):
        for x in (v, n, w):
            x["status"] = "HOLD"
    count = lambda g, key: sum(key(e) for r in measured if r["group"] == g for e in r["rights"])
    return {"gates": gates, "V": v, "N": n, "W": w, "positions": len(rows), "measured": len(measured),
            "misattributed_if_wrong_right_blocked": [sum(K.judge(r["full_cp"], e["without_cp"], e["wrong"]["full_cp"], r["bands"])["status"] == "SUPPORTED" for r, e in usable), len(usable)],
            "reversals": sum(e["evidence"] == "RESOLVED_REVERSAL" for _, e in edges),
            "groups": {g: {"positions": sum(r["group"] == g for r in rows), "measured": sum(r["group"] == g for r in measured), "rights": count(g, lambda e: 1),
                           "resolved": count(g, lambda e: resolved(e.get("evidence", ""))), "supported": count(g, lambda e: e["status"] == "SUPPORTED")} for g in GROUPS}}


def resume(path, digest):
    """Finished rows by (case, repeat); a torn last line is run again."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else ():
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if item["engine"] != digest:
            raise ValueError("CHECKPOINT_ENGINE")
        out[item["case"], item["repeat"]] = item["row"]
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("twic", "engine"):
        p.add_argument(name, type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--checkpoint", type=Path, help="JSON lines; private, holds positions")
    a = p.parse_args()
    import re
    import subprocess
    from c3x_explain_two_moves import evaluation_profile
    raw = a.twic.read_bytes()
    if hashlib.sha256(raw).hexdigest() != L.TWIC:
        raise ValueError("TWIC_SHA")
    rows = list(L.games(io.StringIO(zipfile.ZipFile(io.BytesIO(raw)).read("twic1665.pgn").decode("latin-1"))))
    used = {r["case"] for r in L.select(rows, L.PER_GROUP)}
    exclude = {" ".join(m) for m in rows if hashlib.sha256(f"{L.SEED}|{' '.join(m)}".encode()).hexdigest() in used}
    roots = select(rows, exclude)
    nodes = int(re.search(r"Nodes searched\s*:\s*(\d+)", subprocess.run([str(a.engine), "bench"], capture_output=True, text=True).stderr).group(1))
    gates = {"G1": {"bench": nodes, "pass": nodes == 2593605}, "G2": K.capability(a.engine)}
    if not all(g["pass"] for g in gates.values()):
        raise ValueError("ENGINE_GATE")
    make = K.sessions(a.engine, evaluation_profile("engine-default", threads=1, hash_mib=64))

    # Finished positions survive an interrupted run; a file belongs to one engine.
    digest = hashlib.sha256(a.engine.read_bytes()).hexdigest()
    saved = resume(a.checkpoint, digest) if a.checkpoint else {}
    lock = threading.Lock()

    def one(job):
        root, repeat = job
        if (root["case"], repeat) in saved:
            return saved[root["case"], repeat]
        r = json.loads(json.dumps(run(make, root)))
        if a.checkpoint:
            with lock, a.checkpoint.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"engine": digest, "case": root["case"], "repeat": repeat, "row": r}) + "\n")
        print("DONE", root["case"][:8], root["group"], r["status"], flush=True)
        return r
    with ThreadPoolExecutor(a.jobs) as pool:
        rows = list(pool.map(one, [(r, 0) for r in roots]))
        again = list(pool.map(one, [(r, 1) for r in roots[:5]]))
    gates["G3"] = {"mismatched": sum(x != y for x, y in zip(rows, again)), "pass": rows[:5] == again}
    result = {"schema": "c3x-castling-claim-fresh-v1", "engine_sha256": digest, **analyze(rows, gates)}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": rows}, f, indent=1, sort_keys=True); f.write("\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
