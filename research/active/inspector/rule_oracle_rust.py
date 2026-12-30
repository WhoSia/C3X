"""Python-callable fast path to the Rust rule oracle (crates/c3x-rule-oracle).

The Python oracle harness/c3x_rule_oracle.py stays the authority. This adapter
runs the independent Rust binary for batch legal-move enumeration and perft;
callers must keep a Python-oracle parity check (tests/test_rule_oracle_rust_parity.py).
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
_BINARIES = (
    ROOT / "crates" / "c3x-rule-oracle" / "target" / "release" / "c3x-rule-oracle",
    ROOT / "crates" / "c3x-rule-oracle" / "target" / "x86_64-unknown-linux-musl" / "release" / "c3x-rule-oracle",
)


def binary() -> Path | None:
    env = os.environ.get("C3X_RULE_ORACLE_RS")
    if env and Path(env).is_file():
        return Path(env)
    for cand in _BINARIES:
        if cand.is_file():
            return cand
    return None


def _run(args: list[str], stdin: str | None = None) -> str:
    exe = binary()
    if exe is None:
        raise FileNotFoundError("c3x-rule-oracle binary not built")
    r = subprocess.run([str(exe), *args], input=stdin, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or "c3x-rule-oracle failed")
    return r.stdout


def batch_legal(fens: list[str]) -> list[list[str]]:
    """Sorted UCI legal move lists for each FEN (one per line, space separated)."""
    if not fens:
        return []
    out = _run(["batch-legal"], stdin="\n".join(fens) + "\n").splitlines()
    if len(out) != len(fens):
        raise RuntimeError("c3x-rule-oracle batch-legal line count mismatch")
    return [line.split(" ") if line else [] for line in out]


def batch_perft(fens: list[str], depth: int) -> list[int]:
    if not fens:
        return []
    out = _run(["batch-perft", str(depth)], stdin="\n".join(fens) + "\n").splitlines()
    if len(out) != len(fens):
        raise RuntimeError("c3x-rule-oracle batch-perft line count mismatch")
    return [int(x) for x in out]


def perft(fen: str, depth: int) -> int:
    return int(_run(["perft", fen, str(depth)]).strip())


if __name__ == "__main__":
    print(binary())
