"""Run the depth-ladder gate where castling is a real decision.

Preregistered 2026-12-23 (Claude) before any search on the selected positions.

Background. gate_depth_ladder found no resolved single-right edge at the start
position. That position has no castling decision. A gate that never passes
anything would look the same, so it also needs positions where rights matter,
and a placebo that shows how often it passes noise.

Positions (frozen): twic1665g.zip (SHA-256 below; private, positions are not
published). Standard-start games whose first castling move is played with all
four rights present, in order of SHA-256(SEED | moves). First 20 games: NOW,
the position before the castling move. Next 20: PREP, two plies earlier, when
the same player had to choose the preceding move; all four rights are still
present. Duplicate positions (4 FEN fields) are skipped. Synthetic FEN worlds,
no history.

Pair: both moves must be legal in all 16 worlds, so a castling move cannot be
in it. The pair is the top two of a depth-12 MultiPV 2 search in the world
without rights. Depth 12 is outside the ladder.

Searches: Stockfish 16, Threads 1, Hash 64, MultiPV 1, new game per search,
depths 14-18, 16 worlds, one free and two forced searches per world (the
committed collector). PLACEBO: the same 16 worlds with the halfmove clock one
higher. A placebo edge joins one rights world to itself at clock + 1; its
chess content is almost unchanged, but the search differs. Real and placebo
edges are labelled by the same function with the bands of the real run.
Stockfish 17.1 runs the real ladder on positions with a resolved edge.

Measured = the gate gives READY or NO_RESOLVED_EDGE. Others are HOLD, counted
and never scored as unresolved.

  V  placebo validity: resolved placebo edges / placebo edges in measured
     positions. Above .05: GATE_INVALID, and E is HOLD. Fewer than 10 measured
     positions: E is HOLD.
  E  per measured position, share of resolved real edges (of 32) minus share
     of resolved placebo edges (of 16). 95% interval, 10,000 position
     bootstrap draws. Low end above 0: RIGHTS_DETECTED; high end below .05:
     NOT_DETECTED; else INCONCLUSIVE.
  R  of the edges resolved by SF16, the share also resolved by SF17.1 with the
     same sign of gap change. HOLD without 5 such edges in positions SF17.1
     can measure. Reported, no verdict.
Descriptive: NOW and PREP separately; own and opponent rights; best move in
the full-rights world is castling.

Scope: effect of rights on the choice between two non-castling moves at these
depths. A resolved edge is a stable search difference, not a causal account.
"""
import argparse
import hashlib
import io
import json
import random
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "product")]
from castling_edge_atlas import edge_evidence, gate_depth_ladder

SEED, PER_GROUP, DEPTHS = "C3X-castling-decision-20261223", 20, (14, 15, 16, 17, 18)
TWIC = "23097bbf152d9afed810890456027ce639719f7a4ef4c723898730d391b347b3"


def games(stream):
    import chess.pgn
    while (g := chess.pgn.read_game(stream)) is not None:
        if not g.errors and "FEN" not in g.headers and g.headers.get("Variant", "Standard") in ("Standard", "Chess"):
            yield [m.uci() for m in g.mainline_moves()]


def select(rows, per_group):
    """Outcome-blind positions: NOW first, then PREP."""
    import chess
    keyed = {hashlib.sha256(f"{SEED}|{' '.join(m)}".encode()).hexdigest(): m for m in rows}
    seen, out = set(), []
    for key in sorted(keyed):
        group = "NOW" if len(out) < per_group else "PREP"
        b, fens = chess.Board(), []
        for m in map(chess.Move.from_uci, keyed[key]):
            if b.is_castling(m):
                break
            fens.append(b.fen())
            b.push(m)
        else:
            continue
        fens.append(b.fen())
        if b.castling_xfen() != "KQkq" or len(fens) < 3:
            continue
        fen = fens[-1 if group == "NOW" else -3]
        if fen.rsplit(" ", 2)[0] in seen:
            continue
        seen.add(fen.rsplit(" ", 2)[0])
        out.append({"case": key, "group": group, "fen": fen})
        if len(out) == 2 * per_group:
            return out
    raise ValueError("DECISION_COHORT")


def bump(fen):
    f = fen.split()
    return " ".join(f[:4] + [str(int(f[4]) + 1), f[5]])


def ladder(engine, fen, pair, depths=DEPTHS):
    import chess
    import chess.engine
    from c3x_rights_factorial import collect
    from native_c3x_rule_state_experiment import _board, _run_one
    return [collect(fen, pair, d, 1, lambda f, rights: _board(chess.Board, f, rights),
                    lambda board, **kw: _run_one(engine, board, lambda n: chess.engine.Limit(depth=n), chess.engine.INFO_ALL, **kw))
            for d in depths]


def placebo_edges(real, moved, bands):
    """One edge per rights world: gap at clock against gap at clock + 1."""
    gaps = lambda result: [cell["gap_cp"] for cell in result["summaries"][0]["cells"]]
    out = []
    for world in range(16):
        pairs = [(gaps(a)[world], gaps(b)[world]) for a, b in zip(real, moved)]
        out.append("HOLD" if any(None in p for p in pairs) else edge_evidence(pairs, bands))
    return out


def run(root, sessions16, sessions17):
    import chess
    import chess.engine
    f = root["fen"].split()
    bare = chess.Board(" ".join(f[:2] + ["-"] + f[3:]))
    with sessions16.session() as (engine, _):
        top = engine.analyse(bare, chess.engine.Limit(depth=12), multipv=2, game=object())
        pair = [info["pv"][0].uci() for info in top]
        out = {**root, "pair": pair}
        if len(pair) != 2:
            return {**out, "gate": {"status": "HOLD_ONE_MOVE"}}
        real = ladder(engine, root["fen"], pair)
        out["gate"] = gate = gate_depth_ladder(real)
        full = real[-1]["summaries"][0]["cells"][15]["unrestricted"]["best_move"]
        out["full_rights_best_is_castling"] = chess.Board(root["fen"]).is_castling(chess.Move.from_uci(full))
        if gate["status"] in ("READY", "NO_RESOLVED_EDGE"):
            out["placebo"] = placebo_edges(real, ladder(engine, bump(root["fen"]), pair), gate["noise"])
    if gate["selected_edges"]:
        with sessions17.session() as (engine, _):
            out["gate17"] = gate_depth_ladder(ladder(engine, root["fen"], pair))
    return out


def interval(values, draws=10000):
    rng = random.Random(0)
    means = sorted(sum(rng.choices(values, k=len(values))) / len(values) for _ in range(draws))
    return {"mean": sum(values) / len(values), "low": means[int(.025 * draws)], "high": means[int(.975 * draws) - 1], "positions": len(values)}


resolved = lambda label: label.startswith("RESOLVED")


def analyze(rows):
    measured = [r for r in rows if "placebo" in r]
    status = {}
    for r in rows:
        status[r["gate"]["status"]] = status.get(r["gate"]["status"], 0) + 1
    fakes = [x for r in measured for x in r["placebo"] if x != "HOLD"]
    share = sum(map(resolved, fakes)) / len(fakes) if fakes else None
    v = {"resolved": sum(map(resolved, fakes)), "edges": len(fakes), "share": share,
         "status": "HOLD" if share is None else "GATE_VALID" if share <= .05 else "GATE_INVALID"}
    real = lambda r: sum(resolved(e["evidence"]) for e in r["gate"]["edges"]) / 32
    fake = lambda r: sum(map(resolved, r["placebo"])) / 16
    e = interval([real(r) - fake(r) for r in measured]) if measured else {}
    e["status"] = ("HOLD" if v["status"] != "GATE_VALID" or len(measured) < 10 else "RIGHTS_DETECTED" if e["low"] > 0
                   else "NOT_DETECTED" if e["high"] < .05 else "INCONCLUSIVE")
    sign = lambda edge: sum(b - a for a, b in edge["gaps_cp"]) > 0
    both = [(edge, {(x["right"], x["rights_without"]): x for x in r["gate17"]["edges"]}[edge["right"], edge["rights_without"]])
            for r in measured if "gate17" in r and r["gate17"]["status"] in ("READY", "NO_RESOLVED_EDGE") for edge in r["gate"]["selected_edges"]]
    agree = sum(resolved(y["evidence"]) and sign(x) == sign(y) for x, y in both)
    side = {"own": [0, 0], "opponent": [0, 0]}
    for r in measured:
        white = r["fen"].split()[1] == "w"
        for x in r["gate"]["edges"]:
            s = side["own" if x["right"].isupper() == white else "opponent"]
            s[0] += resolved(x["evidence"]); s[1] += 1
    return {"positions": len(rows), "gate_status": status, "V": v, "E": e,
            "R": {"edges": len(both), "replicated": agree, "same_sign": sum(sign(x) == sign(y) for x, y in both), "status": "REPORTED" if len(both) >= 5 else "HOLD"},
            "groups": {g: {"measured": sum(r["group"] == g for r in measured),
                           "with_resolved_edge": sum(r["group"] == g and real(r) > 0 for r in measured),
                           "resolved_edges": sum(round(32 * real(r)) for r in measured if r["group"] == g),
                           "full_rights_best_is_castling": sum(r["group"] == g and r["full_rights_best_is_castling"] for r in measured)} for g in ("NOW", "PREP")},
            "resolved_by_side": side}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("twic", "stockfish16", "stockfish17"):
        p.add_argument(name)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    from c3x_analysis_application import NativeEngineSessions
    from c3x_explain_two_moves import evaluation_profile
    raw = Path(a.twic).read_bytes()
    if hashlib.sha256(raw).hexdigest() != TWIC:
        raise ValueError("TWIC_SHA")
    text = zipfile.ZipFile(io.BytesIO(raw)).read("twic1665.pgn").decode("latin-1")
    roots = select(games(io.StringIO(text)), PER_GROUP)
    profile = evaluation_profile("engine-default", threads=1, hash_mib=64)
    digest = {k: hashlib.sha256(Path(x).read_bytes()).hexdigest() for k, x in (("sf16", a.stockfish16), ("sf17", a.stockfish17))}

    def one(root):
        r = run(root, NativeEngineSessions(a.stockfish16, profile), NativeEngineSessions(a.stockfish17, profile))
        print("DONE", root["case"][:8], flush=True)
        return r
    with ThreadPoolExecutor(a.jobs) as pool:
        rows = list(pool.map(one, roots))
    result = {"schema": "c3x-castling-decision-ladder-v1", "engine_sha256": digest, **analyze(rows), "rows": rows}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=1, sort_keys=True); f.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
