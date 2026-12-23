"""Does a castling right act through the castling move itself?

Preregistered 2026-12-23 (Claude) before any search with the blocked engine.

Background. castling_decision_ladder.py passed 47 rights edges in 13 positions.
Adding a right changes a Stockfish 16 search in two ways: the castling move can
be generated below the root, and every position keeps a different hash key
while the right lasts, which reroutes the search (the classical fallback also
reads rights in its king shelter). NNUE has no castling input. Only the first
is a chess reason.

Intervention. SF16 with one change: a castling move of the named right is not
generated at plies 1..L after the root. Rights, keys and evaluation stay. The
root itself plays one of the two forced candidates, never castling. For an
edge (context c, right r), forced gaps at depths 14-18, settings as in the
source run (Hash 64, Threads 1, new game per search):
  WITHOUT rights c                  WITH rights c + r
  GHOST   rights c + r, the castling move of r never generated
  UPTO_L  rights c + r, blocked at plies 1..L only, L = 2, 4, 6, 8

Data: the 47 passed edges of the source result, positions as clusters.
Exposed and selected: their shift is large partly by selection. An extreme
WITHOUT gap inflates what GHOST appears to keep, so the bias is against the
castling move being necessary.

Measure: s = sign of the mean of WITH - WITHOUT over depths. total = s * mean
(WITH - WITHOUT), kept(arm) = s * mean(arm - WITHOUT). F(arm) = sum kept / sum
total over edges; 95% interval from 10,000 position bootstrap draws.

Gates (failure -> HOLD): G1 bench 2,593,605 with nothing blocked; G2 the engine
with nothing blocked returns the stored WITH and WITHOUT gaps of all edges at
all depths; G3 blocking r in the WITHOUT world changes no gap; G4 perft 1 in a
fixed position with castling available drops by exactly one per blocked right
and not at all when the block ends before the root. Edges with a
non-finite gap in an arm are dropped from that arm and counted; more than 5
dropped: that arm is HOLD.

  N  F(GHOST). High end < .25: CASTLING_MOVE_NECESSARY; low end > .75:
     NOT_THROUGH_THE_MOVE; else MIXED.
  T  F(UPTO_4), same thresholds, labelled NEAR (castling within four plies
     carries the shift), LATER, MIXED. Transpositions can carry results from
     unblocked plies into blocked ones, so T is an upper bound on what is kept.
Descriptive: UPTO profile; GHOST edges that still pass the gate; which
candidate's score moves; how often castling by r appears in a WITH principal
variation of the pair.

Scope: these edges, this engine. "Necessary" means that the shift disappears
when the move is unavailable to the search, not that castling is good.
"""
import argparse
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT), str(ROOT / "product"), str(ROOT / "research/active/inspector")]
from castling_edge_atlas import edge_evidence

DEPTHS, UPTO, FAR = (14, 15, 16, 17, 18), (2, 4, 6, 8), 999
PERFT = {"none": 43, "K": 42, "KQ": 41, "K ended": 43}
EDITS = {
    "movegen.cpp": [
        ("namespace Stockfish {\n", """#include <cstdlib>
#include <string>
namespace Stockfish {
int c3x_root_ply = 0;
namespace {
bool c3x_blocked(const Position& pos, CastlingRights cr) {
  static const char* env = std::getenv("C3X_BLOCK");
  static const std::string names = env ? env : "";
  static const int last = std::getenv("C3X_UPTO") ? std::atoi(std::getenv("C3X_UPTO")) : 999;
  if (names.empty() || pos.game_ply() - c3x_root_ply > last) return false;
  char c = cr == WHITE_OO ? 'K' : cr == WHITE_OOO ? 'Q' : cr == BLACK_OO ? 'k' : 'q';
  return names.find(c) != std::string::npos;
}
}
"""),
        ("if (!pos.castling_impeded(cr) && pos.can_castle(cr))", "if (!pos.castling_impeded(cr) && pos.can_castle(cr) && !c3x_blocked(pos, cr))")],
    "search.cpp": [
        ("void MainThread::search() {\n", "extern int c3x_root_ply;\nvoid MainThread::search() {\n\n  c3x_root_ply = rootPos.game_ply();\n")],
}


def total(gaps0, gaps1):
    return sum(b - a for a, b in zip(gaps0, gaps1)) / len(gaps0)


def fraction(rows, arm, draws=10000):
    """Kept share of the shift; rows need position, WITHOUT, WITH and the arm."""
    groups, dropped = {}, 0
    for r in rows:
        if None in r[arm]:
            dropped += 1
            continue
        full = total(r["WITHOUT"], r["WITH"])
        s = 1 if full > 0 else -1
        g = groups.setdefault(r["position"], [0.0, 0.0])
        g[0] += s * total(r["WITHOUT"], r[arm]); g[1] += s * full
    ratio = lambda gs: sum(k for k, _ in gs) / sum(t for _, t in gs)
    gs = [groups[k] for k in sorted(groups)]
    rng = random.Random(0)
    boot = sorted(ratio(rng.choices(gs, k=len(gs))) for _ in range(draws))
    return {"kept": ratio(gs), "low": boot[int(.025 * draws)], "high": boot[int(.975 * draws) - 1],
            "edges": len(rows) - dropped, "dropped": dropped, "positions": len(gs)}


def verdict(f, low, high):
    return "HOLD" if f["dropped"] > 5 else low if f["high"] < .25 else high if f["low"] > .75 else "MIXED"


def analyze(rows, perft):
    g2 = sum(r["WITHOUT"] != r["stored"][0] or r["WITH"] != r["stored"][1] for r in rows)
    g3 = sum(r["BLOCK_ABSENT"] != r["WITHOUT"] for r in rows)
    gates = {"G2": {"mismatched": g2, "pass": g2 == 0}, "G3": {"mismatched": g3, "pass": g3 == 0},
             "G4": {"perft": perft, "pass": perft == PERFT}}
    f = {a: fraction(rows, a) for a in ("GHOST",) + tuple(f"UPTO_{n}" for n in UPTO)}
    v = {"N": verdict(f["GHOST"], "CASTLING_MOVE_NECESSARY", "NOT_THROUGH_THE_MOVE"), "T": verdict(f["UPTO_4"], "NEAR", "LATER")}
    if not all(g["pass"] for g in gates.values()):
        v = {k: "HOLD" for k in v}
    still = sum(None not in r["GHOST"] and edge_evidence(list(zip(r["WITHOUT"], r["GHOST"])), r["bands"]).startswith("RESOLVED") for r in rows)
    return {"gates": gates, "verdicts": v, "kept": f, "edges": len(rows), "ghost_edges_passing_gate": still,
            "pv_contains_castling": sum(r["pv_castles"] > 0 for r in rows), "pv_castling_searches": [sum(r["pv_castles"] for r in rows), 10 * len(rows)],
            "score_change_first_second": [sum(abs(r["moves"][i]) for r in rows) / len(rows) for i in (0, 1)]}


def castles(san, white, right):
    """Does this SAN line, starting with white or black, castle by right?"""
    want = "O-O" if right in "Kk" else "O-O-O"
    return any(m.rstrip("+#") == want and (white == (i % 2 == 0)) == right.isupper() for i, m in enumerate(san))


def cell_fen(fen, rights):
    f = fen.split()
    return " ".join(f[:2] + ["".join(c for c in "KQkq" if c in rights) or "-"] + f[3:])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("source", "net", "decision", "work"):
        p.add_argument(name, type=Path)
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    import chess
    import chess.engine
    import capture_outer_native as C
    from c3x_analysis_application import NativeEngineSessions
    from c3x_explain_two_moves import evaluation_profile
    from native_c3x_rule_state_experiment import _board, _run_one
    data = json.loads(a.decision.read_text())
    if data["schema"] != "c3x-castling-decision-ladder-v1":
        raise ValueError("DECISION_SCHEMA")
    (a.work / "x").mkdir(parents=True)
    exe = C.build(a.source, a.net, a.work / "x", EDITS, "")
    profile = evaluation_profile("engine-default", threads=1, hash_mib=64)

    def session(block="", upto=FAR):
        env = {**C.os.environ, "C3X_BLOCK": block, "C3X_UPTO": str(upto)}
        return NativeEngineSessions(exe, profile, opener=lambda path, timeout: chess.engine.SimpleEngine.popen_uci(path, timeout=timeout, env=env)).session()

    def perft(block, upto=FAR):
        fen = "r3k2r/pppq1ppp/2npbn2/2b1p3/2B1P3/2NPBN2/PPPQ1PPP/R3K2R w KQkq - 6 9"
        run = C.subprocess.run([str(exe)], input=f"position fen {fen}\ngo perft 1\nquit\n", capture_output=True, text=True,
                               env={**C.os.environ, "C3X_BLOCK": block, "C3X_UPTO": str(upto)})
        return int(run.stdout.split("Nodes searched:")[1].split()[0])

    def search(fen, rights, pair, block="", upto=FAR):
        """Per depth: gap, both scores, principal variations."""
        world = cell_fen(fen, rights)
        out = []
        with session(block, upto) as (engine, _):
            for d in DEPTHS:
                rows = [_run_one(engine, _board(chess.Board, world, world.split()[2]), lambda n: chess.engine.Limit(depth=n), chess.engine.INFO_ALL,
                                 world=world.split()[2], repeat=1, kind="forced", candidate=m, depth=d, scope="root") for m in pair]
                exact = all(r["bound"] == "none" and type(r["cp"]) is int and r["depth"] == d for r in rows)
                out.append((rows[0]["cp"] - rows[1]["cp"] if exact else None, [r["cp"] for r in rows], [r["pv_san"] for r in rows]))
        return out

    def one(job):
        case, edge = job
        context, r = edge["rights_without"].replace("-", ""), edge["right"]
        gaps = lambda x: [g for g, _, _ in x]
        go = lambda rights, *block: search(case["fen"], rights, case["pair"], *block)
        without, with_right = go(context), go(context + r)
        row = {"position": case["case"], "group": case["group"], "right": r, "context": edge["rights_without"], "bands": case["gate"]["noise"],
               "stored": [[x for x, _ in edge["gaps_cp"]], [y for _, y in edge["gaps_cp"]]], "WITHOUT": gaps(without), "WITH": gaps(with_right),
               "BLOCK_ABSENT": gaps(go(context, r)), "GHOST": gaps(go(context + r, r)),
               "pv_castles": sum(castles(pv, case["fen"].split()[1] == "w", r) for _, _, pvs in with_right for pv in pvs),
               "moves": [sum(y[1][i] - x[1][i] for x, y in zip(without, with_right)) / len(DEPTHS) for i in (0, 1)]}
        for n in UPTO:
            row[f"UPTO_{n}"] = gaps(go(context + r, r, n))
        print("DONE", flush=True)
        return row
    jobs = [(r, e) for r in data["rows"] if "placebo" in r for e in r["gate"]["selected_edges"]]
    if len(jobs) != 47:
        raise ValueError("EDGE_COUNT")
    counts = {"none": perft(""), "K": perft("K"), "KQ": perft("KQ"), "K ended": perft("K", -1)}
    with ThreadPoolExecutor(a.jobs) as pool:
        rows = list(pool.map(one, jobs))
    result = {"schema": "c3x-castling-mechanism-v1", "engine_sha256": C.hashlib.sha256(exe.read_bytes()).hexdigest(), **analyze(rows, counts)}
    (a.work / "result.json").write_text(json.dumps({**result, "rows": rows}, indent=1, sort_keys=True) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
