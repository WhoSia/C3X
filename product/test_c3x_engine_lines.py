"""Real python-chess sessions against a scripted UCI engine (no Stockfish needed).

FakeEngine tests cannot see these defects: python-chess merges info lines with
dict.update, and refuses options that it manages itself.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import chess
import chess.engine

from c3x_analysis_application import NativeEngineSessions
from c3x_engine_lines import LastLineBounds
from c3x_explain_two_moves import evaluation_profile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "research/active/rule_state"))
from native_c3x_rule_state_experiment import run_experiment

SCRIPT = r'''
import sys
bounds = sys.argv[1].split(",")
for line in sys.stdin:
    w = line.split()
    if line.startswith("uci\n"):
        print("id name Stockfish scripted\nid author test")
        for o in ("Threads type spin default 1 min 1 max 8", "Hash type spin default 16 min 1 max 1024",
                  "MultiPV type spin default 1 min 1 max 5", "Ponder type check default false",
                  "UCI_Chess960 type check default false", "UCI_ShowWDL type check default false"):
            print("option name " + o)
        print("uciok")
    elif line.startswith("isready"):
        print("readyok")
    elif line.startswith("go"):
        move = w[w.index("searchmoves") + 1] if "searchmoves" in w else "e2e4"
        depth = w[w.index("depth") + 1]
        for i, b in enumerate(bounds):
            flag = "" if b == "exact" else " " + b + "bound"
            print(f"info depth {depth} seldepth 9 multipv 1 score cp {10 + i}{flag} nodes {100 + i} nps 1 time 1 pv {move}")
        print("bestmove " + move)
    elif line.startswith("quit"):
        break
    sys.stdout.flush()
'''
DATA = {"fen": chess.STARTING_FEN, "rights_a": "KQkq", "rights_b": "-", "candidates": ["e2e4", "d2d4"], "depth": 8}


class EngineLineTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.script = Path(d.name) / "engine.py"
        self.script.write_text(SCRIPT, encoding="utf-8")

    def session(self, *bounds):
        command = [sys.executable, "-u", str(self.script), ",".join(bounds)]
        return NativeEngineSessions(sys.executable, evaluation_profile("engine-default", threads=1, hash_mib=16),
                                    opener=lambda path, timeout: chess.engine.SimpleEngine.popen_uci(command, timeout=timeout)).session()

    def test_engine_default_profile_starts_a_real_uci_session(self):
        with self.session("exact") as (engine, provenance):
            self.assertEqual((provenance["threads"], provenance["hash_mib"], provenance["multipv"]), (1, 16, 1))
            self.assertEqual(engine.analyse(chess.Board(), chess.engine.Limit(depth=8))["score"].white().score(), 10)

    def test_bound_belongs_to_the_last_score_line(self):
        cases = {("exact",): "none", ("lower", "exact"): "none", ("lower", "upper", "exact"): "none",
                 ("exact", "lower"): "lower", ("lower", "upper"): "upper"}
        for lines, expected in cases.items():
            with self.subTest(lines=lines), self.session(*lines) as (engine, provenance):
                result = run_experiment(DATA, engine, provenance)
                self.assertEqual({r["bound"] for r in result["searches"]}, {expected})
                self.assertEqual(result["state_contrast_inputs"][0]["status"],
                                 "READY" if expected == "none" else "HOLD_NONFINITE_OR_INCOMPLETE")

    def test_unwrapped_python_chess_keeps_the_stale_bound(self):
        """Negative control: the scripted lines do trigger the defect."""
        with self.session("lower", "upper", "exact") as (engine, _):
            limit = chess.engine.Limit(depth=8)
            raw = engine._engine.analyse(chess.Board(), limit)
            self.assertTrue(raw.get("lowerbound") and raw.get("upperbound"))
            fixed = engine.analyse(chess.Board(), limit)
            strip = lambda x: {k: v for k, v in x.items() if k not in ("lowerbound", "upperbound")}
            self.assertEqual(fixed, strip(raw))
            self.assertEqual(engine.analyse(chess.Board(), limit, multipv=1), [strip(raw)])

    @unittest.skipUnless(os.environ.get("C3X_STOCKFISH"), "C3X_STOCKFISH unset: HOLD")
    def test_actual_stockfish_all_rights_driver(self):
        from native_c3x_rule_state_experiment import main
        with tempfile.TemporaryDirectory() as d:
            source, out = Path(d) / "in.json", Path(d) / "out.json"
            source.write_text(json.dumps(DATA), encoding="utf-8")
            self.assertEqual(main(["--stockfish", os.environ["C3X_STOCKFISH"], "--input-file", str(source), "--hash-mib", "16",
                                   "--all-rights", "--root-multipv", "3", "--depth-ladder", "1", "--output", str(out)]), 0)
            result = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual((len(result["searches"]), len(result["depth_ladder_searches"])), (48, 96))
            self.assertEqual(result["depth_ladder"]["depths"], [7, 8, 9])
            self.assertEqual({r["bound"] for r in result["searches"]}, {"none"})


if __name__ == "__main__":
    unittest.main()
