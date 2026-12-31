#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_anon_snapshot.py — build a single-commit anonymous snapshot of a C3X clone.

The snapshot is produced from the *working tree* of a read-only source clone (the
source repository is never modified and no remote is contacted):

  1. files matching the exclusion policy are left out
     (drafts, personal/internal instructions, workflow noise, internal work records);
  2. personal identifiers in the remaining text files are replaced
     (GitHub account name / noreply address, real name, Drive and Notion share links);
  3. README.md gets a short snapshot note and PREREGISTRATION.md is generated so that
     the manuscript's `anon-commit-1` ... `anon-commit-6` tokens resolve by file path,
     commit message and seal date without any original commit hash;
  4. a fresh git repository is initialised with ONE commit authored and committed by
     `Anonymous Authors <anon@example.invalid>` (unsigned, no remote);
  5. verification (--verify, and always before a non-dry build is delivered) fails
     closed unless: 1 commit, anonymous identity, no signature, no remote, required
     files present, excluded paths absent and the hard leak scan has 0 hits.

Usage:
  python3 build_anon_snapshot.py --source PATH --out PATH [--dry-run] [--verify]
                                  [--report REPORT.json] [--force]
  python3 build_anon_snapshot.py --out PATH --verify [--report REPORT.json]

Exit codes: 0 = pass, 1 = verification failed (fail-closed, output removed),
            2 = input / usage error.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

VERSION = "1.1.1"
TOOL = "build_anon_snapshot.py"
ANON_NAME = "Anonymous Authors"
ANON_EMAIL = "anon@example.invalid"
BRANCH = "main"
COMMIT_MSG = "Anonymized snapshot for double-blind review"

# --------------------------------------------------------------------------------------
# Exclusion policy: (category, pattern). A pattern ending in "/" is a directory prefix;
# other patterns are fnmatch globs where "*" may also match "/".
# --------------------------------------------------------------------------------------
EXCLUSIONS: list[tuple[str, str]] = [
    # A. draft / paper documents (leaks the manuscript title, Korean drafts, core numbers)
    ("paper_draft", "docs/research/PAPER_*.md"),
    ("paper_draft", "docs/research/paper_agentic_pilot_20261224/"),
    ("paper_draft", "docs/research/CURRENT_STATE.md"),
    ("paper_draft", "docs/research/RECAPTURE_RECOUNT_20261225.md"),
    ("paper_draft", "docs/reference/COMMENTARY_GUIDE.md"),
    ("paper_draft", "docs/reference/PAPER_MAINLINE_WORKFLOW.md"),
    ("paper_draft", "research/paper_mainline/mainline_claims.md"),
    ("paper_draft", "research/paper_mainline/tables/COUNTS.md"),
    # B. personal / internal agent instructions
    ("personal_internal", "CLAUDE.md"),
    ("personal_internal", "AGENTS.md"),
    ("personal_internal", ".claude/"),
    # C. workflow noise (CI workflows, git hooks, identity checks, internal runners)
    ("workflow_noise", ".github/"),
    ("workflow_noise", "c3x/workflow_templates/"),
    ("workflow_noise", "scripts/git-hooks/"),
    ("workflow_noise", "scripts/check_commit_identity.py"),
    ("workflow_noise", "scripts/test_check_commit_identity.py"),
    ("workflow_noise", "research/active/sharded_runner/"),
    ("workflow_noise", "research/active/writing_agentic/"),
    # The builder itself names every identifier pattern it scrubs; exclude it from the snapshot.
    ("workflow_noise", "scripts/paper_mainline/build_anon_snapshot.py"),
    # D. internal work documents and records (research memos, ontology/receipts, ledgers)
    ("internal_work_docs", "docs/research/"),
    ("internal_work_docs", "docs/reference/"),
    ("internal_work_docs", "docs/learner/"),
    ("internal_work_docs", "docs/archive/"),
    ("internal_work_docs", "docs/receipts/"),
    ("internal_work_docs", "docs/figures/"),
    ("internal_work_docs", "docs/*.md"),
    ("internal_work_docs", "docs/*.json"),
    ("internal_work_docs", "c3x/"),
    ("internal_work_docs", "receipts/"),
    ("internal_work_docs", "frozen/"),
    ("internal_work_docs", "evidence/"),
    ("internal_work_docs", "research/paper_mainline/claim_ledger.json"),
    ("internal_work_docs", "research/paper_mainline/loop/"),
]

# --------------------------------------------------------------------------------------
# Substitution policy: (id, regex, replacement), applied to UTF-8 text files only.
# Order matters (full GitHub identity strings before the bare account name).
# --------------------------------------------------------------------------------------
SUBSTITUTIONS: list[tuple[str, str, str]] = [
    ("github_noreply_identity", r"71053804\+WhoSia@users\.noreply\.github\.com", ANON_EMAIL),
    ("github_noreply_generic", r"[A-Za-z0-9._+-]+@users\.noreply\.github\.com", ANON_EMAIL),
    ("github_own_blob_sha_link",
     r"https?://github\.com/(?:WhoSia|anon)/C3X/blob/[0-9a-f]{7,40}/[^\s\"')\]<>\\]+",
     "https://example.invalid/withheld-source-blob-link"),
    ("github_own_actions_run_link",
     r"https?://github\.com/(?:WhoSia|anon)/C3X/actions/runs/\d+(?:/[^\s\"')\]<>\\]*)?",
     "https://example.invalid/withheld-ci-run-link"),
    ("known_orig_commit_b6a43cd1", r"b6a43cd1522d56d9ee3326ff466a669d8b3ad22e", "anon-pre-reorg-commit"),
    ("known_orig_run_42763551104", r"42763551104", "anon-run-r6-small-decoder"),
    ("github_repo_url", r"github\.com/WhoSia/C3X", "github.com/anon/C3X"),
    ("github_other_url", r"github\.com/WhoSia/", "github.com/anon/"),
    ("account_name", r"WhoSia", "anon"),
    ("git_display_name", r'OOZ OON" Kim', "anon"),
    ("name_kr_full", "김우준", "Anonymous"),
    ("name_kr", "우준", "Anonymous"),
    ("name_roman", r"Woojun|Woujun", "Anonymous"),
    ("drive_link", r"https?://(?:drive|docs)\.google\.com/[^\s\"')\]<>\\]+",
     "https://example.invalid/withheld-drive-link"),
    ("notion_link", r"https?://(?:app\.)?notion\.(?:com|so)/[^\s\"')\]<>\\]+",
     "https://example.invalid/withheld-notion-link"),
]

# Hard leak scan: every pattern must be 0 after substitution (fail-closed).
HARD_LEAKS: list[tuple[str, str]] = [
    ("whosia", r"whosia"),
    ("name_kr", r"우준|김우준"),
    ("kimwo", r"kimwo"),
    ("woojun_roman", r"woojun|woujun"),
    ("noreply", r"noreply"),
    ("school_email", r"csh-h\.gne|15c20@"),
    ("personal_email", r"colavoration|kimwoujun|@naver\.com"),
    ("orcid", r"0009-0003"),
    ("github_numeric_id", r"71053804"),
    ("git_display_name", r"OOZ OON"),
    ("windows_user_path", r"[A-Za-z]:\\\\Users\\\\|C:/Users/"),
    ("unix_home_path", r"/home/[A-Za-z0-9._-]+/"),
    ("github_own_blob_sha", r"github\.com/(?:WhoSia|anon)/C3X/blob/[0-9a-f]{7,40}"),
    ("github_own_actions_run", r"github\.com/(?:WhoSia|anon)/C3X/actions/runs/\d+"),
    ("known_orig_sha_b6a43cd1", r"b6a43cd1522d56d9ee3326ff466a669d8b3ad22e"),
    ("known_orig_run_42763551104", r"42763551104"),
]

# Informational patterns (reported, expected 0 after the link substitutions).
SOFT_PATTERNS: list[tuple[str, str]] = [
    ("drive_google_link", r"drive\.google\.com|docs\.google\.com"),
    ("notion_link", r"notion\.(?:com|so)"),
]

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}")
HEX40_RE = re.compile(r"\b[0-9a-f]{40}\b")

# Paper-relevant files that must exist in the snapshot (Appendix A paths + prereg record).
REQUIRED_FILES = [
    "PREREGISTRATION.md",
    "research/paper_mainline/manifest.json",
    "research/paper_mainline/reproduce.py",
    "research/paper_mainline/tables/ABLATION.md",
    "research/active/rule_state/recapture_recount.py",
    "research/active/rule_state/strong_control.py",
    "research/active/rule_state/two_lines.py",
    "research/active/rule_state/two_lines_171.py",
    "research/active/rule_state/second_engine.py",
    "research/active/rule_state/local_persistent_games.py",
    "research/active/rule_state/llm_reasons.py",
    "research/paper_mainline/table1_rerun.py",
    "research/paper_mainline/table1_rerun_20261231.json",
]

# The manuscript's anon-commit-1 ... anon-commit-6 tokens. No original commit hashes here:
# (token, role, files present in the snapshot, commit message, seal date KST).
PREREG_ROWS: list[tuple[str, str, list[str], str, str]] = [
    ("anon-commit-1", "Preregistered rule: recapture recount without recaptures",
     ["research/active/rule_state/recapture_recount.py",
      "research/active/rule_state/test_castling_recapture_recount.py"],
     "Preregister the recount of named reasons without recaptures", "2026-12-25 01:12 KST"),
    ("anon-commit-2", "Parent commit of anon-commit-1 (preregistered only-reply rule)",
     ["product/c3x_only_reply.py",
      "research/active/dynamics/only_reply.py",
      "research/active/dynamics/test_only_reply.py",
      "scripts/verify_local.py"],
     "Preregister whether only one reply punishes a mistake, and who finds it", "2026-12-25 01:09 KST"),
    ("anon-commit-3", "Preregistered rule: control as strong as the named move",
     ["research/active/rule_state/strong_control.py",
      "research/active/rule_state/test_castling_strong_control.py"],
     "Preregister a control as strong as the named move", "2026-12-24 18:47 KST"),
    ("anon-commit-4", "Preregistered rule: forbidding a move against the engine's two best lines",
     ["research/active/rule_state/two_lines.py",
      "research/active/rule_state/test_castling_two_lines.py",
      "research/active/rule_state/test_kpk_two_lines.py"],
     "Preregister forbidding a move against the engine's two best lines", "2026-12-24 13:15 KST"),
    ("anon-commit-5", "Preregistered rule: which rule carries over to Stockfish 17.1",
     ["research/active/rule_state/two_lines_171.py",
      "research/active/rule_state/test_castling_two_lines_171.py"],
     "Preregister which rule for a reason carries over to Stockfish 17.1", "2026-12-24 14:18 KST"),
    ("anon-commit-6", "Preregistered rule: second engine (Stockfish 17.1)",
     ["research/active/rule_state/second_engine.py",
      "research/active/rule_state/build_reason_engine_171.py",
      "research/active/rule_state/test_castling_second_engine.py"],
     "Preregister a test of the named reasons with Stockfish 17.1", "2026-12-23 20:26 KST"),
]

README_NOTE = (
    "\n> **Anonymous review snapshot.** This is a single anonymized commit for double-blind review. "
    "Internal working documents, CI workflows, ontology/receipt records, drafts and older evidence trees "
    "are omitted from this snapshot, so links below may point outside it. The sealed preregistration record "
    "is in `PREREGISTRATION.md` (the manuscript's `anon-commit-1` ... `anon-commit-6`).\n"
)


def now_iso() -> str:
    """Return the current local time as an ISO-8601 string."""
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_bytes(data: bytes) -> str:
    """Return the hex SHA-256 of bytes."""
    return hashlib.sha256(data).hexdigest()


def git(args: list[str], cwd: Path | str | None = None, env: dict[str, str] | None = None) -> str:
    """Run git and return stdout; raise RuntimeError with stderr on a nonzero exit."""
    proc = subprocess.run(["git", *args], cwd=str(cwd) if cwd else None, env=env,
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed ({proc.returncode}): {proc.stderr.strip()[:400]}")
    return proc.stdout


def classify_excluded(path: str) -> str | None:
    """Return the exclusion category for a repo-relative path, or None when included."""
    for category, pattern in EXCLUSIONS:
        if pattern.endswith("/"):
            base = pattern[:-1]
            if path == base or path.startswith(base + "/"):
                return category
        elif fnmatch.fnmatchcase(path, pattern):
            return category
    return None


def apply_substitutions(text: str) -> tuple[str, int]:
    """Apply the substitution policy to text and return (new_text, number_of_hits)."""
    hits = 0
    out = text
    for _sid, pattern, repl in SUBSTITUTIONS:
        out, n = re.subn(pattern, repl, out)
        hits += n
    return out, hits


def preregistration_markdown(present: set[str]) -> str:
    """Render PREREGISTRATION.md from PREREG_ROWS (paths + seal dates, no original hashes)."""
    lines = [
        "# Preregistration record — anonymized snapshot",
        "",
        "This repository is a single anonymized snapshot prepared for double-blind review. The",
        "original commit history was replaced by one commit, so original commit ids do not appear",
        "anywhere in this snapshot. The manuscript refers to six sealed records as",
        "`anon-commit-1` ... `anon-commit-6`; this file resolves each token by file path, commit",
        "message and seal date (Korea Standard Time, UTC+9).",
        "",
        "| Token | Record | Pre-registered files in this snapshot | Commit message | Sealed (KST) |",
        "|---|---|---|---|---|",
    ]
    for token, role, files, message, sealed in PREREG_ROWS:
        files_here = [f"`{p}`" for p in files if p in present]
        missing = [p for p in files if p not in present]
        cell = ", ".join(files_here) if files_here else "(files not retained in this snapshot)"
        if missing:
            cell += f" (internal record omitted: {len(missing)})"
        lines.append(f"| `{token}` | {role} | {cell} | {message} | {sealed} |")
    lines += [
        "",
        "Notes",
        "- Seal dates are the original record dates (KST) recorded before anonymization.",
        "- The snapshot's single commit carries a fixed date and the identity",
        "  `Anonymous Authors <anon@example.invalid>`; it is not signed.",
        "- `anon-commit-2` is the parent commit of `anon-commit-1`, the preregistered only-reply",
        "  rule (`only_reply.py`), and is listed above by its files, message and seal date. Its",
        "  internal working note (`docs/research/ONLY_REPLY_20261225.md`) is not retained in this",
        "  snapshot.",
        "- The original commit ids are deliberately not reproduced here; they were recorded in the",
        "  authors' internal blind-audit appendix only.",
        "",
    ]
    return "\n".join(lines)


def build_report_stub(mode: str) -> dict[str, Any]:
    """Create the report skeleton shared by dry-run and build modes."""
    return {"tool": TOOL, "version": VERSION, "generated_at": now_iso(), "mode": mode}


def build(source: Path, stage: Path, dry_run: bool) -> dict[str, Any]:
    """Copy included files, rewrite text, add PREREGISTRATION.md and make the single commit."""
    if not (source / ".git").exists():
        raise SystemExit(f"input error: --source is not a git repository: {source}")
    head = git(["-C", str(source), "rev-parse", "HEAD"]).strip()
    head_date = git(["-C", str(source), "show", "-s", "--format=%cI", "HEAD"]).strip()
    tracked = [f for f in git(["-C", str(source), "ls-files", "-z"]).split("\0") if f]

    included: list[str] = []
    excluded_by_cat: dict[str, list[str]] = {}
    for path in tracked:
        cat = classify_excluded(path)
        if cat:
            excluded_by_cat.setdefault(cat, []).append(path)
        else:
            included.append(path)

    stage.mkdir(parents=True, exist_ok=True)
    rewritten = 0
    sub_hits = 0
    binary_files = 0
    included_bytes = 0
    included_hash = hashlib.sha256()
    for path in included:
        src = source / path
        dst = stage / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        data = src.read_bytes()
        included_bytes += len(data)
        new_data = data
        if b"\x00" not in data[:8192]:
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                binary_files += 1
            else:
                text2, n = apply_substitutions(text)
                if n:
                    rewritten += 1
                    sub_hits += n
                    new_data = text2.encode("utf-8")
        else:
            binary_files += 1
        dst.write_bytes(new_data)
        try:
            os.chmod(dst, os.stat(src).st_mode & 0o777)
        except OSError:
            pass
        included_hash.update(path.encode("utf-8") + b"\0" + sha256_bytes(new_data).encode())

    # README snapshot note (after the first heading line), when README.md is included.
    present = set(included)
    if "README.md" in present:
        readme = stage / "README.md"
        text = readme.read_text(encoding="utf-8")
        lines = text.split("\n")
        insert_at = 1 if lines and lines[0].startswith("#") else 0
        lines.insert(insert_at, README_NOTE.rstrip("\n"))
        readme.write_text("\n".join(lines), encoding="utf-8")

    # PREREGISTRATION.md
    prereg = preregistration_markdown(present)
    (stage / "PREREGISTRATION.md").write_text(prereg, encoding="utf-8")

    # Single anonymous commit in a fresh repository (no source .git, no remote).
    git(["init", "-q", "-b", BRANCH], cwd=stage)
    git(["config", "--local", "gc.auto", "0"], cwd=stage)
    git(["add", "-A", "-f"], cwd=stage)
    env = os.environ.copy()
    env.update({
        "GIT_AUTHOR_NAME": ANON_NAME, "GIT_AUTHOR_EMAIL": ANON_EMAIL,
        "GIT_COMMITTER_NAME": ANON_NAME, "GIT_COMMITTER_EMAIL": ANON_EMAIL,
        "GIT_AUTHOR_DATE": head_date, "GIT_COMMITTER_DATE": head_date,
        "GIT_CONFIG_NOSYSTEM": "1",
    })
    git(["-c", "commit.gpgsign=false", "commit", "-q", "--no-verify", "-m", COMMIT_MSG], cwd=stage, env=env)
    commit_sha = git(["rev-parse", "HEAD"], cwd=stage).strip()

    top_counts: dict[str, int] = {"(root)": 1}  # PREREGISTRATION.md
    for path in included:
        top = path.split("/")[0] if "/" in path else "(root)"
        top_counts[top] = top_counts.get(top, 0) + 1

    return {
        "source": {"path": str(source), "head": head, "head_committer_date": head_date,
                   "tracked_files": len(tracked)},
        "policy": {
            "exclusion_rules": [[c, p] for c, p in EXCLUSIONS],
            "substitution_ids": [sid for sid, _p, _r in SUBSTITUTIONS],
            "hard_leak_patterns": [name for name, _p in HARD_LEAKS],
            "soft_patterns": [name for name, _p in SOFT_PATTERNS],
        },
        "result": {
            "included_files": len(included) + 1,  # + PREREGISTRATION.md
            "included_bytes": included_bytes + len(prereg.encode("utf-8")),
            "included_source_files": len(included),
            "rewritten_files": rewritten,
            "substitution_hits": sub_hits,
            "binary_files": binary_files,
            "included_tree_sha256": included_hash.hexdigest(),
            "excluded_files": sum(len(v) for v in excluded_by_cat.values()),
            "included_by_top_dir": dict(sorted(top_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
            "excluded_by_category": {
                cat: {"count": len(paths), "files": sorted(paths)}
                for cat, paths in sorted(excluded_by_cat.items())
            },
            "commit": {"sha": commit_sha, "message": COMMIT_MSG,
                       "author_name": ANON_NAME, "author_email": ANON_EMAIL,
                       "committer_name": ANON_NAME, "committer_email": ANON_EMAIL,
                       "date": head_date},
        },
    }


def scan_text_files(repo: Path, patterns: list[tuple[str, str]]) -> dict[str, Any]:
    """Scan every tracked file's content and path for the given regex patterns."""
    tracked = [f for f in git(["-C", str(repo), "ls-files", "-z"]).split("\0") if f]
    compiled = [(name, re.compile(pat, re.I)) for name, pat in patterns]
    hits: dict[str, int] = {name: 0 for name, _ in patterns}
    samples: list[dict[str, Any]] = []
    for path in tracked:
        file_hits = 0
        for name, rx in compiled:
            n = len(rx.findall(path))
            if n:
                hits[name] += n
                file_hits += n
                if len(samples) < 20:
                    samples.append({"pattern": name, "file": path, "where": "path"})
        try:
            raw = (repo / path).read_bytes()
        except OSError:
            continue
        if b"\x00" in raw[:8192]:
            continue
        text = raw.decode("utf-8", "ignore")
        for name, rx in compiled:
            for m in rx.finditer(text):
                hits[name] += 1
                file_hits += 1
                if len(samples) < 20:
                    line_no = text.count("\n", 0, m.start()) + 1
                    samples.append({"pattern": name, "file": path, "line": line_no,
                                    "excerpt": text[max(0, m.start() - 30):m.end() + 30]
                                    .replace("\n", " ")[:120]})
        if file_hits:
            continue
    total = sum(hits.values())
    return {"total": total, "by_pattern": {k: v for k, v in hits.items() if v},
            "samples": samples}


def verify_snapshot(repo: Path) -> dict[str, Any]:
    """Verify the snapshot; return {'all_ok': bool, 'checks': [...], ...}."""
    checks: list[dict[str, Any]] = []

    def chk(cid: str, ok: bool, detail: Any = None) -> None:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    count = int(git(["-C", str(repo), "rev-list", "--all", "--count"]).strip())
    chk("single_commit", count == 1, {"commits": count})

    ident_lines = git(["-C", str(repo), "log", "--all", "--format=%an|%ae|%cn|%ce"]).strip().splitlines()
    want_ident = f"{ANON_NAME}|{ANON_EMAIL}|{ANON_NAME}|{ANON_EMAIL}"
    chk("anonymous_author_committer", ident_lines == [want_ident], {"lines": ident_lines, "want": want_ident})

    refs = git(["-C", str(repo), "for-each-ref", "--format=%(refname)"]).strip().splitlines()
    chk("single_branch_ref", refs == [f"refs/heads/{BRANCH}"], {"refs": refs})

    commit_objects = ""
    for sha in git(["-C", str(repo), "rev-list", "--all"]).split():
        commit_objects += git(["-C", str(repo), "cat-file", "-p", sha])
    show = git(["-C", str(repo), "log", "--all", "--show-signature"]).strip()
    signed = ("gpgsig" in commit_objects) or ("gpg:" in show.lower()) or ("good signature" in show.lower())
    chk("no_commit_signature", not signed, {"gpgsig_header": "gpgsig" in commit_objects})

    remotes = git(["-C", str(repo), "remote", "-v"]).strip()
    chk("no_remote_configured", remotes == "", {"remotes": remotes})

    status = git(["-C", str(repo), "status", "--porcelain"]).strip()
    chk("worktree_clean", status == "", {"porcelain_lines": len(status.splitlines())})

    tracked = [f for f in git(["-C", str(repo), "ls-files", "-z"]).split("\0") if f]
    missing_required = [p for p in REQUIRED_FILES if p not in tracked or not (repo / p).is_file()]
    chk("required_files_present", not missing_required, {"missing": missing_required})

    prereg_path = repo / "PREREGISTRATION.md"
    prereg_text = prereg_path.read_text(encoding="utf-8") if prereg_path.is_file() else ""
    tokens_missing = [t for t in ("anon-commit-1", "anon-commit-2", "anon-commit-3",
                                  "anon-commit-4", "anon-commit-5", "anon-commit-6")
                      if t not in prereg_text]
    chk("preregistration_tokens_1_to_6", not tokens_missing, {"missing": tokens_missing})

    forbidden_dirs = [".github", ".claude"]
    present_forbidden = [d for d in forbidden_dirs if (repo / d).exists()]
    chk("workflow_dirs_absent", not present_forbidden, {"present": present_forbidden})

    # leak scan over file contents + paths
    hard = scan_text_files(repo, HARD_LEAKS)
    chk("hard_leak_zero", hard["total"] == 0, {"total": hard["total"], "by_pattern": hard["by_pattern"]})

    # leak scan over commit metadata (author/committer/message)
    meta_text = git(["-C", str(repo), "log", "--all", "--format=%an %ae %cn %ce %B"]) + "\n" + commit_objects
    meta_hits = {name: len(re.findall(pat, meta_text, re.I)) for name, pat in HARD_LEAKS}
    meta_total = sum(meta_hits.values())
    chk("commit_metadata_leak_zero", meta_total == 0,
        {"total": meta_total, "by_pattern": {k: v for k, v in meta_hits.items() if v}})

    soft = scan_text_files(repo, SOFT_PATTERNS)
    chk("share_link_zero", soft["total"] == 0, {"total": soft["total"], "by_pattern": soft["by_pattern"]})

    # informational: generic e-mails and 40-hex tokens left in the snapshot
    emails: dict[str, int] = {}
    hex_files = 0
    hex_total = 0
    for path in tracked:
        try:
            raw = (repo / path).read_bytes()
        except OSError:
            continue
        if b"\x00" in raw[:8192]:
            continue
        text = raw.decode("utf-8", "ignore")
        for m in EMAIL_RE.findall(text):
            emails[m.lower()] = emails.get(m.lower(), 0) + 1
        n = len(HEX40_RE.findall(text))
        if n:
            hex_files += 1
            hex_total += n
    info = {"email_like_tokens": dict(sorted(emails.items(), key=lambda kv: -kv[1])[:30]),
            "hex40_files": hex_files, "hex40_tokens": hex_total}

    return {
        "all_ok": all(c["ok"] for c in checks),
        "checks": checks,
        "hard_leak_scan": hard,
        "soft_link_scan": soft,
        "info": info,
        "tracked_files": len(tracked),
    }


def remaining_review_items(verify: dict[str, Any]) -> list[str]:
    """Return the human follow-up items that this script cannot close by itself."""
    items = [
        "새 익명 GitHub 빈 저장소를 익명 계정으로 만든다(원본을 fork하면 'forked from WhoSia/C3X' 표시가 남으니 fork 금지). 설명·topics는 비워 둔다.",
        "스냅샷 저장소에서 `git remote add origin <새 저장소 URL>` 후 `git push -u origin main` (가이드 1줄 명령).",
        "논문이 인용하는 작업 폴더 산출물(ten result files, `recount_d4.py`, `evidence/SHA256SUMS`, `cross_engine_20261227-043253.jsonl`/`_meta.json`, `fresh.json`)은 공개 원본 저장소에 없어 이 스냅샷에도 없다. Data and Code Availability 문장을 채우려면 익명 저장소에 함께 올리거나 문장을 수정해야 한다.",
        "푸시 뒤 GitHub API로 저장소 메타(owner 표시, description, topics, 공개 범위)와 커밋 1개·미서명 상태를 다시 확인한다.",
        "[VERIFY] #8: .tex의 `anon-commit-1`…`6`은 이 스냅샷의 `PREREGISTRATION.md`(경로·봉인 날짜)로 대응한다. 원 해시는 스냅샷에 없다.",
        "스냅샷은 단일 커밋이라 커밋 시각만으로는 '검색 전 사전 등록' 시점을 증명하지 못한다. 봉인 날짜(PREREGISTRATION.md) 기록을 별도 타임스탬프(예: OSF/Zenodo)로 보관할지 결정한다.",
        "스냅샷에는 40-hex 해시 토큰이 일부 남아 있다(대부분 업스트림 Stockfish·공개 데이터 커밋, 일부 파일 SHA). 필요하면 공개 전 `git grep`으로 추가 점검한다.",
    ]
    if verify.get("info", {}).get("hex40_tokens"):
        items.append(f"남은 40-hex 토큰: {verify['info']['hex40_tokens']}개 / {verify['info']['hex40_files']}파일(정보성, 위 항목).")
    if verify.get("soft_link_scan", {}).get("total"):
        items.append("Drive/Notion 링크가 남아 있다: verify의 share_link_zero 확인 필요.")
    return items


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    ap = argparse.ArgumentParser(prog=TOOL, description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", default=None, help="read-only clone of the source repository")
    ap.add_argument("--out", default=None, help="output directory for the snapshot repository")
    ap.add_argument("--dry-run", action="store_true",
                    help="build in a temporary directory, verify, delete it, leave --out untouched")
    ap.add_argument("--verify", action="store_true", help="run (and print) the verification gate")
    ap.add_argument("--report", default=None, help="write the JSON report to this path")
    ap.add_argument("--force", action="store_true", help="replace an existing --out directory")
    ap.add_argument("--version", action="version", version=f"{TOOL} {VERSION}")
    args = ap.parse_args(argv)

    report: dict[str, Any] = build_report_stub("verify-only")
    ok = False

    if args.source:
        source = Path(args.source).resolve()
        if not args.out and not args.dry_run:
            print("input error: --out is required unless --dry-run is set", file=sys.stderr)
            return 2
        if args.dry_run:
            report["mode"] = "dry-run"
            with tempfile.TemporaryDirectory(prefix="c3x_anon_snapshot_") as td:
                stage = Path(td) / "repo"
                built = build(source, stage, dry_run=True)
                report.update(built)
                v = verify_snapshot(stage)
                report["verify"] = v
                report["verify"]["remaining_review_items"] = remaining_review_items(v)
                report["result"]["snapshot_dir"] = "temporary directory (deleted after the dry-run)"
                ok = v["all_ok"]
        else:
            report["mode"] = "build"
            out = Path(args.out).resolve()
            if out.exists() and any(out.iterdir()):
                if not args.force:
                    print(f"input error: --out exists and is not empty: {out} (use --force)", file=sys.stderr)
                    return 2
                shutil.rmtree(out)
            stage = out.parent / (out.name + ".partial")
            if stage.exists():
                shutil.rmtree(stage)
            built = build(source, stage, dry_run=False)
            report.update(built)
            v = verify_snapshot(stage)
            report["verify"] = v
            report["verify"]["remaining_review_items"] = remaining_review_items(v)
            ok = v["all_ok"]
            if ok:
                stage.rename(out)
                report["result"]["snapshot_dir"] = str(out)
            else:
                shutil.rmtree(stage, ignore_errors=True)
                report["result"]["snapshot_dir"] = None
                report["result"]["removed_after_failed_verify"] = True
    elif args.verify and args.out:
        out = Path(args.out).resolve()
        if not (out / ".git").exists():
            print(f"input error: --out is not a snapshot repository: {out}", file=sys.stderr)
            return 2
        v = verify_snapshot(out)
        report["verify"] = v
        report["verify"]["remaining_review_items"] = remaining_review_items(v)
        report["result"] = {"snapshot_dir": str(out)}
        ok = v["all_ok"]
    else:
        ap.print_usage(sys.stderr)
        print("input error: give --source (with --out or --dry-run), or --out with --verify", file=sys.stderr)
        return 2

    report["all_ok"] = ok
    if args.report:
        Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    v = report["verify"]
    if "result" in report and report["result"].get("included_files") is not None:
        print(f"files: included={report['result']['included_files']} "
              f"({report['result']['included_bytes'] / 1e6:.2f} MB) excluded={report['result']['excluded_files']} "
              f"rewritten={report['result']['rewritten_files']}")
    if args.verify or not ok:
        for c in v["checks"]:
            print(("PASS " if c["ok"] else "FAIL ") + c["id"])
    print(f"hard_leak_hits={v['hard_leak_scan']['total']} soft_link_hits={v['soft_link_scan']['total']} "
          f"tracked_files={v['tracked_files']} all_ok={ok}")
    if report.get("result", {}).get("commit"):
        print("commit:", report["result"]["commit"]["sha"])
    if args.dry_run:
        print("dry-run: temporary snapshot directory deleted; nothing written to --out")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
