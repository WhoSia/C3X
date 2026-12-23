"""Keep the working state short and the program from sinking into one topic.

Reads docs/research/CURRENT_STATE.md and PROGRAM_TARGETS.md. Fails when
  - the state exceeds MAX_BYTES (it is a handoff, not a chronicle);
  - a program target has no row in the breadth map, or no date;
  - a blank line splits a table (the rows after it no longer render);
  - one topic fills more than PER_TOPIC of the last WINDOW units;
  - a unit does not say what a learner can read because of it ("none" is
    allowed, silence is not).
It cannot judge whether an answer is honest or the work worthwhile.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES, WINDOW, PER_TOPIC = 14000, 5, 2


def table(text, heading):
    """Body rows of the first table under a heading, as lists of cells."""
    part = re.split(rf"^## {re.escape(heading)}.*$", text, flags=re.M)
    if len(part) != 2:
        return []
    lines = [x for x in re.split(r"^## ", part[1], flags=re.M)[0].splitlines() if x.startswith("|")]
    return [[c.strip() for c in x.strip().strip("|").split("|")] for x in lines[2:]]


def split_table(text):
    """Headings of sections whose table rows are interrupted by blank lines."""
    parts = re.split(r"^## (.*)$", text, flags=re.M)[1:]
    return [h for h, body in zip(parts[::2], parts[1::2]) if re.search(r"^\|.*\n(?:[ \t]*\n)+\|(?!.*\n\|[ :|-]+\n)", body, flags=re.M)]


def problems(state, targets):
    out = [f"blank line inside the table of: {h}" for h in split_table(state)]
    if len(state.encode("utf-8")) > MAX_BYTES:
        out.append(f"CURRENT_STATE is {len(state.encode('utf-8'))} bytes, limit {MAX_BYTES}: move detail to reports")
    rows = {r[0]: r for r in table(state, "Breadth map")}
    names = [r[0] for r in table(targets, "Target capabilities and discriminating outcomes")]
    if not names:
        out.append("no program targets found")
    for name in names:
        if name not in rows:
            out.append(f"breadth map lacks target: {name}")
        elif not re.fullmatch(r"\d{4}-\d\d-\d\d|never", rows[name][1]):
            out.append(f"breadth map has no date for: {name}")
    units = table(state, "Unit log")
    if not units or any(len(u) != 5 for u in units):
        return out + ["unit log needs rows: date, unit, target, topic, what a learner can read"]
    for u in units:
        if u[2] not in names:
            out.append(f"unit '{u[1]}' names no program target")
        if not u[4]:
            out.append(f"unit '{u[1]}' does not say what a learner can read")
    recent = [u[3].lower() for u in units[-WINDOW:]]
    for topic in sorted(set(recent)):
        if recent.count(topic) > PER_TOPIC:
            out.append(f"topic '{topic}' fills {recent.count(topic)} of the last {len(recent)} units: go wide before going deeper")
    return out


def main():
    base = ROOT / "docs" / "research"
    found = problems((base / "CURRENT_STATE.md").read_text(encoding="utf-8"), (base / "PROGRAM_TARGETS.md").read_text(encoding="utf-8"))
    for x in found:
        print("BREADTH_FAIL:", x, file=sys.stderr)
    if not found:
        print("BREADTH_PASS")
    return bool(found)


if __name__ == "__main__":
    raise SystemExit(main())
