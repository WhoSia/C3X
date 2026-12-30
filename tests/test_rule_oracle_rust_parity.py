"""Parity tests: Rust c3x-rule-oracle crate vs harness/c3x_rule_oracle.py.

The Python oracle stays the authority; the Rust binary is an independent fast path
for the same orthodox-chess rule kernel (legal moves, perft, pins, evasion, passed).
If neither a built binary nor cargo is available the suite skips (HOLD, not PASS).
"""
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "harness"))

from c3x_rule_oracle import (  # noqa: E402
    Board,
    START,
    evasion_mask,
    legal,
    parse_move,
    passed,
    perft,
    pins,
    push,
    uci,
)

CRATE = ROOT / "crates" / "c3x-rule-oracle"
BINARY_CANDIDATES = (
    ROOT / "crates" / "c3x-rule-oracle" / "target" / "release" / "c3x-rule-oracle",
    ROOT / "crates" / "c3x-rule-oracle" / "target" / "x86_64-unknown-linux-musl" / "release" / "c3x-rule-oracle",
)
KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"
SPECIAL_FENS = [
    START,
    KIWIPETE,
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R b KQkq - 0 1",
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
    "rnbqkbnr/pp1ppppp/8/2p5/4P3/8/PPPP1PPP/RNBQKBNR w KQkq c6 0 2",
    "rnbqkbnr/pppp1ppp/8/4p3/6P1/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2",
    "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
    "4r2k/8/8/8/1b6/N7/8/4K3 w - - 0 1",
    "7k/8/8/r4pPK/8/8/8/8 w - f6 0 2",
    "k7/8/8/3pP3/4K3/8/8/8 w - d6 0 2",
    "8/P7/8/8/8/8/7p/K6k w - - 0 1",
]


def _sq(i):
    return "abcdefgh"[i % 8] + str(i // 8 + 1)


def _find_binary():
    env = os.environ.get("C3X_RULE_ORACLE_RS")
    if env and Path(env).is_file():
        return Path(env)
    for cand in BINARY_CANDIDATES:
        if cand.is_file():
            return cand
    cargo = shutil.which("cargo")
    if cargo is None:
        return None
    manifest = CRATE / "Cargo.toml"
    for extra in ([], ["--target", "x86_64-unknown-linux-musl"]):
        try:
            env2 = dict(os.environ)
            if extra:
                env2["CARGO_TARGET_X86_64_UNKNOWN_LINUX_MUSL_LINKER"] = "rust-lld"
            subprocess.run(
                [cargo, "build", "--release", "--offline", "--manifest-path", str(manifest), *extra],
                check=True,
                capture_output=True,
                text=True,
                env=env2,
                timeout=300,
            )
        except (subprocess.SubprocessError, OSError):
            continue
        for cand in BINARY_CANDIDATES:
            if cand.is_file():
                return cand
    return None


class RustRuleOracleParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bin = _find_binary()
        if cls.bin is None:
            raise unittest.SkipTest("HOLD: c3x-rule-oracle binary not built and cargo unavailable")

    def rust(self, *args, stdin=None):
        r = subprocess.run([str(self.bin), *args], input=stdin, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_legal_sets_on_special_positions(self):
        out = self.rust("batch-legal", stdin="\n".join(SPECIAL_FENS) + "\n").splitlines()
        self.assertEqual(len(out), len(SPECIAL_FENS))
        for fen, line in zip(SPECIAL_FENS, out):
            py = sorted(map(uci, legal(Board.parse(fen))))
            self.assertEqual(py, line.split(" ") if line else [], fen)

    def test_legal_sets_over_start_children(self):
        root = Board.parse(START)
        positions = [START]
        for m in legal(root):
            positions.append(push(root, m).fen())
        out = self.rust("batch-legal", stdin="\n".join(positions) + "\n").splitlines()
        self.assertEqual(len(out), len(positions))
        for fen, line in zip(positions, out):
            py = sorted(map(uci, legal(Board.parse(fen))))
            self.assertEqual(py, line.split(" ") if line else [], fen)

    def test_legal_sets_over_kiwipete_second_ply(self):
        # 2,039 positions: catches castling-through-occupied-square and similar deep rules.
        root = Board.parse(KIWIPETE)
        positions = []
        for m in legal(root):
            mid = push(root, m)
            for m2 in legal(mid):
                positions.append(push(mid, m2).fen())
        out = self.rust("batch-legal", stdin="\n".join(positions) + "\n").splitlines()
        self.assertEqual(len(out), len(positions))
        for fen, line in zip(positions, out):
            py = sorted(map(uci, legal(Board.parse(fen))))
            self.assertEqual(py, line.split(" ") if line else [], fen)

    def test_perft_matches_python_oracle(self):
        self.assertEqual(self.rust("perft", START, "1").strip(), "20")
        self.assertEqual(self.rust("perft", START, "2").strip(), "400")
        self.assertEqual(self.rust("perft", START, "3").strip(), "8902")
        self.assertEqual(self.rust("perft", KIWIPETE, "1").strip(), "48")
        self.assertEqual(self.rust("perft", KIWIPETE, "2").strip(), "2039")
        self.assertEqual(self.rust("perft", KIWIPETE, "3").strip(), "97862")
        self.assertEqual(perft(Board.parse(KIWIPETE), 3), 97862)
        for fen in SPECIAL_FENS[:8]:
            b = Board.parse(fen)
            for d in (1, 2):
                self.assertEqual(int(self.rust("perft", fen, str(d)).strip()), perft(b, d), (fen, d))

    def test_pins_evasion_passed_match(self):
        for fen in SPECIAL_FENS:
            b = Board.parse(fen)
            py_pins = {}
            for fr, ray in pins(b).items():
                py_pins[_sq(fr)] = ",".join(sorted(_sq(s) for s in ray))
            rs_pins = {}
            for line in self.rust("pins", fen).splitlines():
                fr, ray = line.split(":")
                rs_pins[fr] = ",".join(sorted(ray.split(",")))
            self.assertEqual(py_pins, rs_pins, fen)
            py_ev = ",".join(sorted(_sq(s) for s in evasion_mask(b)))
            rs_ev = ",".join(sorted(x for x in self.rust("evasion", fen).strip().split(",") if x))
            self.assertEqual(py_ev, rs_ev, fen)
            for i in range(64):
                self.assertEqual(
                    passed(b, i),
                    self.rust("passed", fen, _sq(i)).strip() == "true",
                    (fen, _sq(i)),
                )

    def test_parse_move_roundtrip_via_cli(self):
        # The CLI accepts UCI moves only through perft/legal output; check a promotion.
        fen = "8/P7/8/8/8/8/7p/K6k w - - 0 1"
        py = sorted(map(uci, legal(Board.parse(fen))))
        out = self.rust("legal", fen).splitlines()
        self.assertEqual(py, out)
        self.assertIn("a7a8q", out)
        self.assertEqual(parse_move("a7a8q")[2], "q")


if __name__ == "__main__":
    unittest.main()
