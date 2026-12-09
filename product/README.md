# C3X product

The local product owns application orchestration, evidence contracts, engine sessions, and CLI/web/MCP adapters. Read [the root README](../README.md), [architecture](../docs/architecture/ARCHITECTURE.md), and [Windows runbook](../docs/user/WINDOWS.md).

Use `c3x_runtime.py` for composition. `c3x_cli.py` is the direct offline entrypoint; `c3x_local_web.py` and `c3x_mcp.py` are optional transports. Keep research-only drivers outside product. Run `python scripts/verify_local.py --mode smoke` from repository root.

[Historical product README](https://github.com/WhoSia/C3X/blob/b6a43cd1522d56d9ee3326ff466a669d8b3ad22e/product/README.md).
