import io
import json
import tempfile
import unittest
from pathlib import Path
from c3x_cli import main

FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

class Fixture:
    def __init__(self):
        self.calls = []
    def legal_moves(self, **kw):
        self.calls.append(("legal", kw))
        return {"legal_moves": [{"uci": "e2e4"}]}
    def compare_moves(self, **kw):
        self.calls.append(("compare", kw))
        return {"schema": "fixture", "pair": [kw["candidate_a"], kw["candidate_b"]]}
    def study_game(self, **kw):
        self.calls.append(("study", kw))
        return {"schema": "fixture", "pgn": kw["pgn"]}
    def probe_reply(self, **kw):
        raise ValueError("illegal reply")

class CliTests(unittest.TestCase):
    def setUp(self):
        self.fixture = Fixture()
    def invoke(self, argv):
        out, err = io.StringIO(), io.StringIO()
        code = main(argv, factory=lambda _: self.fixture, stdout=out, stderr=err)
        return code, out.getvalue(), err.getvalue()
    def test_legal_no_engine_and_missing_history(self):
        code, out, _ = self.invoke(["legal", "--fen", FEN])
        self.assertEqual(code, 0)
        self.assertEqual(self.fixture.calls, [("legal", {"fen": FEN})])
        self.assertEqual(json.loads(out)["legal_moves"][0]["uci"], "e2e4")
    def test_compare_requires_engine(self):
        code, out, err = self.invoke(["compare", "--fen", FEN, "--candidate-a", "e2e4", "--candidate-b", "d2d4"])
        self.assertEqual(code, 1)
        self.assertIn("STOCKFISH_REQUIRED", err)
        self.assertFalse(self.fixture.calls)
        self.assertFalse(out)
    def test_history_and_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            h = Path(tmp) / "h.json"; h.write_text("[]", encoding="utf-8")
            f = Path(tmp) / "out.json"
            args = ["--stockfish", "fixture", "--output", str(f), "compare", "--fen", FEN, "--history-file", str(h), "--candidate-a", "e2e4", "--candidate-b", "d2d4"]
            code, out, _ = self.invoke(args)
            self.assertEqual(code, 0)
            self.assertEqual(out, "")
            self.assertEqual(self.fixture.calls[0][1]["history"], [])
            self.assertEqual(json.loads(f.read_text())["pair"], ["e2e4", "d2d4"])
            self.assertEqual(self.invoke(args)[0], 1)
            self.assertEqual(len(self.fixture.calls), 1)
    def test_bad_history_before_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            h = Path(tmp) / "h.json"; h.write_text('{"history":[]}', encoding="utf-8")
            self.assertEqual(self.invoke(["legal", "--fen", FEN, "--history-file", str(h)])[0], 1)
            self.assertFalse(self.fixture.calls)
    def test_pgn_utf8(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "study.pgn"; p.write_text("1. e4 e5 1-0", encoding="utf-8-sig")
            code, out, _ = self.invoke(["--stockfish", "fixture", "study", "--pgn-file", str(p)])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["pgn"], "1. e4 e5 1-0")
    def test_failure_leaves_no_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "out.json"
            code, out, err = self.invoke(["--stockfish", "fixture", "--output", str(f), "probe", "--fen", FEN, "--candidate", "e2e4", "--reply", "e2e3"])
            self.assertEqual(code, 1)
            self.assertFalse(f.exists())
            self.assertFalse(out)
            self.assertIn("illegal reply", err)

if __name__ == "__main__":
    unittest.main()
