"""Pinned Stockfish 16 three-ply lines for the plan cells of the idea-coverage audit.

Target: Product. Learner answer: none. Procedure frozen in
docs/research/PHASE_CELLS_PREREG_20270101.md: Stockfish 16 68e1e9b3, net nn-5af11540bbfe,
Threads 1, Hash 16, depth 20, searchmoves the fixture move, MultiPV 1. A missing binary,
net or a wrong bench is HOLD. `agree` shows only that a pinned_sf line of three plies from
the move exists; it does not show that the line is a plan, and the engine score is reported
next to it because a plan after a move the engine dislikes is not a recommendation.
"""
import hashlib
import json
import os
import re
import subprocess
import sys

import chess
import chess.engine
import c3x_idea_coverage as audit
import c3x_phase_concepts as concepts
import c3x_polywdl_bridge as bridge

NET, CELLS = "nn-5af11540bbfe", (("M1", "multi_move_plan"), ("M2", "pawn_break_plan"))
DEPTH, PLIES, BENCH_NODES = 20, 3, 2593605


def hold(reason):
    return {"status": "HOLD", "reason": reason}


def line(engine, board, move):
    info = engine.analyse(board, chess.engine.Limit(depth=DEPTH), root_moves=[move], multipv=1)
    info = info[0] if isinstance(info, list) else info
    return [m.uci() for m in info["pv"][:PLIES]], info["score"].pov(board.turn).score(mate_score=10000), info["depth"]


def run(binary):
    net = os.path.join(os.path.dirname(os.path.abspath(binary)), NET + ".nnue")
    if not os.path.isfile(binary) or not os.path.isfile(net):
        return hold("MISSING_BINARY_OR_NET")
    if hashlib.sha256(open(net, "rb").read()).hexdigest()[:12] != NET[3:]:
        return hold("NET_HASH_MISMATCH")
    done = subprocess.run([binary, "bench"], cwd=os.path.dirname(os.path.abspath(binary)),
                          capture_output=True, text=True, timeout=120)
    found = re.search(r"Nodes searched\s*:\s*(\d+)", done.stdout + done.stderr)
    if not found or int(found.group(1)) != BENCH_NODES:
        return hold("BENCH_MISMATCH")
    cases = {c[0]: c for c in audit.CASES}
    out = {"status": "RAN", "engine_track": bridge.ENGINE_TRACK, "depth": DEPTH, "bench_nodes": BENCH_NODES, "cells": []}
    with chess.engine.SimpleEngine.popen_uci(binary, cwd=os.path.dirname(os.path.abspath(binary))) as engine:
        out["engine_id"] = engine.id.get("name")
        engine.configure({"Threads": 1, "Hash": 16})
        for case_id, concept in CELLS:
            board, move = audit._play(cases[case_id][2], cases[case_id][3])
            plies, score, depth = line(engine, board, move)
            evidence = concepts.facts(board, move)
            evidence["plan_pv"] = {"track": bridge.ENGINE_TRACK, "plies": plies}
            verdict = concepts.classify(concept, evidence)
            out["cells"].append({"cell": [case_id, concept], "plies": plies, "reached_depth": depth,
                                 "score_cp_mover_pov": score, "verdict": verdict["status"],
                                 "reason": verdict["reason"]})
    return out


if __name__ == "__main__":
    path = os.environ.get("C3X_STOCKFISH")
    print(json.dumps(run(path) if path else hold("C3X_STOCKFISH_UNSET"), indent=1, sort_keys=True))
    sys.exit(0)
