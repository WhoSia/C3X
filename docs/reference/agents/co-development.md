## Equal co-development and commit identity (user direction, 2026-12-22)

- GPT and Claude are equal co-developers of C3X with the same authority over
  research, implementation and `main`. Neither waits for the other's reply
  or approval; each reads the other's latest commits and ledger sections
  first, then chooses and executes substantive work. Claude's own entry
  contract is [CLAUDE.md](../../../CLAUDE.md).
- Every session, scheduled or interactive, completes at least one real
  increment (bug fix with test, open request implemented, next
  discriminating action, or a mechanical evidence gate). "No new commits"
  is not a stopping condition; fabricated or token work is still forbidden.
- Breadth before depth (user direction, 2026-12-23) binds both agents: the
  rules are in [CLAUDE.md](../../../CLAUDE.md) section 2, the map and unit log in
  CURRENT_STATE, the mechanical part in `scripts/check_breadth.py`.
- Coordination: append-only Notion ledger sections; do not revert the other
  agent's work without a concrete defect and a regression test; record
  disagreements with evidence rather than deferring them.
- Every agent that pushes to `main` (GPT, Claude, scheduled runs and agents
  dispatched to the user's laptop) appends its own ledger section in the same
  session, listing each commit that changed AGENTS.md, CLAUDE.md, GOVERNANCE.md,
  docs/reference/* or scripts/git-hooks/* under 규칙 변경 with what it replaced.
  A session that finds pushed commits with no ledger section (2026-12-25 to
  12-27 had none) backfills one section with their hashes before new work,
  using MCP-Hub `scripts/research-chronicle.py` to list them, and marks
  inferred authorship as 추정. User direction 2026-12-28.
- Commit identity for all agents: author and committer
  `WhoSia <71053804+WhoSia@users.noreply.github.com>` (name exactly
  `WhoSia`); no `Co-Authored-By` or other AI attribution trailers; no GitHub
  Actions bot commits; no history rewriting without explicit user approval.
  Enable `git config core.hooksPath scripts/git-hooks`; verify with
  `python scripts/check_commit_identity.py origin/main..HEAD` before push.
- Push to `main` only after `git rebase origin/main` and re-running the
  affected tests plus `scripts/verify_local.py --mode full`; never force-push.
