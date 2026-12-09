# Research workbench

Use active/<capability>/ for reusable experimental pipelines, not a versioned flat file for each run. Each capability defines a stable entrypoint, input lock, output schema, data provenance, tests, and limitations. Use product domain operations when suitable; research must not be required by the product runtime. Existing harness and tools are grandfathered donor/replay paths until migrated with verified custody.

Replay-only code is recovered from pinned historical revisions or verified Drive archives. Do not create a duplicate executable tree. Scientific results and raw traces live in Drive; small fixture inputs and manifests may be tracked. See ../AGENTS.md and ../docs/architecture/ARCHITECTURE.md.
