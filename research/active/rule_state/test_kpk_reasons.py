import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import chess

import kpk_reasons as Q
import kpk_truth as K

PROBE = """#include <iostream>
#include "bitboard.h"
using namespace Stockfish;
int main() {
  Bitboards::init();
  Bitbases::init();
  for (int stm = 0; stm < 2; ++stm) for (int wk = 0; wk < 64; ++wk) for (int bk = 0; bk < 64; ++bk) for (int p = 8; p < 56; ++p)
    std::cout << (file_of(Square(p)) <= FILE_D ? Bitbases::probe(Square(wk), Square(p), Square(bk), Color(stm))
                                               : Bitbases::probe(flip_file(Square(wk)), flip_file(Square(p)), flip_file(Square(bk)), Color(stm)));
}
"""


class TruthTests(unittest.TestCase):
    def test_known_positions(self):
        value = lambda fen: K.table().value(chess.Board(fen))
        self.assertEqual([value(f"4k3/8/4K3/4P3/8/8/8/8 {c} - - 0 1") for c in "wb"], [1, 1])
        self.assertEqual([value(f"8/8/4k3/8/4K3/4P3/8/8 {c} - - 0 1") for c in "wb"], [0, 1])  # opposition
        self.assertEqual(value("k7/8/1K6/P7/8/8/8/8 w - - 0 1"), 0)
        self.assertEqual(int(K.table().win.sum()), Q.WINS)

    def test_a_ban_changes_the_result_only_through_that_move(self):
        # After Kd4 Black must take the opposition with Kd6.
        fen = "8/8/4k3/8/4K3/4P3/8/8 w - - 0 1"
        self.assertEqual([K.result(fen, "e4d4", b) for b in ((), ("bKe6d6",), ("bKe6f5",), ("bQe6d6",))], [0, 1, 0, 0])

    def test_a_side_in_check_is_exempt_and_a_side_without_moves_is_stalemated(self):
        b = chess.Board("8/8/8/3k4/4P3/4K3/8/8 b - - 0 1")
        self.assertTrue(b.is_check())
        i = K.index(K.B, b.king(True), b.king(False), chess.E4)
        ban = ("bKd5e5",)
        self.assertEqual((K.Table(ban).succ[i] != K.NONE).sum(), (K.Table().succ[i] != K.NONE).sum())
        lone = chess.Board("k7/8/K7/P7/8/8/8/8 b - - 0 1")
        j = K.index(K.B, lone.king(True), lone.king(False), chess.A5)
        self.assertFalse(K.Table(("bKa8b8",)).win[j])

    @unittest.skipUnless(os.environ.get("C3X_SF16_SRC"), "C3X_SF16_SRC unset: HOLD")
    def test_every_legal_state_equals_the_bitbase_of_stockfish_16(self):
        src = Path(os.environ["C3X_SF16_SRC"])
        with tempfile.TemporaryDirectory() as d:
            main = Path(d) / "probe.cpp"
            main.write_text(PROBE)
            subprocess.run(["g++", "-std=c++17", "-O2", "-DIS_64BIT", "-I", str(src), str(main), str(src / "bitboard.cpp"), str(src / "bitbase.cpp"), "-o", str(Path(d) / "probe")], check=True, capture_output=True)
            bits = subprocess.run([str(Path(d) / "probe")], capture_output=True, text=True, check=True).stdout
        legal, win = K.graph()[0], K.table().win
        self.assertEqual(len(bits), len(legal))
        self.assertEqual(sum(bool(int(x)) != bool(w) for x, w, ok in zip(bits, win, legal) if ok), 0)


class VerdictTests(unittest.TestCase):
    def rows(self, right=.95, n=100, found=1.):
        o = lambda kind, says, exact: {"kind": kind, "status": "EXPLAINS" if says else "CONTRIBUTES", "exact": exact}
        return [{"status": "SEPARATED", "right": True, "options": [o("REPLY", i % 2 == 0, i % 2 == 0 and i < right * n), o("FOLLOW_UP", i % 2 == 1 and i < found * n, i % 2 == 1)]} for i in range(n)]

    def verdict(self, gates=None, **k):
        r = Q.analyze(self.rows(**k), gates or {"engine": {"pass": True}}, 400)
        return r["P"]["status"], r["Q"]["status"]

    def test_verdicts(self):
        self.assertEqual(self.verdict(), ("TRUSTED", "COMPLETE"))
        self.assertEqual(self.verdict(found=.1), ("TRUSTED", "PARTIAL"))
        self.assertEqual(self.verdict(gates={"engine": {"pass": False}}), ("HOLD", "HOLD"))

    def test_a_base_rate_is_not_precision(self):
        always = [{"status": "SEPARATED", "right": True, "options": [{"kind": "REPLY", "status": "EXPLAINS", "exact": i % 10 != 0}]} for i in range(100)]
        self.assertEqual(Q.analyze(always, {}, 400)["P"]["status"], "HOLD")


if __name__ == "__main__":
    unittest.main()
