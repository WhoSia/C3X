"""Verify C3X commit identity rules on a revision range. Read-only.

User rule (2026-12-22): every commit is authored AND committed as
WhoSia <71053804+WhoSia@users.noreply.github.com>; no Co-Authored-By or
other AI attribution trailer; no GitHub Actions bot commits.

  python scripts/check_commit_identity.py [REV...]     # default origin/main..HEAD
  python scripts/check_commit_identity.py --message FILE   # commit-msg hook mode
Exit 0 = all commits comply, 1 = violation(s) printed, 2 = git error.
"""
import argparse
import re
import subprocess
import sys

IDENTITY = 'WhoSia <71053804+WhoSia@users.noreply.github.com>'
FORBIDDEN = re.compile(r'^\s*(co-authored-by|claude-session)\s*:|generated with \[?claude|noreply@anthropic\.com',
                       re.I | re.M)
BOT = re.compile(r'github-actions|\[bot\]', re.I)


def message_violations(text):
    return [f'forbidden attribution line: {m.group(0).strip()!r}' for m in FORBIDDEN.finditer(text)]


def commit_violations(revs):
    sep = '\x1e'
    out = subprocess.run(['git', 'log', '--format=%H%x1f%an <%ae>%x1f%cn <%ce>%x1f%B' + sep, *revs],
                         capture_output=True, text=True)
    if out.returncode:
        print(out.stderr.strip(), file=sys.stderr)
        raise SystemExit(2)
    problems = []
    for rec in filter(str.strip, out.stdout.split(sep)):
        sha, author, committer, body = rec.strip('\n').split('\x1f', 3)
        for role, who in (('author', author), ('committer', committer)):
            if who != IDENTITY:
                problems.append(f'{sha[:12]} {role} {who!r}' + (' (bot)' if BOT.search(who) else ''))
        problems += [f'{sha[:12]} {v}' for v in message_violations(body)]
    return problems


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('revs', nargs='*', default=['origin/main..HEAD'], help='git log revision arguments')
    p.add_argument('--message', help='check one commit message file (commit-msg hook)')
    a = p.parse_args(argv)
    if a.message:
        with open(a.message, encoding='utf-8', errors='replace') as f:
            problems = message_violations(f.read())
    else:
        problems = commit_violations(a.revs)
    for line in problems:
        print('IDENTITY_VIOLATION:', line, file=sys.stderr)
    if not problems:
        print('IDENTITY_PASS:', a.message or ' '.join(a.revs))
    return 1 if problems else 0


if __name__ == '__main__':
    raise SystemExit(main())
