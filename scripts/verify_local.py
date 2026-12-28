"""One local verification entrypoint. No installs, downloads, or Git mutation."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

def run(label, argv, *, capture=False, env=None):
    print("CHECK:", label, flush=True)
    p = subprocess.run(argv, cwd=ROOT, capture_output=capture, text=True, encoding="utf-8", errors="replace", env=env)
    if p.returncode:
        if capture:
            print(p.stderr, file=sys.stderr)
        raise RuntimeError(f"{label}: exit {p.returncode}")
    print("PASS:", label, flush=True)
    return p.stdout

def light(folder, pattern):
    """Test command of the smoke set, with numpy blocked.

    The repository workflow installs only python-chess. A smoke test that needs
    more must fail here too, not first on the server (2026-12-23).
    """
    code = "import sys, unittest; sys.modules['numpy'] = None; unittest.main(module=None, argv=['unittest', 'discover', *sys.argv[1:]])"
    return [sys.executable, "-c", code, "-s", folder, "-p", pattern, "-v"]


def verify(args):
    py = sys.executable
    cli = [py, "product/c3x_cli.py"]
    run("repository placement", [py, "scripts/check_repository.py"])
    run("breadth of the working state", [py, "scripts/check_breadth.py"])
    run("breadth gate tests", light("scripts", "test_check_breadth.py"))
    run("paper claim ledger tests", light("scripts/paper_mainline", "test_check_claim_ledger.py"))
    run("paper recount tests", light("scripts/paper_mainline", "test_reproduce.py"))
    run("paper claims against their reports", [py, "scripts/paper_mainline/check_claim_ledger.py"])
    run("CLI adapter fixture tests", light("product", "test_c3x_cli.py"))
    run("Archived evidence fixture tests", light("product", "test_c3x_evidence*.py"))
    run("Castling-rights edge-atlas tests", light("research/active/rule_state", "test_castling_*.py"))
    run("Annotated PGN intake tests", light("research/active/dynamics", "test_annotated_pgn_intake.py"))
    run("Right idea at the wrong moment tests", light("research/active/dynamics", "test_right_idea.py"))
    run("Better move survey tests", light("research/active/dynamics", "test_better_move_survey.py"))
    run("Refutation words tests", light("research/active/dynamics", "test_refutation_words.py"))
    run("Silent refutations tests", light("research/active/dynamics", "test_silent_refutations.py"))
    run("Sharded runner tests", light("research/active/sharded_runner", "test_c3x_shard_*.py"))
    run("4-axis and regression checks", light("research/active/c3x_4axis", "test_c3x_*.py"))
    run("Reply words tests", light("research/active/dynamics", "test_reply_words.py"))
    run("Only reply tests", light("research/active/dynamics", "test_only_reply.py"))
    run("Half right tests", light("research/active/dynamics", "test_half_right.py"))
    run("Old threat tests", light("research/active/dynamics", "test_old_threat.py"))
    run("Wrong worry tests", light("research/active/dynamics", "test_wrong_worry.py"))
    result = json.loads(run("rule-only CLI process", cli + ["legal", "--fen", FEN], capture=True))
    moves = result.get("legal_moves")
    if not isinstance(moves, list) or len(moves) != 20 or "e2e4" not in {m["uci"] for m in moves}:
        raise RuntimeError("starting-position legal move contract")
    if args.mode == "smoke":
        # Fake-engine contract tests; no Stockfish binary is required.
        run("native rule-state dispatcher contract tests", light("product", "test_c3x_rule_state_experiment.py"))
        return
    run("product Python regression", [py, "-m", "unittest", "discover", "-s", "product", "-p", "test_c3x_*.py", "-v"])
    run("Solved pawn endings (needs numpy)", [py, "-m", "unittest", "discover", "-s", "research/active/rule_state", "-p", "test_kpk_*.py", "-v"])
    # Inspector reconstruction suite. The SF16 make_index differential test
    # runs only with C3X_SF16_SRC pointing at pinned source; otherwise skip = HOLD.
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(ROOT), str(ROOT / "product"), os.environ.get("PYTHONPATH", "")]))
    run("NNUE/inspector reconstruction regression", [py, "-m", "unittest", "discover", "-s", "research/active/inspector", "-p", "test_*.py", "-v"], env=env)
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Node.js missing: JavaScript regression HOLD")
    run("JavaScript syntax", [node, "--check", "product/c3x_assistant.js"])
    run("JavaScript syntax (story)", [node, "--check", "product/c3x_story.js"])
    run("JavaScript regression", [node, "--test", "product/test_c3x_study_store.cjs", "product/test_c3x_review_brief.cjs", "product/test_c3x_recall.cjs", "product/test_c3x_story.cjs"])
    if args.mode == "native":
        binary = Path(args.stockfish).expanduser().resolve()
        if not binary.is_file():
            raise RuntimeError("native binary missing")
        flags = ["--stockfish", str(binary), "--evaluation-mode", args.evaluation_mode]
        if args.nnue_file:
            flags += ["--nnue-file", str(Path(args.nnue_file).expanduser().resolve())]
        result = json.loads(run("native CLI reply probe", cli + flags + ["probe", "--fen", FEN, "--candidate", "e2e4", "--reply", "e7e5"], capture=True))
        if result.get("schema") != "c3x-reply-probe-v1" or result.get("line", {}).get("uci", [])[:2] != ["e2e4", "e7e5"] or not result.get("evidence_id", "").startswith("sha256:"):
            raise RuntimeError("native reply evidence contract")

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode", choices=("smoke", "full", "native"), default="smoke")
    p.add_argument("--stockfish")
    p.add_argument("--evaluation-mode", choices=("classical", "nnue"), default="classical")
    p.add_argument("--nnue-file")
    a = p.parse_args(argv)
    if a.mode == "native" and not a.stockfish:
        p.error("native mode needs --stockfish")
    if a.mode == "native" and a.evaluation_mode == "nnue" and not a.nnue_file:
        p.error("nnue mode needs --nnue-file")
    try:
        verify(a)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        print("VERIFY HOLD/FAIL:", exc, file=sys.stderr)
        return 1
    print("VERIFY PASS:", a.mode, "(selected checks only; optional tests may skip)")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
