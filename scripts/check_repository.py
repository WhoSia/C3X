"""Enforce placement rules for new tracked files without renaming legacy code."""
import json
import subprocess
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "docs" / "architecture" / "layout.json"

def git_paths(root, *args):
    p = subprocess.run(["git", *args], cwd=root, check=True, stdout=subprocess.PIPE)
    return set(p.stdout.decode("utf-8", errors="strict").rstrip("\0").split("\0")) - {""}

def violations(current, baseline, policy):
    errors = []
    for name in sorted(current - baseline):
        p = PurePosixPath(name)
        if name in policy["approved_new_paths"]:
            continue
        if any(name.startswith(s) for s in policy["legacy_prefixes"]):
            errors.append((name, "legacy location: use research/active or product"))
        elif name.startswith(".github/workflows/"):
            errors.append((name, "reuse an existing workflow; new entry needs explicit policy approval"))
        elif name.startswith("product/native_"):
            errors.append((name, "native experiment driver belongs under research/active"))
        elif name.startswith("docs/") and not any(name.startswith(s) for s in policy["documentation_prefixes"]):
            errors.append((name, "new documentation belongs in a named documentation area"))
        elif len(p.parts) == 1 and name not in policy["root_files"]:
            errors.append((name, "new root file requires explicit placement approval"))
        elif len(p.parts) > 1 and p.parts[0] not in policy["allowed_roots"]:
            errors.append((name, "new top-level directory requires explicit placement approval"))
    return errors

def main():
    try:
        policy = json.loads(POLICY.read_text(encoding="utf-8"))
        baseline = git_paths(ROOT, "ls-tree", "-r", "--name-only", "-z", policy["baseline_commit"])
        current = git_paths(ROOT, "ls-files", "-z")
        errors = violations(current, baseline, policy)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print("LAYOUT_HOLD:", exc, file=sys.stderr)
        return 2
    for name, reason in errors:
        print(f"LAYOUT_FAIL {name}: {reason}", file=sys.stderr)
    if errors:
        return 1
    print(f"LAYOUT_PASS: {len(current)} tracked paths; {len(current-baseline)} additions against the baseline")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
