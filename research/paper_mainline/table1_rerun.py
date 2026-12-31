"""Re-run Table 1 of the XAI 2027 draft (REV3.1 plan, item G-01).

python table1_rerun.py ENGINE --output OUT.json [--depths 12 13 14 15]

ENGINE is the Stockfish 16 built by research/active/rule_state/build_castling_engine.py.
The run refuses an engine whose bench is not 2,593,605 or that fails the move-block
capability probe (an unpatched Stockfish 16 benches the same, so bench alone is not
enough). The binary's SHA-256 is recorded and compared with the manifest pin; a
different digest is reported, not refused (a build on another machine or compiler
can differ), and the paper must then cite the digest of this run.

What is measured (same protocol as Sect. 4 "Noise" and c3x_reason_check.measure):
  position  Fig. 1, White to move: r4rk1/3bppbp/1q1p1np1/1p1P4/1Q2PN2/2N3P1/PP3PBP/R2R2K1 w - - 0 17
  pair      17.h3 (h2h3) against 17.a4 (a2a4)
  row 1     advantage of 17.h3 = score(h3) - score(a4) at each depth, clock 0
  row 2     the same with ...Ng4 (bNf6g4) forbidden below the root
  row 3     noise = largest |two-candidate search - search of the preferred move alone|
            over halfmove clocks 0..7
  extra     the same gap with b2-b3 (wPb2b3) forbidden: Sect. 1 says "88 of 111" at depth 12

Archived values (REV3 Table 1, not re-run): +111/+120/+90/+92, -61/-83/-105/-97,
noise 12/3/11/3, b3 at depth 12 keeps 88. The output lists each archived value next
to the new one; nothing is overwritten and no paper text is changed by this script.
Threads 1, hash 64 MiB, a new game for every search (manifest "search").

Disclosure: this is a reproduction of an archived measurement, not a new test, so
there is no decision rule to freeze; the outcome is "same as archived" or not. The
script was run once before this commit, on a Linux build whose binary SHA-256 equals
the manifest pin (2026-12-31). Result files are kept out of this public repository
(author's decision, 2026-12-31): the first run is stored with the paper in Drive,
SHA-256 1ce5d006f3e1aff07da975d044cd8ca3d59595ae4316b5d03882dc8c19a2ed09.
"""
import argparse
import hashlib
import json
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "research/active/rule_state"), str(ROOT), str(ROOT / "product"), str(ROOT / "research/active/inspector")]

FEN = "r4rk1/3bppbp/1q1p1np1/1p1P4/1Q2PN2/2N3P1/PP3PBP/R2R2K1 w - - 0 17"
PAIR = ["h2h3", "a2a4"]
BANS = {"Ng4": ["bNf6g4"], "b3": ["wPb2b3"]}
BENCH = 2593605
ARCHIVED = {"advantage": [111, 120, 90, 92], "Ng4": [-61, -83, -105, -97], "noise": [12, 3, 11, 3], "b3_depth12": 88}


def bench(exe):
    run = subprocess.run([str(exe), "bench"], capture_output=True, text=True, cwd=str(Path(exe).parent))
    found = re.search(r"Nodes searched\s*:\s*(\d+)", run.stderr + run.stdout)
    return int(found.group(1)) if found else None


def check_inputs():
    """The ban codes must name legal moves where Table 1 uses them."""
    import chess
    import c3x_reason_check as R
    board = chess.Board(FEN)
    for uci in PAIR:
        if chess.Move.from_uci(uci) not in board.legal_moves:
            raise ValueError("TABLE1_PAIR_ILLEGAL " + uci)
    after_a4 = board.copy()
    after_a4.push_uci("a2a4")
    if R.code(after_a4, chess.Move.from_uci("f6g4")) != BANS["Ng4"][0]:
        raise ValueError("TABLE1_NG4_CODE")
    if R.option_moves(board, chess.Move.from_uci("b2b3")) != BANS["b3"]:
        raise ValueError("TABLE1_B3_CODE")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("engine", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--depths", type=int, nargs="+", default=[12, 13, 14, 15])
    a = p.parse_args()
    if a.output.exists():
        raise SystemExit("TABLE1_OUTPUT_EXISTS: choose a new file name, nothing is overwritten")
    import chess
    import c3x_reason_check as R
    from c3x_explain_two_moves import evaluation_profile

    check_inputs()
    manifest = json.loads((ROOT / "research/paper_mainline/manifest.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256(a.engine.read_bytes()).hexdigest()
    nodes, probe = bench(a.engine), R.capability(a.engine)
    gates = {"bench": nodes, "bench_pass": nodes == BENCH, "capability": probe, "sha256": digest,
             "sha256_matches_manifest": digest == manifest["engine"]["patched_binary_sha256"]}
    if not (gates["bench_pass"] and probe["pass"]):
        print(json.dumps(gates, indent=1))
        raise SystemExit("TABLE1_ENGINE_GATE: bench or move-block probe failed; no search was run")

    started = time.time()
    profile = evaluation_profile("engine-default", threads=1, hash_mib=64)
    make = R.sessions(a.engine, profile)
    with make() as (engine, _):
        advantage, noise, lines = R.measure(engine, FEN, PAIR, a.depths)
    banned = {name: R.blocked_gaps(make, FEN, PAIR, moves, a.depths) for name, moves in BANS.items()}
    verdicts = {name: R.judge(advantage, banned[name], noise) for name in BANS}

    d12 = a.depths.index(12) if 12 in a.depths else None
    out = {
        "schema": "c3x-table1-rerun-v1",
        "fen": FEN, "pair": PAIR, "bans": BANS, "depths": a.depths, "clocks": list(R.CLOCKS),
        "search": {"threads": 1, "hash_mib": 64, "new_game_per_search": True, "python_chess": chess.__version__},
        "engine": {"path_name": a.engine.name, **gates},
        "host": {"system": platform.system(), "machine": platform.machine(), "python": platform.python_version()},
        "rows": {"advantage_cp": advantage, "Ng4_forbidden_cp": banned["Ng4"], "noise_cp": noise, "b3_forbidden_cp": banned["b3"]},
        "verdicts": verdicts,
        "lines_last_depth": lines,
        "archived": ARCHIVED,
        "same_as_archived": {
            "advantage": advantage == ARCHIVED["advantage"],
            "Ng4": banned["Ng4"] == ARCHIVED["Ng4"],
            "noise": noise == ARCHIVED["noise"],
            "b3_depth12": d12 is not None and banned["b3"][d12] == ARCHIVED["b3_depth12"],
        },
        "seconds": round(time.time() - started, 1),
        "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    sha = hashlib.sha256(a.output.read_bytes()).hexdigest()
    print("depth            " + "  ".join(f"{d:>5}" for d in a.depths))
    for label, row, old in (("advantage 17.h3 ", advantage, ARCHIVED["advantage"]), ("...Ng4 forbidden", banned["Ng4"], ARCHIVED["Ng4"]),
                            ("noise           ", noise, ARCHIVED["noise"]), ("b2-b3 forbidden ", banned["b3"], None)):
        print(label + " " + "  ".join(f"{x:>5}" if x is not None else " None" for x in row) + ("" if old is None else "   archived " + "/".join(map(str, old))))
    print("verdicts", {k: v["status"] for k, v in verdicts.items()}, "| engine sha256 matches manifest:", gates["sha256_matches_manifest"])
    print("wrote", a.output, "sha256", sha)


if __name__ == "__main__":
    main()
