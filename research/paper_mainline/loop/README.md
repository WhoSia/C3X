# paper_loop_runner

Std-only Rust loop driver for Stage 5.1. It reads the loop folder, runs the three machine checks through python3, records state and stops the loop. The binary adds no crate dependency, writes one paper_loop_state.json for the whole pass, and keeps the gate, repeated-signature and verdict fields in that state file.

Usage:
  paper_loop_runner --dir <loop_folder> --verify-script verify_numbers.py --paper-gate <paper_gate.py> --slop-gate <slop_gate.py> --max-rounds 3 --state paper_loop_state.json

Checks:
  verify_numbers.py --paper paper_v2.md (exit 0)
  paper_gate.py paper_v2.md --claims claims.json --bib-allowlist bib_allowlist.json --stage submission --strict
  slop_gate.py --mode paper --strict on every loop markdown file

State parts: v1 -> review_round1 -> v2 -> review_round2 -> verdict.
Stop: max_rounds reached, or a round 2 issue signature repeats a round 1 signature, or a gate fails; verdict becomes NEEDS_EXPERIMENT.
