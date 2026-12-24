"""Compare the paper's claim ledger with the reports it cites, by machine.

Preregistered 2026-12-24 (Claude) before the ledger exists. Paper mainline,
Stage 0 (docs/reference/PAPER_MAINLINE_WORKFLOW.md). Target: all seven, none
promoted. Learner sentence at stake: none; this guards what the paper may say.

Question: can the claims of the 47 dated reports (docs/research/*_2026MMDD.md
up to 20261224, without PAPER_*) be put into one table in which no number,
interval, control or label differs from its source?

research/paper_mainline/claim_ledger.json holds rows, contradictions and
waivers. Rules, each a failure when broken:
  REPORTS   every report of the snapshot has a row; every row names a report.
  QUOTES    each quote, n, interval, control and label is a verbatim piece of
            the report (line breaks, * and ` ignored, nothing else).
  NUMBERS   each number in a claim sentence stands in one of its quotes.
  CORE      at most five core rows; each has n, an interval, a control and a
            preregistration commit, and no failure label among its own labels.
  FAILURES  each failure label printed in a report is carried by a row of that
            report, or waived with a reason. Nothing negative may get lost.
  RELATION  a row that repeats or replaces another names an existing row; a
            withdrawn row names the report that withdrew it.
  CONFLICTS both sides are quoted; "resolved" needs a quoted deciding passage,
            "unresolved" needs a reason.
  HISTORY   a preregistration commit exists, touches the named runner, and is a
            proper ancestor of the commit in which the row's first quote first
            stood in the report. With shallow history this is a HOLD (exit 2),
            never a pass.
  TABLES    the tables in the Stage 0 report equal the ones rendered from the
            ledger (--render prints them).
Stop: a report whose numbers cannot be quoted is entered as it stands and
listed; the report is not edited. Rules do not change after the first full run;
a tool error is disclosed with its first result.

Tool error, disclosed: the first run (4d80f907, 67 rows) compared with the commit
that added the report file. That rejected S3, S4 and F9, whose sections were
added to an existing report after their own preregistration. The rule now looks
for the quote; it is stricter for all other rows. The snapshot was first found by
date; it is now a list, so that a new report of the same day does not break it.

Limits: a quoted number can still be the wrong number for the sentence, and a
report can be wrong. This checks transcription, not truth.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEDGER = ROOT / "research" / "paper_mainline" / "claim_ledger.json"
REPORT = ROOT / "docs" / "research" / "PAPER_STAGE0_EVIDENCE_LEDGER_20261224.md"
SIZE, MAX_CORE = 47, 5
CLASSES = ("core", "support", "duplicate", "failed", "none")
FAILURE = re.compile(r"\b(?:HOLD|INCONCLUSIVE|MIXED|PARTIAL|PARTLY|NOT_[A-Z_0-9]+|NO_[A-Z_]+|STORY_LOSES|BELOW_2CP|SINGLE_DEPTH_UNGATED|HOLD_[A-Z_]+)\b")
NUMBER = re.compile(r"(?<![A-Za-z\d.])\d[\d,]*(?:\.\d+)?")
NONE = "none stated"


def norm(text):
    return re.sub(r"\s+", " ", re.sub(r"^> ?", "", text, flags=re.M).replace("*", "").replace("`", "")).strip()


def numbers(text):
    return {x.rstrip(",").replace(",", "") for x in NUMBER.findall(text)}


def unlisted(folder, snapshot):
    """Dated reports outside the snapshot: named in the output, no failure."""
    return sorted(p.name for p in folder.glob("*_20??????.md") if not p.name.startswith("PAPER_") and p.name not in snapshot)


def problems(ledger, texts):
    """Every broken rule that needs no Git. texts: report name -> raw text."""
    out, plain = [], {k: norm(v) for k, v in texts.items()}
    rows, ids = ledger["rows"], [r["id"] for r in ledger["rows"]]
    out += [f"id used twice: {x}" for x in sorted({x for x in ids if ids.count(x) > 1})]
    out += [f"report without a row: {x}" for x in sorted(set(texts) - {r["report"] for r in rows})]

    def quoted(where, report, piece):
        if not norm(piece) or norm(piece) not in plain.get(report, ""):
            out.append(f"{where}: not in {report}: {piece!r}")

    for r in rows:
        i = r["id"]
        if r["class"] not in CLASSES or r["report"] not in texts:
            out.append(f"{i}: unknown class or report")
            continue
        for piece in r["quotes"] + r["labels"] + [r[k] for k in ("n", "ci", "control") if r[k] != NONE]:
            quoted(i, r["report"], piece)
        for x in sorted(numbers(r["claim"]) - set().union(*[numbers(norm(q)) for q in r["quotes"]] or [set()])):
            out.append(f"{i}: number {x} of the claim is in none of its quotes")
        if not r["quotes"] and r["class"] != "none":
            out.append(f"{i}: no quote")
        if r["class"] == "core":
            out += [f"{i}: core row without {k}" for k in ("n", "ci", "control", "prereg") if r[k] == NONE]
            if any(FAILURE.fullmatch(x) for x in r["labels"]):
                out.append(f"{i}: core row carries a failure label")
        if r["class"] == "duplicate" and not r["replaces_or_repeats"]:
            out.append(f"{i}: duplicate of nothing")
        out += [f"{i}: relation to unknown row {x}" for x in r["replaces_or_repeats"] if x not in ids or x == i]
        if r["withdrawn_by"] and r["withdrawn_by"] not in texts:
            out.append(f"{i}: withdrawn by unknown report {r['withdrawn_by']}")
    core = [r["id"] for r in rows if r["class"] == "core"]
    if not 1 <= len(core) <= MAX_CORE:
        out.append(f"{len(core)} core rows, limit {MAX_CORE}")
    for name in sorted(texts):
        carried = {x for r in rows if r["report"] == name for x in r["labels"]} | set(ledger["waived"].get(name, {}))
        out += [f"failure label lost: {x} in {name}" for x in sorted(set(FAILURE.findall(plain[name])) - carried)]
    out += [f"waiver without a reason: {n} {k}" for n, w in ledger["waived"].items() for k, v in w.items() if len(v) < 10]
    for c in ledger["contradictions"]:
        for side in ("a", "b"):
            quoted(c["id"], c[side]["report"], c[side]["quote"])
        if c["status"] not in ("resolved", "unresolved") or not c["reason"]:
            out.append(f"{c['id']}: needs status and reason")
        if c["status"] == "resolved":
            if c.get("decided_by"):
                quoted(c["id"], c["decided_by"]["report"], c["decided_by"]["quote"])
            else:
                out.append(f"{c['id']}: resolved by nothing")
    return out


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")


def first_stated(row):
    """The oldest commit whose version of the report holds the first quote."""
    path = f"docs/research/{row['report']}"
    for commit in reversed(git("log", "--format=%H", "--", path).stdout.split()):
        if norm(row["quotes"][0]) in norm(git("show", f"{commit}:{path}").stdout):
            return commit
    return None


def history(rows):
    """(problems, holds) about preregistration commits."""
    if git("rev-parse", "--is-shallow-repository").stdout.strip() != "false":
        return [], ["history is shallow or missing"]
    out = []
    for r in rows:
        if r["prereg"] == NONE:
            continue
        files = git("show", "--name-only", "--format=", r["prereg"])
        if files.returncode:
            out.append(f"{r['id']}: no commit {r['prereg']}")
        elif r["runner"] not in files.stdout.split():
            out.append(f"{r['id']}: {r['prereg']} does not touch {r['runner']}")
        else:
            first = first_stated(r)
            if not first or git("rev-parse", r["prereg"]).stdout.strip() == first or git("merge-base", "--is-ancestor", r["prereg"], first).returncode:
                out.append(f"{r['id']}: {r['prereg']} is not before the result it registers")
    return out, []


def render(ledger):
    """The Markdown tables of the Stage 0 report."""
    cell = lambda x: str(x).replace("|", "/").replace("\n", " ")
    line = lambda *c: "| " + " | ".join(map(cell, c)) + " |"
    link = lambda name: f"[{name[:-12]}]({name})"
    out = []
    for kind, title in (("core", "Core candidates"), ("support", "Support"), ("duplicate", "Repeated or replaced"), ("failed", "Withdrawn, held or negative"), ("none", "No measurement of their own")):
        out += [f"### {title}", "", line("Id", "Claim", "Target", "Report", "n", "Interval", "Control", "Labels", "Rules before run", "Result file", "Relation"), "|---" * 11 + "|"]
        for r in (r for r in ledger["rows"] if r["class"] == kind):
            relation = "; ".join(filter(None, [r["relation"], "with " + ", ".join(r["replaces_or_repeats"]) if r["replaces_or_repeats"] else "", "withdrawn by " + link(r["withdrawn_by"]) if r["withdrawn_by"] else ""]))
            out.append(line(r["id"], r["claim"], r["target"], link(r["report"]), norm(r["n"]), norm(r["ci"]), norm(r["control"]), ", ".join(r["labels"]) or "none", r["prereg"], r["receipt"], relation or "-"))
        out.append("")
    out += ["### Contradictions", "", line("Id", "Measure", "One side", "Other side", "Status", "Reading"), "|---" * 6 + "|"]
    out += [line(c["id"], c["measure"], f"{norm(c['a']['quote'])} ({link(c['a']['report'])})", f"{norm(c['b']['quote'])} ({link(c['b']['report'])})", c["status"], c["reason"]) for c in ledger["contradictions"]]
    return "\n".join(out) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--render", action="store_true")
    a = p.parse_args(argv)
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    if a.render:
        print(render(ledger), end="")
        return 0
    folder = ROOT / "docs" / "research"
    texts = {n: (folder / n).read_text(encoding="utf-8") if (folder / n).is_file() else "" for n in ledger["snapshot"]}
    found, held = history(ledger["rows"])
    found = problems(ledger, texts) + found
    for x in unlisted(folder, texts):
        print("LEDGER_NOTE: not in the snapshot:", x)
    if len(texts) != SIZE:
        found.append(f"{len(texts)} reports in the snapshot, {SIZE} expected")
    if not REPORT.is_file() or render(ledger) not in REPORT.read_text(encoding="utf-8"):
        found.append("the tables of the Stage 0 report are not the rendered ledger")
    for x in found:
        print("LEDGER_FAIL:", x, file=sys.stderr)
    for x in held:
        print("LEDGER_HOLD:", x, file=sys.stderr)
    if found or held:
        return 1 if found else 2
    count = {k: sum(r["class"] == k for r in ledger["rows"]) for k in CLASSES}
    quotes = sum(len(r["quotes"]) for r in ledger["rows"])
    print(f"LEDGER_PASS: {len(texts)} reports, {len(ledger['rows'])} rows {count}, {quotes} quotes, {len(ledger['contradictions'])} contradictions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
