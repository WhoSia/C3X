"""Offline aggregator for C3X shard results (stdlib only, no engine, no network).

Reads the small JSONL shard files in research/active/sharded_runner/results/
(or files given with --inputs) and writes AGGREGATE_REPORT.json and
AGGREGATE_BRIEF.md into the output folder.

Checks
  1. Mode mixing is refused (FAIL_MODE_MIX, exit 1): every file and row must carry
     one mode, g1_strict or exploratory_unpatched. Missing or unknown modes and a
     summary/row mismatch are FAIL_SCHEMA.
  2. Duplicates: g1_strict is keyed by game_id, exploratory_unpatched by
     (game_id, engine_id). Repeats are reduced to the best status once and counted;
     two engines on the same game are agreement pairs, not duplicates.
  3. Missing cap (G1 F5): excluded / engine_error / parse_failure / missing_result
     above 5% of the sample voids a G1 sample (HOLD_F5, exit 1).
  4. g1_strict interim: at 360 games only the data-integrity check runs (row
     parsing, engine bench pin, duplicate game IDs, PGN metadata, block size); no
     efficacy number is printed before the final read. At 720 games the sample-size
     facts (refutations >= 150, silent rows vs the 84 stop rule) are listed; the
     sealed G1 result is still read once by the paper loop.
  5. exploratory_unpatched: Wilson 95% intervals, per-engine mistake share, engine
     agreement on shared (game_id, fen) positions and Top-K novel positions whose
     FEN is absent from the stored diagnostic rows.

Usage
    python research/active/sharded_runner/c3x_shard_aggregate.py
    python research/active/sharded_runner/c3x_shard_aggregate.py --results-dir DIR --top-k 10
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RESULTS_DIR = HERE / "results"
STORED_FILES = (
    ROOT / "research" / "active" / "dynamics" / "refutation_words_20261224.json",
    ROOT / "research" / "active" / "dynamics" / "silent_refutations_20261226.json",
)

VERSION = "1.0.0"
REPORT_SCHEMA = "c3x-shard-aggregate-v1"
MODE_G1 = "g1_strict"
MODE_EXPLORATORY = "exploratory_unpatched"
ALLOWED_MODES = frozenset({MODE_G1, MODE_EXPLORATORY})
DONE_STATUSES = frozenset({"ok", "no_refutation", "no_candidate"})
MISSING_STATUSES = frozenset({"engine_error", "parse_failure", "missing_result", "excluded"})
G1_BENCH = {"sf16": 2593605, "sf17": 2030154}
G1_BLOCK_SIZE, G1_BLOCKS, G1_TOTAL, G1_INTERIM = 60, 12, 720, 360
G1_MIN_REFUTATIONS, G1_SILENT_STOP = 150, 84
MISSING_CAP = 0.05
Z95 = 1.959964
REQUIRED_ROW_KEYS = ("schema", "mode", "game_id", "engine_id", "sha256", "bench", "depth", "status")


def wilson(k: int, n: int, z: float = Z95) -> list:
    """Wilson 95% interval [lo, hi] as fractions; n == 0 gives [0.0, 1.0]."""
    if n <= 0:
        return [0.0, 1.0]
    p = k / n
    denom = 1 + z * z / n
    mid = p + z * z / (2 * n)
    half = z * ((p * (1 - p) + z * z / (4 * n)) / n) ** 0.5
    return [round((mid - half) / denom, 4), round((mid + half) / denom, 4)]


def fen4(fen: str) -> str:
    """First four FEN fields (board, side, castling, en passant); '' for empty input."""
    parts = str(fen or "").split()
    return " ".join(parts[:4]) if len(parts) >= 4 else ""


def read_jsonl(path: Path) -> tuple:
    """Read one JSONL file; return (rows, errors) where errors list bad line numbers."""
    rows, errors = [], []
    for number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            doc = json.loads(line)
        except ValueError as exc:
            errors.append(f"{Path(path).name}:{number}: {exc}")
            continue
        if isinstance(doc, dict):
            rows.append(doc)
        else:
            errors.append(f"{Path(path).name}:{number}: not a JSON object")
    return rows, errors


def find_inputs(results_dir: Path | None, inputs: list) -> list:
    """JSONL files from --inputs, else every *.jsonl in results_dir."""
    if inputs:
        return [Path(p) for p in inputs]
    if results_dir is None:
        results_dir = RESULTS_DIR
    return sorted(Path(results_dir).glob("*.jsonl"))


def load_files(paths: list) -> tuple:
    """Load rows, sidecar summaries and sidecar names for every JSONL input."""
    files, parse_errors = [], []
    for path in paths:
        rows, errors = read_jsonl(path)
        parse_errors += errors
        sidecar_path = path.with_name(path.stem + "_summary.json")
        sidecar = None
        if sidecar_path.is_file():
            try:
                sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
            except ValueError as exc:
                parse_errors.append(f"{sidecar_path.name}: {exc}")
        files.append({"path": path, "rows": rows, "sidecar": sidecar})
    return files, parse_errors


def _mode_problems(entry: dict) -> tuple:
    """Return (modes set, problems list) for one loaded file."""
    allowed = frozenset(ALLOWED_MODES)
    modes, problems = set(), []
    declared = None
    if isinstance(entry["sidecar"], dict):
        declared = entry["sidecar"].get("mode")
        if declared not in allowed:
            problems.append(f"{entry['path'].name}: summary mode {declared!r} is not allowed")
    for row in entry["rows"]:
        mode = row.get("mode")
        if mode not in allowed:
            problems.append(f"{entry['path'].name}: row mode {mode!r} is not allowed (game_id={row.get('game_id')})")
            continue
        if declared and mode != declared:
            problems.append(f"{entry['path'].name}: row mode {mode} differs from summary mode {declared}")
        modes.add(mode)
    return modes, problems


def check_modes(files: list) -> dict:
    """Mode check across all files: one allowed mode only, else FAIL_CLOSED."""
    modes, problems = set(), []
    for entry in files:
        found, issues = _mode_problems(entry)
        modes |= found
        problems += issues
    if problems:
        return {"status": "FAIL_SCHEMA", "modes": sorted(modes), "problems": problems[:50]}
    if len(modes) > 1:
        return {"status": "FAIL_MODE_MIX", "modes": sorted(modes),
                "problems": ["inputs mix modes: " + ", ".join(sorted(modes))]}
    if not modes:
        return {"status": "FAIL_SCHEMA", "modes": [], "problems": ["no rows found"]}
    return {"status": "OK", "modes": sorted(modes), "problems": []}


def _row_key(row: dict, mode: str) -> tuple:
    """Duplicate/identity key: game_id for G1, (game_id, engine_id) for exploratory."""
    if mode == MODE_G1:
        return (row.get("game_id", ""),)
    return (row.get("game_id", ""), row.get("engine_id", ""))


def _row_rank(row: dict) -> int:
    """3 for ok, 2 for a valid non-ok outcome, 1 for a missing/error row."""
    status = row.get("status")
    if status == "ok":
        return 3
    return 2 if status in DONE_STATUSES else 1


def dedupe_rows(rows: list, mode: str) -> dict:
    """Reduce repeated keys to the best row and report how many keys repeated."""
    best, counts = {}, {}
    for row in rows:
        key = _row_key(row, mode)
        counts[key] = counts.get(key, 0) + 1
        current = best.get(key)
        if current is None or _row_rank(row) > _row_rank(current):
            best[key] = row
    keys = list(best.keys())
    repeats = [key for key in keys if counts[key] > 1]
    return {"rows": [best[key] for key in keys], "dropped": len(rows) - len(best),
            "duplicate_count": len(repeats), "duplicate_keys": [list(k) for k in repeats[:20]]}


def _status_counts(rows: list) -> dict:
    """Count rows by status string."""
    counts = {}
    for row in rows:
        status = str(row.get("status", "unknown"))
        counts[status] = counts.get(status, 0) + 1
    return counts


def missing_summary(rows: list, mode: str) -> dict:
    """Count missing rows and compare their share with the 5% cap (G1 F5)."""
    counts = _status_counts(rows)
    total_games = len({r.get("game_id") for r in rows}) if mode == MODE_G1 else len(rows)
    missing = sum(counts.get(s, 0) for s in MISSING_STATUSES)
    share = round(missing / total_games, 4) if total_games else 0.0
    return {"total": total_games, "counts": counts, "missing": missing, "missing_share": share,
            "cap": MISSING_CAP, "cap_ok": share <= MISSING_CAP}


def _g1_bench_ok(row: dict) -> bool:
    """True when a G1 ok row carries both pins: bench, 64-hex SHA-256 and a passed move-block probe."""
    engines = row.get("engines") or {}
    sf16 = engines.get("sf16") or {}
    sf17 = engines.get("sf17") or {}
    stamps = (row.get("sha256"), sf16.get("sha256"), sf17.get("sha256"))
    return (sf16.get("bench") == G1_BENCH["sf16"] and sf17.get("bench") == G1_BENCH["sf17"]
            and row.get("bench") == G1_BENCH["sf16"] and all(len(str(s)) == 64 for s in stamps)
            and sf16.get("can_forbid") is True and sf17.get("can_forbid") is True)


def _g1_block_check(rows: list, games: int) -> tuple:
    """Check the 60-game block accounting; returns (ok, detail)."""
    blocks = {}
    for row in rows:
        block = row.get("block")
        blocks[block] = blocks.get(block, 0) + 1
    if blocks and None in blocks:
        return False, "row with block=None"
    over = sorted(b for b, n in blocks.items() if n > G1_BLOCK_SIZE)
    if over:
        return False, f"block over 60 games: {over}"
    if games in (G1_INTERIM, G1_TOTAL) and any(n != G1_BLOCK_SIZE for n in blocks.values()):
        return False, f"full sample needs 60 games per block: {sorted(blocks.items())}"
    if games == G1_TOTAL and len(blocks) != G1_BLOCKS:
        return False, f"final sample needs {G1_BLOCKS} blocks, got {len(blocks)}"
    return True, f"blocks={sorted(blocks.items())[:12]}"


def _check(name: str, ok: bool, detail) -> dict:
    """One named integrity check record."""
    return {"name": name, "ok": bool(ok), "detail": str(detail)[:300]}


def g1_integrity(rows: list, dedupe: dict, missing: dict) -> dict:
    """G1 data-integrity section; no efficacy number at the 360-game interim."""
    games = len({r.get("game_id") for r in rows})
    ok_rows = [r for r in rows if r.get("status") == "ok"]
    parse_ok = all(all(k in r for k in REQUIRED_ROW_KEYS) for r in rows)
    meta_ok = all(r.get("event") and r.get("white") and r.get("black") and r.get("result") for r in ok_rows)
    checks = [
        _check("row_parsing", parse_ok, f"rows={len(rows)} ok={len(ok_rows)}"),
        _check("engine_bench_pin", all(_g1_bench_ok(r) for r in ok_rows), f"ok_rows={len(ok_rows)}"),
        _check("duplicate_game_ids", dedupe["duplicate_count"] == 0, f"repeats={dedupe['duplicate_keys'][:5]}"),
        _check("pgn_metadata", meta_ok, f"checked={len(ok_rows)}"),
        _check("missing_cap", missing["cap_ok"], f"missing={missing['missing']}/{missing['total']} share={missing['missing_share']}"),
    ]
    block_ok, block_detail = _g1_block_check(rows, games)
    checks.append(_check("block_size", block_ok, block_detail))
    stage = "collecting"
    if games >= G1_TOTAL:
        stage = "final_720"
    elif games >= G1_INTERIM:
        stage = "interim_360"
    section = {
        "mode": MODE_G1, "stage": stage, "games": games,
        "integrity_pass": False, "checks": checks,
        "efficacy_look": "WITHHELD (G1 section 5: interim is a data-integrity check only)",
        "efficacy_metrics": "not computed here; the sealed G1 result is read once by the paper loop",
    }
    if stage == "final_720":
        silent = sum(1 for r in ok_rows if r.get("silent") is True)
        section["sample_size"] = {
            "refutations": len(ok_rows), "refutations_ge_150": len(ok_rows) >= G1_MIN_REFUTATIONS,
            "silent_rows": silent, "silent_stop_84_reached": silent >= G1_SILENT_STOP,
        }
        checks.append(_check("refutations_ge_150", len(ok_rows) >= G1_MIN_REFUTATIONS, f"refutations={len(ok_rows)}"))
    section["integrity_pass"] = all(c["ok"] for c in checks)
    return section


def _ci_block(k: int, n: int) -> dict:
    """{k, n, share, ci95} block used in every proportion report."""
    return {"k": k, "n": n, "share": round(k / n, 4) if n else None, "ci95": wilson(k, n)}


def _engine_block(items: list) -> dict:
    """Per-engine exploratory summary."""
    ok = [r for r in items if r.get("status") == "ok"]
    mistakes = sum(1 for r in ok if r.get("kind_exploratory") == "MISTAKE")
    losses = [float(r["loss_cp"]) for r in ok if isinstance(r.get("loss_cp"), (int, float))]
    first = ok[0] if ok else {}
    return {"rows": len(ok), "uci_name": first.get("uci_name"), "bench": first.get("bench"),
            "sha256": first.get("sha256"), "mistake_share": _ci_block(mistakes, len(ok)),
            "mean_loss_cp": round(sum(losses) / len(losses), 1) if losses else None}


def _agreement(ok: list) -> dict:
    """Cross-engine agreement on shared (game_id, fen4) positions and per-game position spread."""
    groups = {}
    for row in ok:
        key = (row.get("game_id"), fen4(row.get("fen", "")))
        if key[1]:
            groups.setdefault(key, []).append(row)
    multi = [g for g in groups.values() if len({r.get("engine_id") for r in g}) >= 2]
    same_best = sum(1 for g in multi if len({r.get("bestmove") for r in g}) == 1)
    same_kind = sum(1 for g in multi if len({r.get("kind_exploratory") for r in g}) == 1)
    disagree = [_disagreement(g) for g in multi if len({r.get("bestmove") for r in g}) > 1]
    disagree.sort(key=lambda d: -float(d["max_abs_loss_cp"] or 0))
    positions = {}
    for row in ok:
        positions.setdefault(row.get("game_id"), set()).add(fen4(row.get("fen", "")))
    return {"positions_multi_engine": len(multi), "bestmove_agree": _ci_block(same_best, len(multi)),
            "kind_agree": _ci_block(same_kind, len(multi)),
            "same_game_different_position": sum(1 for s in positions.values() if len(s) > 1),
            "disagreements_top": disagree[:10]}


def _disagreement(group: list) -> dict:
    """One disagreement record for positions where engines named different best moves."""
    engines = [{"engine_id": r.get("engine_id"), "bestmove": r.get("bestmove"), "loss_cp": r.get("loss_cp")} for r in group]
    losses = [abs(float(e["loss_cp"])) for e in engines if isinstance(e["loss_cp"], (int, float))]
    return {"game_id": group[0].get("game_id"), "fen": fen4(group[0].get("fen", "")), "ply": group[0].get("ply"),
            "max_abs_loss_cp": max(losses) if losses else 0, "engines": engines}


def _novel(ok: list, stored_fens: set, top_k: int) -> dict:
    """Novel positions (fen4 absent from stored diagnostic rows) and the Top-K by |loss_cp|."""
    novel = [r for r in ok if fen4(r.get("fen", "")) and fen4(r.get("fen", "")) not in stored_fens]
    ranked = sorted(novel, key=lambda r: (-abs(float(r.get("loss_cp") or 0)), str(r.get("game_id"))))[:top_k]
    top = [{"game_id": r.get("game_id"), "fen": fen4(r.get("fen", "")), "ply": r.get("ply"),
            "engine_id": r.get("engine_id"), "loss_cp": r.get("loss_cp"),
            "kind_exploratory": r.get("kind_exploratory"), "bestmove": r.get("bestmove")} for r in ranked]
    return {"stored_fens": len(stored_fens), "novel_rows": len(novel),
            "novel_share": _ci_block(len(novel), len(ok)), "top_k": top}


def _fens_of_rows(rows: list) -> set:
    """Set of fen4 strings of one stored diagnostic row list."""
    out = set()
    for row in rows:
        key = fen4(row.get("fen", ""))
        if key:
            out.add(key)
    return out


def load_stored_fens(paths: list) -> set:
    """Collect fen4 strings from the stored diagnostic JSON rows that exist."""
    fens = set()
    for path in paths:
        p = Path(path)
        if not p.is_file():
            continue
        doc = json.loads(p.read_text(encoding="utf-8"))
        fens |= _fens_of_rows(doc.get("rows", []))
    return fens


def exploratory_section(rows: list, stored_fens: set, missing: dict, top_k: int) -> dict:
    """Exploratory statistics: Wilson CIs, per-engine shares, agreement, novel Top-K."""
    ok = [r for r in rows if r.get("status") == "ok"]
    kinds = {}
    for row in ok:
        kind = str(row.get("kind_exploratory"))
        kinds[kind] = kinds.get(kind, 0) + 1
    losses = [float(r["loss_cp"]) for r in ok if isinstance(r.get("loss_cp"), (int, float))]
    by_engine = {}
    for row in ok:
        by_engine.setdefault(str(row.get("engine_id")), []).append(row)
    per_engine = {eid: _engine_block(items) for eid, items in sorted(by_engine.items())}
    return {
        "mode": MODE_EXPLORATORY,
        "rows_ok": len(ok),
        "kinds": kinds,
        "mistake_share": _ci_block(kinds.get("MISTAKE", 0), len(ok)),
        "mean_loss_cp": round(sum(losses) / len(losses), 1) if losses else None,
        "missing": missing,
        "per_engine": per_engine,
        "agreement": _agreement(ok),
        "novel": _novel(ok, stored_fens, top_k),
    }


def _pct(block: dict) -> str:
    """Format a {k, n, share, ci95} block as 'k/n = x% [lo, hi]'."""
    if not block["n"]:
        return "0/0"
    lo, hi = block["ci95"]
    return f"{block['k']}/{block['n']} = {100 * block['share']:.1f}% [{100 * lo:.1f}, {100 * hi:.1f}]"


def render_brief(report: dict) -> str:
    """Very short Markdown brief for quick reading (kept under ~25 lines)."""
    lines = [
        "# C3X shard aggregate brief",
        "",
        f"- status: **{report['status']}** (exit {report['exit_code']}) | mode: {report.get('mode') or 'mixed'} | {report['generated_at']}",
        f"- files: {report['totals']['files']} | rows read: {report['totals']['rows_read']} | unique: {report['totals']['rows_unique']} | duplicate keys: {report['totals']['duplicate_keys']}",
    ]
    if report["status"] in ("FAIL_MODE_MIX", "FAIL_SCHEMA"):
        lines.append("- problems: " + "; ".join(report["mode_check"]["problems"][:5]))
        return "\n".join(lines) + "\n"
    missing = report["missing"]
    lines.append(f"- missing: {missing['missing']}/{missing['total']} = {100 * missing['missing_share']:.1f}% (cap 5%: {'OK' if missing['cap_ok'] else 'FAIL'})")
    g1 = report.get("g1")
    if g1:
        lines.append(f"- g1_strict: stage={g1['stage']} games={g1['games']} integrity={g1['integrity_pass']} | efficacy look withheld")
        failed = [c["name"] for c in g1["checks"] if not c["ok"]]
        lines.append("- checks: " + ("all pass" if not failed else "FAIL: " + ", ".join(failed)))
        sample = g1.get("sample_size")
        if sample:
            lines.append(f"- sample size: refutations={sample['refutations']} (>=150: {sample['refutations_ge_150']}), silent={sample['silent_rows']} (stop 84 reached: {sample['silent_stop_84_reached']})")
    exp = report.get("exploratory")
    if exp:
        lines.append(f"- exploratory_unpatched: ok rows={exp['rows_ok']} | MISTAKE {_pct(exp['mistake_share'])} | mean loss {exp['mean_loss_cp']} cp")
        for eid, block in exp["per_engine"].items():
            lines.append(f"- engine {eid}: rows={block['rows']} MISTAKE {_pct(block['mistake_share'])} mean loss {block['mean_loss_cp']} cp")
        agree = exp["agreement"]
        lines.append(f"- agreement ({agree['positions_multi_engine']} shared positions): bestmove {_pct(agree['bestmove_agree'])} | kind {_pct(agree['kind_agree'])} | same game other position {agree['same_game_different_position']}")
        novel = exp["novel"]
        lines.append(f"- novel positions: {novel['novel_rows']} ({_pct(novel['novel_share'])}) vs {novel['stored_fens']} stored FENs")
        for item in novel["top_k"][:5]:
            lines.append(f"  - {item['game_id']} ply {item['ply']} {item['engine_id']} loss {item['loss_cp']} [{item['kind_exploratory']}] {item['bestmove']} | {item['fen']}")
    return "\n".join(lines) + "\n"


def build_report(results_dir, inputs: list, stored_paths: list, top_k: int) -> tuple:
    """Build (exit_code, report dict) from the input shard files."""
    paths = find_inputs(results_dir, inputs)
    files, parse_errors = load_files(paths)
    total_rows = sum(len(f["rows"]) for f in files)
    totals = {"files": len(files), "rows_read": total_rows, "rows_unique": total_rows, "duplicate_keys": 0}
    report = {
        "schema": REPORT_SCHEMA, "aggregator_version": VERSION,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "OK", "exit_code": 0, "mode": None, "inputs": [],
        "totals": totals, "parse_errors": parse_errors[:50], "mode_check": None,
        "duplicates": None, "missing": None, "g1": None, "exploratory": None,
    }
    if parse_errors or not files:
        report["mode_check"] = {"status": "FAIL_SCHEMA", "modes": [], "problems": parse_errors or ["no jsonl inputs"]}
        report["status"], report["exit_code"] = "FAIL_SCHEMA", 1
        return 1, report
    report["inputs"] = [{"file": f["path"].name, "rows": len(f["rows"])} for f in files]
    mode_check = check_modes(files)
    report["mode_check"] = mode_check
    if mode_check["status"] != "OK":
        report["status"], report["exit_code"] = mode_check["status"], 1
        return 1, report
    mode = mode_check["modes"][0]
    report["mode"] = mode
    rows = [row for f in files for row in f["rows"]]
    dedupe = dedupe_rows(rows, mode)
    missing = missing_summary(dedupe["rows"], mode)
    totals["rows_unique"] = len(dedupe["rows"])
    totals["duplicate_keys"] = dedupe["duplicate_count"]
    report["duplicates"] = {"dropped": dedupe["dropped"], "duplicate_keys": dedupe["duplicate_keys"]}
    report["missing"] = missing
    if mode == MODE_G1:
        section = g1_integrity(dedupe["rows"], dedupe, missing)
        report["g1"] = section
        if not missing["cap_ok"]:
            report["status"], report["exit_code"] = "HOLD_F5", 1
        elif not section["integrity_pass"]:
            report["status"], report["exit_code"] = "HOLD_INTEGRITY", 1
    else:
        report["exploratory"] = exploratory_section(dedupe["rows"], load_stored_fens(stored_paths), missing, top_k)
        if not missing["cap_ok"]:
            report["status"] = "WARN_MISSING_CAP"
    return report["exit_code"], report


def main(argv=None) -> int:
    """CLI: read shards, write AGGREGATE_REPORT.json and AGGREGATE_BRIEF.md, return exit code."""
    parser = argparse.ArgumentParser(description="Offline aggregator for C3X shard results (stdlib only).")
    parser.add_argument("--results-dir", default=str(RESULTS_DIR))
    parser.add_argument("--inputs", nargs="*", default=[])
    parser.add_argument("--out-dir", default="")
    parser.add_argument("--stored", nargs="*", default=[str(p) for p in STORED_FILES])
    parser.add_argument("--top-k", type=int, default=10)
    args = parser.parse_args(argv)
    out_dir = Path(args.out_dir) if args.out_dir else Path(args.results_dir) if not args.inputs else Path(args.inputs[0]).resolve().parent
    code, report = build_report(args.results_dir, args.inputs, args.stored, args.top_k)
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = out_dir / "AGGREGATE_REPORT.json"
    brief_path = out_dir / "AGGREGATE_BRIEF.md"
    brief = render_brief(report)
    report["outputs"] = {"report": str(report_path.name), "brief": str(brief_path.name)}
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    brief_path.write_text(brief, encoding="utf-8")
    print(brief)
    print(f"REPORT: {report_path}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
