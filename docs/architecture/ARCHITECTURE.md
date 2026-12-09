# Architecture and lifecycle

## Dependency direction

```text
CLI / local web / MCP
           |
   composition root (c3x_runtime)
           |
    ChessStudyHarness / application
           |
   focused domain operations
           |
 engine session / policy / language ports
           |
       local adapters
```

The product keeps a single application and evidence contract; transports may format or validate input but not reimplement chess logic. The composition root owns construction; the application owns orchestration; a session owns engine process lifetime. Rule-only operations must not require a running engine. Optional language drafts cannot modify native evidence.

## Placement and lifecycle

1. Implement a usable vertical capability in product, with a typed or explicit data contract and tests. For unresolved ideas, create an isolated research pipeline under research/active/<capability>.
2. Classify code by usage: PRODUCT, ACTIVE_RESEARCH, DONOR, REPLAY_ONLY, RETIRE_READY, RETIRED. Old code is not dead by age.
3. Promote proven reusable operations into focused product modules; research can depend on product, never the reverse. Use adapters for optional engines or providers. Split responsibilities when coupling or repeated changes justify it.
4. Before retiring: check imports, subprocess callers, dynamic discovery, workflows and documentation; record replacements, exact source revision and original blob SHA; upload archive and read back the bytes; verify restoration. Remove only closed groups in a recoverable commit.
5. Keep previous historical reports accessible at their original commit. Do not rewrite evidence or history. Worktree migration must preserve uncommitted user changes.
6. Run scripts/check_repository.py and scripts/verify_local.py. The layout checker guards new tracked paths; it is not a complete dependency graph or a SOLID proof.

## Two independent gates

Engineering: interface, actual local execution, process cleanup, regression, failure handling. Scientific: source contact, matched alternatives, falsification, transfer and calibrated claims. Native integration is needed to certify a native capability; human learner benefit remains separate. Build a usable feature under explicit scope even when the scientific mechanism remains HOLD.

## Storage boundaries

GitHub: code, small tests and immutable identifiers. Local Windows: executable, installed dependencies, engine/net, generated sessions. Drive: sealed evidence and retired source archives. Notion: current decisions and scientific interpretation. Do not treat Drive as the running application or commit generated runtime packs.

See [layout policy](layout.json), [Windows runbook](../user/WINDOWS.md), [research index](../RESEARCH_INDEX.md), [custody](../CUSTODY.md).
