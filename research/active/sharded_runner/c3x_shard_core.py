"""C3X sharded runner core: repo-native shard selection and per-game engine rows.

Called by C3X_SHARD_RUNNER.ps1 (Windows PowerShell 5.1) or run directly:

    python research/active/sharded_runner/c3x_shard_core.py plan --mode exploratory --pgn GAMES.pgn
    python research/active/sharded_runner/c3x_shard_core.py run  --mode exploratory --pgn GAMES.pgn --resume

Modes
    g1_strict              patched Stockfish 16 (bench 2,593,605) and patched Stockfish 17.1
                           (bench 2,030,154) only. Any bench or SHA-256 pin mismatch fails
                           closed before the first game (G1_PREREGISTRATION section 2).
                           One refutation per game: refutation_words.refutation, .ask with
                           the patched SF16, then the SF17.1 re-ask of silent rows only.
    exploratory_unpatched  unpatched engines (Stockfish 19, dev-20261226, ...). Every row
                           stamps mode=exploratory_unpatched, the actual uci name, binary
                           SHA-256 and bench. These rows never enter G1 statistics, and an
                           engine whose bench equals a G1 pin is refused in this mode.

Outputs (default research/active/sharded_runner/results/):
    <mode>_<part>[_<engine>].jsonl          one row per game, appended as games finish
    <mode>_<part>[_<engine>]_summary.json   small summary (a few KB)
    part = shard_<nn>_of_<mm> or blocks_<aa>-<bb> (1-based 60-game blocks)

Raw logs and scratch files stay in the gitignored tmp/shard_runner/ folder.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RESULTS_DIR = HERE / "results"
TMP_DIR = ROOT / "tmp" / "shard_runner"

VERSION = "1.0.0"
ROW_SCHEMA = "c3x-shard-row-v1"
SUMMARY_SCHEMA = "c3x-shard-summary-v1"
PLAN_SCHEMA = "c3x-shard-plan-v1"

MODE_G1 = "g1_strict"
MODE_EXPLORATORY = "exploratory_unpatched"
MODE_ALIASES = {
    "g1_strict": MODE_G1,
    "g1": MODE_G1,
    "exploratory": MODE_EXPLORATORY,
    "exploratory_unpatched": MODE_EXPLORATORY,
}

G1_BENCH = {"sf16": 2593605, "sf17": 2030154}
G1_BINARY_SHA256 = {"sf16": "320769e0d1d29e95200fb8d0d295a9241de1377fd9e8d08dd4e3a755fdea9fee", "sf17": None}
G1_DEPTHS = [18, 19, 20]
G1_BLOCK_SIZE = 60
G1_BLOCKS = 12
G1_TOTAL_GAMES = 720
G1_INTERIM_GAMES = 360
G1_SILENT_STOP = 84
MISSING_CAP = 0.05
MIN_PLIES = 30
SEED = "C3X-sharded-runner-20261227"
MISSING_STATUSES = ("engine_error", "parse_failure", "missing_result", "excluded")
DONE_STATUSES = ("ok", "no_refutation", "no_candidate")
NODES_RE = re.compile(r"Nodes searched\s*:\s*(\d+)")
HOME_WIN_RE = re.compile(r"[A-Za-z]:\\Users\\[^\\]+", re.IGNORECASE)
HOME_POSIX_RE = re.compile(r"/(?:home|Users)/[^/]+")

sys.path[:0] = [str(ROOT), str(ROOT / "product"), str(ROOT / "research" / "active" / "dynamics")]


class PinError(RuntimeError):
    """A G1 bench or SHA-256 pin failed, or a G1 engine was offered to exploratory mode."""


@dataclass
class EngineSpec:
    """One engine slot: role, display id, executable, extra args and pins."""

    role: str
    engine_id: str
    path: str
    args: list = field(default_factory=list)
    expected_sha256: str = ""
    expected_bench: int | None = None


@dataclass
class RunSpec:
    """Everything one shard invocation needs; built once from the CLI arguments."""

    mode: str
    pgn: Path
    results_dir: Path = RESULTS_DIR
    shard_index: int = 0
    shard_count: int = 1
    block_start: int = 0
    block_end: int = 0
    exclude_file: Path | None = None
    threads: int = 1
    movetime_ms: int = 1500
    max_depth: int = 18
    resume: bool = False
    engines: list = field(default_factory=list)


def normalise_mode(value: str) -> str:
    """Map a CLI mode alias to the stored mode tag; unknown names raise ValueError."""
    key = (value or "").strip().lower()
    if key not in MODE_ALIASES:
        raise ValueError(f"UNKNOWN_MODE: {value!r}")
    return MODE_ALIASES[key]


def sha256_text(text: str) -> str:
    """SHA-256 hex digest of UTF-8 text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    """SHA-256 hex digest of a file, read in 1 MiB chunks."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        chunk = handle.read(1 << 20)
        while chunk:
            digest.update(chunk)
            chunk = handle.read(1 << 20)
    return digest.hexdigest()


def mask_home(text: str) -> str:
    """Replace the current user's home directory (and any /home|/Users path) by <USER_HOME>."""
    out = str(text)
    homes = []
    for value in (os.environ.get("USERPROFILE"), os.environ.get("HOME"), str(Path.home())):
        if value:
            homes.append(value.rstrip("\\/"))
    for home in sorted(set(homes), key=len, reverse=True):
        out = re.sub(re.escape(home), "<USER_HOME>", out, flags=re.IGNORECASE)
        out = re.sub(re.escape(home.replace("\\", "/")), "<USER_HOME>", out, flags=re.IGNORECASE)
    out = HOME_WIN_RE.sub("<USER_HOME>", out)
    return HOME_POSIX_RE.sub("<USER_HOME>", out)


def game_id_for(headers: dict, moves: list) -> str:
    """Stable 16-hex game id from colour names, date, result and the UCI move text."""
    canonical = "|".join(
        [
            str(headers.get("White", "")).strip().lower(),
            str(headers.get("Black", "")).strip().lower(),
            str(headers.get("Date", "")).strip(),
            str(headers.get("Result", "")).strip(),
            " ".join(moves),
        ]
    )
    return sha256_text(canonical)[:16]


def move_hash_for(moves: list) -> str:
    """SHA-256 of the UCI move text; the key used for duplicate and exclusion checks."""
    return sha256_text(" ".join(moves))


def _next_game(handle):
    """Read one PGN game from an open text handle; None at the end of file."""
    import chess.pgn

    return chess.pgn.read_game(handle)


def _extract_game(game):
    """Return (uci moves, headers) for a standard-start PGN game, or None when ineligible."""
    headers = dict(game.headers)
    if game.errors:
        return None
    if "FEN" in headers:
        return None
    if str(headers.get("Variant", "Standard")).strip() not in ("Standard", "Chess", ""):
        return None
    moves = [move.uci() for move in game.mainline_moves()]
    if len(moves) < MIN_PLIES:
        return None
    return moves, headers


def read_pgn(path: Path) -> tuple:
    """Parse a PGN file into game dicts plus parse statistics (see _extract_game rules)."""
    games = []
    seen = set()
    stats = {"parsed": 0, "kept": 0, "skipped": 0, "duplicate_moves": 0}
    with Path(path).open(encoding="latin-1", errors="replace") as handle:
        while True:
            game = _next_game(handle)
            if game is None:
                break
            stats["parsed"] += 1
            got = _extract_game(game)
            if got is None:
                stats["skipped"] += 1
                continue
            moves, headers = got
            move_hash = move_hash_for(moves)
            if move_hash in seen:
                stats["duplicate_moves"] += 1
                continue
            seen.add(move_hash)
            games.append(
                {
                    "game_id": game_id_for(headers, moves),
                    "move_hash": move_hash,
                    "event": str(headers.get("Event", "")).strip(),
                    "round": str(headers.get("Round", "")).strip(),
                    "white": str(headers.get("White", "")).strip(),
                    "black": str(headers.get("Black", "")).strip(),
                    "date": str(headers.get("Date", "")).strip(),
                    "result": str(headers.get("Result", "")).strip(),
                    "moves": moves,
                }
            )
    stats["kept"] = len(games)
    return games, stats


def _is_corus_2004_2010(game: dict) -> bool:
    """True for Corus / Wijk aan Zee games from 2004 to 2010 (the diagnostic sample)."""
    event = game.get("event", "").lower()
    if "corus" not in event and "wijk aan zee" not in event:
        return False
    year = str(game.get("date", ""))[:4]
    return year.isdigit() and 2004 <= int(year) <= 2010


def load_exclusions(path: Path | None) -> dict:
    """Load a c3x-exclusion-v1 file into sets of game_ids and move hashes."""
    out = {"game_ids": set(), "move_hashes": set()}
    if path is None:
        return out
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    out["game_ids"] = set(doc.get("game_ids") or [])
    out["move_hashes"] = set(doc.get("move_hashes") or [])
    return out


def exclude_games(games: list, exclusions: dict) -> tuple:
    """Drop Corus 2004-2010 and listed games; return (kept games, excluded records)."""
    ids = set(exclusions["game_ids"])
    hashes = set(exclusions["move_hashes"])
    kept, dropped = [], []
    for game in games:
        reason = ""
        if _is_corus_2004_2010(game):
            reason = "corus_2004_2010"
        elif game["game_id"] in ids or game["move_hash"] in hashes:
            reason = "exclusion_list"
        if reason:
            dropped.append({"game_id": game["game_id"], "event": game["event"], "reason": reason})
        else:
            kept.append(game)
    return kept, dropped


def validate_selection(spec: RunSpec) -> None:
    """Raise ValueError when the shard or block range cannot select a valid slice."""
    if spec.block_start or spec.block_end:
        if spec.block_start < 1 or spec.block_end < spec.block_start:
            raise ValueError("BLOCK_RANGE: need 1 <= BlockStart <= BlockEnd")
        if spec.mode == MODE_G1 and spec.block_end > G1_BLOCKS:
            raise ValueError(f"BLOCK_RANGE: g1_strict allows blocks 1..{G1_BLOCKS}")
        return
    if spec.shard_count < 1 or not 0 <= spec.shard_index < spec.shard_count:
        raise ValueError("SHARD_INDEX: need ShardCount >= 1 and 0 <= ShardIndex < ShardCount")


def select_games(games: list, spec: RunSpec) -> dict:
    """Pick the games of this shard; return games, block map and selection description."""
    validate_selection(spec)
    use_blocks = bool(spec.block_start or spec.block_end)
    selected, blocks = [], {}
    for index, game in enumerate(games):
        block = index // G1_BLOCK_SIZE + 1
        if use_blocks:
            hit = spec.block_start <= block <= spec.block_end
        else:
            hit = index % spec.shard_count == spec.shard_index
        if hit:
            selected.append(game)
            blocks[game["game_id"]] = block
    selection = {
        "kind": "blocks" if use_blocks else "modulo",
        "block_start": spec.block_start if use_blocks else None,
        "block_end": spec.block_end if use_blocks else None,
        "shard_index": None if use_blocks else spec.shard_index,
        "shard_count": None if use_blocks else spec.shard_count,
    }
    return {"games": selected, "blocks": blocks, "selection": selection}


def parse_uci_id(stdout: str) -> tuple:
    """Read `id name` and `id author` from UCI startup output."""
    name, author = "", ""
    for line in stdout.splitlines():
        if line.startswith("id name "):
            name = line[len("id name ") :].strip()
        elif line.startswith("id author "):
            author = line[len("id author ") :].strip()
    return name, author


def _parse_bench(text: str) -> int | None:
    """Extract the Stockfish bench node count, or None when absent."""
    match = NODES_RE.search(text or "")
    return int(match.group(1)) if match else None


def probe_engine(cfg: EngineSpec) -> dict:
    """Hash and identify one engine binary; run Stockfish `bench` when available."""
    import chess.engine  # noqa: F401  (ensures the dependency is declared)

    path = Path(cfg.path).expanduser()
    info = {
        "role": cfg.role,
        "engine_id": cfg.engine_id,
        "path": mask_home(str(path)),
        "args": [mask_home(str(a)) for a in cfg.args],
        "exists": path.is_file(),
        "sha256": "",
        "bytes": 0,
        "uci_name": "",
        "uci_author": "",
        "bench": None,
        "probe_ok": False,
        "error": "",
    }
    if not info["exists"]:
        info["error"] = "ENGINE_MISSING"
        return info
    info["sha256"] = sha256_file(path)
    info["bytes"] = path.stat().st_size
    command = [str(path), *cfg.args]
    try:
        run = subprocess.run(command, input="uci\nquit\n", capture_output=True, text=True, timeout=300, errors="replace")
        info["uci_name"], info["uci_author"] = parse_uci_id(run.stdout)
    except (OSError, subprocess.SubprocessError) as exc:
        info["error"] = f"UCI_PROBE_FAILED: {exc}"
        return info
    info["probe_ok"] = bool(info["uci_name"])
    if not info["probe_ok"]:
        info["error"] = "UCI_NAME_MISSING"
        return info
    if "stockfish" in info["uci_name"].lower():
        info["bench"] = _run_bench(command + ["bench"])
    if info["bench"] in G1_BENCH.values():
        info["can_forbid"] = _can_forbid(path)
    return info


def _can_forbid(path: Path) -> bool:
    """True when the binary removes blocked moves; bench cannot tell, the block is silent when unset."""
    import c3x_reason_check as R

    try:
        return R.capability(path.resolve())["pass"]
    except (OSError, subprocess.SubprocessError):
        return False


def _run_bench(command: list) -> int | None:
    """Run `<engine> bench` and return the node count; None when it fails."""
    try:
        run = subprocess.run(command, capture_output=True, text=True, timeout=600, errors="replace")
    except (OSError, subprocess.SubprocessError):
        return None
    return _parse_bench(run.stderr) or _parse_bench(run.stdout)


def check_gate(mode: str, probes: list, specs: list) -> list:
    """Return a list of pin problems; a non-empty list is a fail-closed stop."""
    problems = []
    by_role = {p["role"]: p for p in probes}
    configured = {s.role: s for s in specs}
    if mode == MODE_G1:
        for role in ("sf16", "sf17"):
            probe = by_role.get(role)
            problem = _g1_pin_problem(role, probe, configured.get(role))
            if problem:
                problems.append(problem)
        return problems
    for probe in probes:
        if not probe["probe_ok"]:
            problems.append(f"{probe['role']}: ENGINE_PROBE_FAILED ({probe['error'] or 'no uci name'})")
        elif probe["bench"] in G1_BENCH.values():
            problems.append(f"{probe['role']}: G1_PATCHED_ENGINE_IN_EXPLORATORY bench={probe['bench']}")
    return problems


def _g1_pin_problem(role: str, probe: dict | None, cfg: EngineSpec | None) -> str:
    """Describe why a g1_strict engine does not match its bench/SHA-256 pin, or '' if it does."""
    if probe is None or cfg is None:
        return f"{role}: ENGINE_NOT_CONFIGURED"
    if not probe["probe_ok"]:
        return f"{role}: ENGINE_PROBE_FAILED ({probe['error'] or 'no uci name'})"
    want_bench = G1_BENCH[role]
    if probe["bench"] != want_bench:
        return f"{role}: BENCH_MISMATCH got={probe['bench']} want={want_bench}"
    want_sha = cfg.expected_sha256 or ""
    if not want_sha:
        return f"{role}: SHA256_PIN_REQUIRED"
    if probe["sha256"] != want_sha:
        return f"{role}: SHA256_MISMATCH got={probe['sha256']} want={want_sha}"
    if probe.get("can_forbid") is not True:
        return f"{role}: CANNOT_FORBID (the move block is not in this binary)"
    return ""


def engine_stamp(probe: dict) -> dict:
    """Engine identity block copied into every row and summary."""
    return {
        "role": probe["role"],
        "engine_id": probe["engine_id"],
        "uci_name": probe["uci_name"],
        "uci_author": probe["uci_author"],
        "sha256": probe["sha256"],
        "bench": probe["bench"],
        "can_forbid": probe.get("can_forbid"),
        "path": probe["path"],
        "args": probe["args"],
    }


def output_stem(spec: RunSpec) -> str:
    """File stem shared by the rows JSONL and its summary JSON."""
    if spec.block_start or spec.block_end:
        part = f"blocks_{spec.block_start:02d}-{spec.block_end:02d}"
    else:
        part = f"shard_{spec.shard_index:02d}_of_{spec.shard_count:02d}"
    suffix = "" if spec.mode == MODE_G1 else "_" + re.sub(r"[^A-Za-z0-9.-]+", "-", spec.engines[0].engine_id)
    return f"{spec.mode}_{part}{suffix}"


def _ply_of_fen(moves: list, fen: str) -> int | None:
    """Index of the move after the position with this exact FEN, or None."""
    import chess

    board = chess.Board()
    for index, uci in enumerate(moves):
        if board.fen() == fen:
            return index
        board.push(chess.Move.from_uci(uci))
    return None


def _limit(depth: int, seconds: float):
    """chess.engine.Limit with an optional soft time cap in seconds."""
    import chess.engine

    return chess.engine.Limit(depth=depth, time=seconds if seconds > 0 else None)


def curve_capped(engine, board, moves: list, depth: int, seconds: float) -> dict:
    """{depth: (cp, line)} like c3x_move_idea.curve, with an optional movetime cap."""
    import chess.engine

    out = {}
    with engine.analysis(board, _limit(depth, seconds), root_moves=moves, game=object(), info=chess.engine.INFO_ALL) as stream:
        for info in stream:
            if info.get("score") is None or not info.get("pv") or info.get("depth") is None:
                continue
            if info.get("lowerbound") or info.get("upperbound"):
                continue
            cp = info["score"].pov(board.turn).score(mate_score=100000)
            out[info["depth"]] = (max(-1000, min(1000, cp)), [m.uci() for m in info["pv"]])
    last = None
    for d in range(1, depth + 1):
        last = out[d] = out.get(d, last)
    return out


def exploratory_kind(gaps: dict) -> str:
    """Exploratory label from the gap at the last depths: MISTAKE / INACCURACY / SOUND / HOLD."""
    values = list(gaps.values())
    if not values or None in values:
        return "HOLD"
    loss = -sum(values) / len(values)
    if max(values) <= -80:
        return "MISTAKE"
    return "INACCURACY" if loss > 40 else "SOUND"


def analyse_exploratory(make, game: dict, spec: RunSpec) -> dict:
    """One unpatched-engine row: first candidate by hash, then a capped deep comparison."""
    import chess
    import c3x_move_idea as M
    import refutation_words as RW

    candidates = RW.candidates(make, game["moves"])
    if not candidates:
        return {"status": "no_candidate", "ply": None, "fen": None, "candidate_count": 0}
    fen, uci = candidates[0]
    board = chess.Board(fen)
    move = chess.Move.from_uci(uci)
    seconds = spec.movetime_ms / 1000.0
    with make() as (engine, _):
        own = curve_capped(engine, board, [move], spec.max_depth, seconds)
        other = curve_capped(engine, board, M.rivals(board, move), spec.max_depth, seconds)
    top = spec.max_depth
    if not own.get(top) or not other.get(top):
        return {"status": "engine_error", "reason": "incomplete_search", "ply": _ply_of_fen(game["moves"], fen), "fen": fen}
    depths = list(range(max(1, top - 2), top + 1))
    gaps = {str(d): (own[d][0] - other[d][0] if own.get(d) and other.get(d) else None) for d in depths}
    kind = exploratory_kind(gaps)
    finite = [v for v in gaps.values() if v is not None]
    loss = round(-sum(finite) / len(finite), 1) if finite else None
    return {
        "status": "ok",
        "ply": _ply_of_fen(game["moves"], fen),
        "fen": fen,
        "played_uci": uci,
        "played_san": board.san(move),
        "depth": top,
        "depths": depths,
        "gap_cp": gaps,
        "loss_cp": loss,
        "kind_exploratory": kind,
        "score_cp": own[top][0],
        "best_cp": other[top][0],
        "bestmove": other[top][1][0],
        "best_pv": other[top][1][:8],
        "played_pv": own[top][1][:8],
        "candidate_count": len(candidates),
    }


def reask_sf17(make17, row: dict) -> dict:
    """SF17.1 re-ask of one silent first-pass row, mirroring silent_refutations_20261226."""
    import chess
    import c3x_game_story as S
    import c3x_reply_purpose as P
    import c3x_scene_facts as F

    board = chess.Board(row["fen"])
    dec = S.deepen(make17, board, row, correct=True)
    out = {
        "kind17": dec.get("kind"),
        "loss17": dec.get("loss_cp"),
        "late_gap17": dec.get("late_gap", {}),
        "line17": dec.get("deep_line", []),
        "x17_uci": None,
        "x17_ply": None,
        "x17_san": None,
        "old17": None,
        "purpose17": {"kind": None, "uci": None, "san": None, "link": None, "points": None, "tried": []},
        "ok": True,
    }
    oversight = dec.get("oversight")
    if not oversight:
        return out
    line17, ply = dec["deep_line"], oversight["ply"]
    at = S.play(board.copy(stack=False), line17[:ply])
    x = chess.Move.from_uci(oversight["uci"])
    purpose = P.purpose(make17, board, chess.Move.from_uci(row["move"]), line17, ply, dec["late_gap"], S.LATE)
    out.update({"x17_uci": oversight["uci"], "x17_ply": ply, "x17_san": oversight["san"],
                "old17": F.tell(at, x, F.motifs(at, x)), "purpose17": purpose})
    return out


def analyse_g1(make16, make17, game: dict, spec: RunSpec) -> dict:
    """One g1_strict row: refutation_words.refutation, .ask on SF16, SF17.1 re-ask if silent."""
    import refutation_words as RW

    found, mistakes = RW.refutation(make16, game["moves"])
    if found is None:
        return {"status": "no_refutation", "mistakes": mistakes, "ply": None, "fen": None}
    ask = RW.ask(make16, found)
    silent = (not ask["old"]) and ask["purpose"]["kind"] in (None, "TAKES")
    reask = reask_sf17(make17, found) if silent else None
    return {
        "status": "ok",
        "mistakes": mistakes,
        "ply": _ply_of_fen(game["moves"], found["fen"]),
        "fen": found["fen"],
        "played_uci": found["move"],
        "played_san": found["san"],
        "kind": found["kind"],
        "loss_cp": found["loss_cp"],
        "value_cp": found.get("value_cp"),
        "best_other": found.get("best_other"),
        "best_other_san": found.get("best_other_san"),
        "deep_line": found.get("deep_line", []),
        "late_gap": found.get("late_gap", {}),
        "oversight": found.get("oversight"),
        "ask": ask,
        "silent": silent,
        "reask17": reask,
    }


def base_row(game: dict, spec: RunSpec, selection: dict) -> dict:
    """Row fields shared by both modes: identity, PGN metadata, place in the shard."""
    return {
        "schema": ROW_SCHEMA,
        "runner_version": VERSION,
        "mode": spec.mode,
        "game_id": game["game_id"],
        "move_hash": game["move_hash"],
        "event": game["event"],
        "round": game["round"],
        "white": game["white"],
        "black": game["black"],
        "date": game["date"],
        "result": game["result"],
        "block": selection["blocks"].get(game["game_id"]),
        "selection": {k: selection["selection"][k] for k in ("kind", "shard_index", "shard_count", "block_start", "block_end")},
        "ply": None,
        "fen": None,
    }


def stamp_row(row: dict, mode: str, probes: list, spec: RunSpec) -> dict:
    """Add the mode-specific engine stamps and depth to a row."""
    primary = probes[0]
    row["engine_id"] = primary["engine_id"]
    row["uci_name"] = primary["uci_name"]
    row["sha256"] = primary["sha256"]
    row["bench"] = primary["bench"]
    row["engine_path"] = primary["path"]
    row["depth"] = 20 if mode == MODE_G1 else spec.max_depth
    if mode == MODE_G1:
        row["depths"] = list(G1_DEPTHS)
        row["engines"] = {"sf16": engine_stamp(probes[0]), "sf17": engine_stamp(probes[1])}
    else:
        row["depths"] = list(range(max(1, spec.max_depth - 2), spec.max_depth + 1))
        row["movetime_ms"] = spec.movetime_ms
        row["engines"] = {"primary": engine_stamp(primary)}
    return row


def resume_key(row: dict, mode: str) -> tuple:
    """Key that decides whether a game was already finished in the rows file."""
    return (row["game_id"],) if mode == MODE_G1 else (row["game_id"], row.get("engine_id", ""))


def load_rows(path: Path) -> list:
    """Read a rows JSONL file; missing file gives an empty list."""
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def _rewrite_without(path: Path, drop_keys: set) -> None:
    """Rewrite the rows file dropping rows whose resume key is in drop_keys."""
    rows = load_rows(path)
    kept = [r for r in rows if resume_key(r, r.get("mode", "")) not in drop_keys]
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in kept:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def make_session(probe: dict, spec: RunSpec):
    """Session factory compatible with c3x_reason_check.sessions: make(codes) -> context."""
    import chess.engine
    from c3x_explain_two_moves import evaluation_profile
    import c3x_reason_check as R

    if "stockfish" in probe["uci_name"].lower() and not probe["args"]:
        return R.sessions(probe["path_resolved"], evaluation_profile("engine-default", threads=spec.threads, hash_mib=64))

    @contextmanager
    def generic(codes=()):
        command = [probe["path_resolved"], *spec.engines[0].args]
        env = {**os.environ, "C3X_BLOCK": "", "C3X_BLOCK_MOVES": ",".join(codes), "C3X_BLOCK_FROM": "1"}
        engine = chess.engine.SimpleEngine.popen_uci(command, timeout=180, env=env)
        try:
            options = {}
            if "Threads" in engine.options:
                options["Threads"] = spec.threads
            if "Hash" in engine.options:
                options["Hash"] = 64
            if options:
                engine.configure(options)
            yield engine, {"uci_name": probe["uci_name"], "sha256": probe["sha256"]}
        finally:
            engine.quit()

    return generic


def _analyse_one(game: dict, spec: RunSpec, make16, make17) -> dict:
    """Run the mode analysis for one game; engine failures become engine_error rows."""
    try:
        if spec.mode == MODE_G1:
            return analyse_g1(make16, make17, game, spec)
        return analyse_exploratory(make16, game, spec)
    except (RuntimeError, ValueError, OSError, KeyError, TypeError) as exc:
        return {"status": "engine_error", "reason": f"{type(exc).__name__}: {str(exc)[:200]}"}


def _utc_now() -> str:
    """UTC timestamp in ISO-8601 seconds."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def summarise(spec: RunSpec, picked: dict, probes: list, rows: list, resume_stats: dict, started: str) -> dict:
    """Small summary written next to the rows file (a few KB)."""
    counts = {}
    for row in rows:
        status = row.get("status", "unknown")
        counts[status] = counts.get(status, 0) + 1
    missing = sum(counts.get(s, 0) for s in MISSING_STATUSES)
    total = len(rows)
    share = round(missing / total, 4) if total else 0.0
    engine = probes[0]
    return {
        "schema": SUMMARY_SCHEMA,
        "runner_version": VERSION,
        "mode": spec.mode,
        "selection": {k: getattr(spec, k) for k in ("shard_index", "shard_count", "block_start", "block_end")},
        "pgn": {"path": mask_home(str(spec.pgn)), "sha256": sha256_file(spec.pgn) if spec.pgn.is_file() else "", "bytes": spec.pgn.stat().st_size if spec.pgn.is_file() else 0, "parse": picked["parse_stats"]},
        "excluded": {"count": len(picked["excluded"]), "by_reason": _reason_counts(picked["excluded"])},
        "games_selected": resume_stats.get("selected", 0),
        "rows_total": total,
        "counts": counts,
        "missing": missing,
        "missing_share": share,
        "missing_cap_ok": share <= MISSING_CAP,
        "engines": [engine_stamp(p) for p in probes],
        "gate": {"mode": spec.mode, "passed": True, "bench_checked": engine["bench"] is not None,
                 "primary_engine_id": engine["engine_id"], "uci_name": engine["uci_name"],
                 "sha256": engine["sha256"], "bench": engine["bench"]},
        "resume": resume_stats,
        "started_at": started,
        "finished_at": _utc_now(),
        "note": ("g1_strict rows follow G1_PREREGISTRATION; no efficacy metric is computed here."
                 if spec.mode == MODE_G1 else
                 "exploratory_unpatched rows are widening data only and never enter G1 statistics."),
    }


def _reason_counts(excluded: list) -> dict:
    """Count excluded records by reason."""
    out = {}
    for item in excluded:
        out[item["reason"]] = out.get(item["reason"], 0) + 1
    return dict(sorted(out.items()))


def _resume_stats(rows: list, spec: RunSpec, selected: list) -> tuple:
    """Return (done key set, stats, keys to drop before retrying incomplete games)."""
    done = {resume_key(r, spec.mode) for r in rows if r.get("status") in DONE_STATUSES}
    retry = {resume_key(r, spec.mode) for r in rows if r.get("status") in MISSING_STATUSES}
    already = sum(1 for g in selected if _game_key(g, spec) in done)
    stats = {"selected": len(selected), "already_done": already, "new_rows": 0, "retried": len(retry)}
    return done, stats, retry


def _engine_specs(spec: RunSpec) -> list:
    """Return the engine specs in role order (sf16, sf17 for G1; primary for exploratory)."""
    if spec.mode == MODE_G1:
        wanted = ("sf16", "sf17")
        return [e for role in wanted for e in spec.engines if e.role == role]
    return [spec.engines[0]]


def _probe_all(spec: RunSpec) -> list:
    """Probe every configured engine and keep the resolved path for session creation."""
    probes = []
    for cfg in _engine_specs(spec):
        probe = probe_engine(cfg)
        probe["path_resolved"] = str(Path(cfg.path).expanduser().resolve()) if probe["exists"] else ""
        probes.append(probe)
    return probes


def _fail_closed(spec: RunSpec, problems: list, probes: list) -> int:
    """Print the gate failure as JSON on stderr and return exit code 2 (no rows written)."""
    payload = {"status": "FAIL_CLOSED", "mode": spec.mode, "problems": problems,
               "engines": [{k: p[k] for k in ("role", "engine_id", "uci_name", "bench", "sha256", "path")} for p in probes]}
    print(json.dumps(payload, ensure_ascii=False, indent=1), file=sys.stderr)
    return 2


def _load_plan_games(spec: RunSpec) -> dict:
    """Parse, exclude and select the games for one invocation."""
    games, parse_stats = read_pgn(spec.pgn)
    exclusions = load_exclusions(spec.exclude_file)
    kept, excluded = exclude_games(games, exclusions)
    picked = select_games(kept, spec)
    picked["parse_stats"] = parse_stats
    picked["excluded"] = excluded
    return picked


def cmd_plan(spec: RunSpec) -> int:
    """Print the dry-run plan JSON without running any engine search."""
    picked = _load_plan_games(spec)
    probes = _probe_all(spec)
    plan = {
        "schema": PLAN_SCHEMA,
        "runner_version": VERSION,
        "mode": spec.mode,
        "pgn": {"path": mask_home(str(spec.pgn)), "sha256": sha256_file(spec.pgn), "bytes": spec.pgn.stat().st_size},
        "parse": picked["parse_stats"],
        "excluded": {"count": len(picked["excluded"]), "by_reason": _reason_counts(picked["excluded"])},
        "selection": picked["selection"],
        "games_selected": len(picked["games"]),
        "first_game_ids": [g["game_id"] for g in picked["games"][:3]],
        "blocks_present": sorted({picked["blocks"][g["game_id"]] for g in picked["games"]}),
        "engines": [{k: p[k] for k in ("role", "engine_id", "uci_name", "sha256", "bench", "exists", "probe_ok", "path", "error")} for p in probes],
        "output_stem": output_stem(spec),
        "results_dir": mask_home(str(spec.results_dir)),
        "threads": spec.threads,
        "movetime_ms": spec.movetime_ms,
        "max_depth": spec.max_depth,
        "resume": spec.resume,
        "note": "bench and SHA-256 pins are re-verified at run time; a pin failure stops before game 1.",
    }
    print(json.dumps(plan, ensure_ascii=False, indent=1))
    return 0


def cmd_run(spec: RunSpec) -> int:
    """Probe, gate, then analyse the selected games and append rows; write the summary."""
    started = _utc_now()
    picked = _load_plan_games(spec)
    probes = _probe_all(spec)
    problems = check_gate(spec.mode, probes, _engine_specs(spec))
    if problems:
        return _fail_closed(spec, problems, probes)
    stem = output_stem(spec)
    out_dir = Path(spec.results_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    rows_path = out_dir / (stem + ".jsonl")
    summary_path = out_dir / (stem + "_summary.json")
    log_path = TMP_DIR / (stem + ".log")
    rows = load_rows(rows_path) if spec.resume else []
    if not spec.resume and rows_path.exists():
        rows_path.unlink()
    done, resume_stats, retry = _resume_stats(rows, spec, picked["games"])
    if spec.resume and retry:
        _rewrite_without(rows_path, retry)
        rows = load_rows(rows_path)
    todo = [g for g in picked["games"] if _game_key(g, spec) not in done]
    resume_stats["already_done"] = len(picked["games"]) - len(todo)
    makes = _make_factories(probes, spec)
    _run_games(spec, picked, todo, {"rows": rows_path, "log": log_path}, makes, probes)
    rows = load_rows(rows_path)
    resume_stats["new_rows"] = len(todo)
    summary = summarise(spec, picked, probes, rows, resume_stats, started)
    summary["outputs"] = {"rows_file": rows_path.name, "summary_file": summary_path.name,
                           "rows": mask_home(str(rows_path)), "summary": mask_home(str(summary_path)),
                           "raw_log": mask_home(str(log_path))}
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("mode", "rows_total", "counts", "missing_share", "missing_cap_ok", "selection", "outputs")}, ensure_ascii=False, indent=1))
    return 0


def _game_key(game: dict, spec: RunSpec) -> tuple:
    """Resume key of a game that has not run yet."""
    if spec.mode == MODE_G1:
        return (game["game_id"],)
    return (game["game_id"], spec.engines[0].engine_id)


def _make_factories(probes: list, spec: RunSpec) -> tuple:
    """(make16, make17) for g1_strict, or (make, None) for exploratory."""
    if spec.mode == MODE_G1:
        return make_session(probes[0], spec), make_session(probes[1], spec)
    return make_session(probes[0], spec), None


def _run_games(spec: RunSpec, picked: dict, todo: list, paths: dict, makes: tuple, probes: list) -> None:
    """Analyse todo games one by one, appending each row to JSONL and a line to the raw log."""
    make16, make17 = makes
    with paths["rows"].open("a", encoding="utf-8", newline="\n") as rows_handle, paths["log"].open("a", encoding="utf-8", newline="\n") as log_handle:
        for game in todo:
            tick = time.time()
            found = _analyse_one(game, spec, make16, make17)
            row = base_row(game, spec, picked)
            row.update(found)
            stamp_row(row, spec.mode, probes, spec)
            rows_handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            rows_handle.flush()
            log_handle.write(f"{_utc_now()} {game['game_id']} {row['status']} {time.time() - tick:.1f}s\n")
            log_handle.flush()


def _spec_from_args(args: argparse.Namespace) -> RunSpec:
    """Translate parsed CLI arguments into a RunSpec with EngineSpec entries."""
    mode = normalise_mode(args.mode)
    spec = RunSpec(
        mode=mode,
        pgn=Path(args.pgn),
        results_dir=Path(args.results_dir),
        shard_index=args.shard_index,
        shard_count=args.shard_count,
        block_start=args.block_start,
        block_end=args.block_end,
        exclude_file=Path(args.exclude_file) if args.exclude_file else None,
        threads=args.threads,
        movetime_ms=args.movetime_ms,
        max_depth=args.max_depth,
        resume=bool(getattr(args, "resume", False)),
    )
    if mode == MODE_G1:
        sf16 = EngineSpec("sf16", "SF16-patched", args.sf16 or "", [], args.sf16_sha256 or "", G1_BENCH["sf16"])
        sf17 = EngineSpec("sf17", "SF17.1-patched", args.sf17 or "", [], args.sf17_sha256 or "", G1_BENCH["sf17"])
        spec.engines = [sf16, sf17]
    else:
        primary = EngineSpec("primary", args.engine_id or "SF19", args.engine or "", list(args.engine_arg or []))
        spec.engines = [primary]
    return spec


def build_parser() -> argparse.ArgumentParser:
    """CLI parser with the plan and run subcommands."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("plan", "run"):
        add = sub.add_parser(name)
        add.add_argument("--mode", default="exploratory")
        add.add_argument("--pgn", required=True)
        add.add_argument("--results-dir", default=str(RESULTS_DIR))
        add.add_argument("--shard-index", type=int, default=0)
        add.add_argument("--shard-count", type=int, default=1)
        add.add_argument("--block-start", type=int, default=0)
        add.add_argument("--block-end", type=int, default=0)
        add.add_argument("--exclude-file", default="")
        add.add_argument("--threads", type=int, default=1)
        add.add_argument("--movetime-ms", type=int, default=1500)
        add.add_argument("--max-depth", type=int, default=18)
        add.add_argument("--engine-id", default="SF19")
        add.add_argument("--engine", default="")
        add.add_argument("--engine-arg", action="append", default=[])
        add.add_argument("--sf16", default="")
        add.add_argument("--sf17", default="")
        add.add_argument("--sf16-sha256", default=G1_BINARY_SHA256["sf16"])
        add.add_argument("--sf17-sha256", default="")
        if name == "run":
            add.add_argument("--resume", action="store_true")
    return parser


def main(argv=None) -> int:
    """Entry point: plan (no search) or run one shard; returns the process exit code."""
    args = build_parser().parse_args(argv)
    try:
        spec = _spec_from_args(args)
    except ValueError as exc:
        print(json.dumps({"status": "FAIL_CLOSED", "problems": [str(exc)]}), file=sys.stderr)
        return 2
    if not spec.pgn.is_file():
        print(json.dumps({"status": "FAIL_CLOSED", "problems": [f"PGN_MISSING: {mask_home(str(spec.pgn))}"]}), file=sys.stderr)
        return 2
    if args.command == "plan":
        return cmd_plan(spec)
    return cmd_run(spec)


if __name__ == "__main__":
    raise SystemExit(main())
