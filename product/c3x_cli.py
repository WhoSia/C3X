"""Offline CLI adapter for the shared ChessStudyHarness; no HTTP or MCP."""
import argparse
import json
import sys
from pathlib import Path

OPERATIONS = {
    "legal": "legal_moves", "analyze": "analyze_position",
    "compare": "compare_moves", "probe": "probe_reply",
    "plan": "study_plan", "study": "study_game",
}
MAX_INPUT = 1024 * 1024

def read_bytes(path):
    with Path(path).open("rb") as f:
        data = f.read(MAX_INPUT + 1)
    if len(data) > MAX_INPUT:
        raise ValueError("CLI_INPUT_TOO_LARGE")
    return data

def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stockfish", help="Existing local compatible Stockfish executable")
    p.add_argument("--evaluation-mode", choices=("classical", "nnue"), default="classical")
    p.add_argument("--nnue-file")
    p.add_argument("--maia-checkpoint")
    p.add_argument("--output", help="New UTF-8 JSON file; never overwrites")
    subs = p.add_subparsers(dest="operation", required=True)
    for name in OPERATIONS:
        s = subs.add_parser(name)
        if name == "study":
            s.add_argument("--pgn-file", required=True)
            s.add_argument("--side", choices=("white", "black", "both"), default="both")
            s.add_argument("--max-lessons", type=int, choices=range(1, 7), default=3)
            continue
        s.add_argument("--fen", required=True)
        s.add_argument("--history-file", help="UTF-8 JSON array of standard-start UCI moves")
        if name in ("compare", "probe", "analyze"):
            s.add_argument("--nodes", type=int, choices=(40000, 120000), default=40000)
        if name == "compare":
            s.add_argument("--candidate-a", required=True)
            s.add_argument("--candidate-b", required=True)
        if name in ("plan", "probe"):
            s.add_argument("--candidate", required=True)
        if name == "probe":
            s.add_argument("--reply", required=True)
        if name == "analyze":
            s.add_argument("--manual")
            s.add_argument("--elo", type=int, choices=(1200, 1800, 2400), default=1800)
            s.add_argument("--question", default="")
    from c3x_evidence_archive import KINDS
    evidence = subs.add_parser("evidence", help="Inspect pinned archived evidence without an engine")
    evidence.add_argument("--archive", required=True)
    evidence.add_argument("--exact-archive", help="Pinned exact Shapley receipt; requires --st-archive and --case")
    evidence.add_argument("--st-archive", help="Pinned order-two Shapley-Taylor receipt")
    evidence.add_argument("--lesson", action="store_true", help="Korean structured study card; requires --case")
    evidence.add_argument("--case", help="Unique hexadecimal case prefix (8-64 characters)")
    evidence.add_argument("--kind", choices=KINDS, default="all")
    evidence.add_argument("--offset", type=int, default=0)
    evidence.add_argument("--limit", type=int, default=20)
    for name, text in (("castling", "Does a move comparison depend on a castling right?"),
                       ("why", "Which concrete move explains why one candidate is better? Tested by forbidding it")):
        s = subs.add_parser(name, help=text + " Needs the engine from build_castling_engine.py")
        for flag in ("--fen", "--candidate-a", "--candidate-b"):
            s.add_argument(flag, required=True)
    ideas = subs.add_parser("ideas", help="Comment a game move by move: aim, how deep it looks good, what it overlooked. Needs the engine from build_castling_engine.py; about a second per move")
    ideas.add_argument("--pgn-file", required=True)
    ideas.add_argument("--side", choices=("white", "black", "both"), default="both")
    ideas.add_argument("--first-move", type=int, default=1)
    story = subs.add_parser("story", help="Tell a completed game as its decisive scenes. Needs the engine from build_castling_engine.py; one to three minutes per game")
    story.add_argument("--pgn-file", required=True)
    story.add_argument("--scenes", type=int, choices=range(1, 13), default=7)
    state = subs.add_parser("state-contrast", help="Compare castling rights and common continuations; optional imported search observations")
    state.add_argument("--input-file", required=True)
    return p

def request(args):
    if args.operation == "study":
        return dict(pgn=read_bytes(args.pgn_file).decode("utf-8-sig"),
                    side=args.side, max_lessons=args.max_lessons)
    out = dict(fen=args.fen)
    if args.history_file:
        history = json.loads(read_bytes(args.history_file).decode("utf-8-sig"))
        if not isinstance(history, list) or len(history) > 400 or any(not isinstance(u, str) or len(u) not in (4, 5) for u in history):
            raise ValueError("CLI_BAD_HISTORY")
        out["history"] = history
    for key in ("candidate_a", "candidate_b", "candidate", "reply", "nodes", "manual", "elo", "question"):
        value = getattr(args, key, None)
        if value is not None:
            out[key] = value
    return out

def native_harness(args):
    from c3x_harness import ChessStudyHarness
    if args.operation == "legal":
        # The legal use case deliberately does not acquire an engine session.
        return ChessStudyHarness(None)
    from c3x_runtime import build_application
    app, _ = build_application(args.stockfish, args.evaluation_mode, args.nnue_file,
                               maia_checkpoint=args.maia_checkpoint)
    return ChessStudyHarness(app)

def write_report(report, output, stdout):
    data = json.dumps(report, ensure_ascii=True, allow_nan=False, indent=2) + "\n"
    if output is None:
        stdout.write(data)
    else:
        # Serialize before creating the output and use exclusive creation.
        path = Path(output)
        with path.open("x", encoding="utf-8", newline="\n") as f:
            f.write(data)

def main(argv=None, *, factory=native_harness, stdout=None, stderr=None):
    p = parser()
    args = p.parse_args(argv)
    stdout = sys.stdout if stdout is None else stdout
    stderr = sys.stderr if stderr is None else stderr
    try:
        if args.operation not in ("legal", "evidence", "state-contrast") and not args.stockfish:
            raise ValueError("CLI_STOCKFISH_REQUIRED")
        if args.output and Path(args.output).exists():
            raise ValueError("CLI_OUTPUT_EXISTS")
        if args.operation == "evidence":
            from c3x_evidence_archive import load_archive, query
            if args.lesson and not args.case:
                raise ValueError("LESSON_CASE_REQUIRED")
            rows = load_archive(args.archive)
            result = query(rows, case=args.case, kind=args.kind,
                           offset=args.offset, limit=args.limit)
            if args.exact_archive or args.st_archive:
                if not (args.exact_archive and args.st_archive and args.case):
                    raise ValueError("ATTRIBUTION_CASE_AND_BOTH_RECEIPTS_REQUIRED")
                from c3x_evidence_attribution import extend, load
                result = extend(result, rows, load(args.exact_archive, "exact"), load(args.st_archive, "st"))
            if args.lesson:
                from c3x_reply_structure import lesson
                result = lesson(result)
        elif args.operation == "state-contrast":
            from c3x_state_contrast import analyze
            data = json.loads(read_bytes(args.input_file).decode("utf-8-sig"))
            required = {"fen", "rights_a", "rights_b", "lines", "candidates"}
            if not isinstance(data, dict) or not required <= set(data) or set(data) - (required | {"observed"}):
                raise ValueError("STATE_INPUT_FIELDS")
            result = analyze(**data)
        elif args.operation == "story":
            from c3x_game_story import tell_game
            result = tell_game(args.stockfish, read_bytes(args.pgn_file).decode("utf-8-sig"), args.scenes)
        elif args.operation == "ideas":
            from c3x_move_idea import annotate
            result = annotate(args.stockfish, read_bytes(args.pgn_file).decode("utf-8-sig"), args.side, args.first_move)
        elif args.operation in ("castling", "why"):
            if args.operation == "why":
                from c3x_reason_check import run
            else:
                from c3x_castling_claim import run
            result = run(args.stockfish, args.fen, [args.candidate_a, args.candidate_b])
        else:
            payload = request(args)
            harness = factory(args)
            result = getattr(harness, OPERATIONS[args.operation])(**payload)
        write_report(result, args.output, stdout)
        return 0
    except (ValueError, OSError, RuntimeError, TypeError, ImportError) as exc:
        stderr.write("C3X CLI: " + str(exc) + "\n")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
