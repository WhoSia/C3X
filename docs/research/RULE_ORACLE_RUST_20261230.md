# Rule oracle Rust accelerator — parity and wall-clock receipt (2026-12-30)

The independent orthodox-chess rule oracle `harness/c3x_rule_oracle.py` is a
pure-Python board/move kernel imported by 34 files, mostly under
`research/active/inspector/` (`legal`, `push`, `perft`, `pins`, `evasion_mask`).
It is the authority. A new Rust crate `crates/c3x-rule-oracle/` mirrors the same
kernel bit for bit as an independent fast path for tight loops (perft sweeps,
legal-set enumeration over hundreds of positions).

Files
- `crates/c3x-rule-oracle/Cargo.toml`, `crates/c3x-rule-oracle/src/main.rs`
  — `Board::parse`, `attackers`, `checks`, `is_ep`, `pseudo`, `push`, `legal`,
  `perft`, `pins`, `passed`, `evasion_mask`, `uci`, `parse_move`; CLI
  `perft <FEN> <depth>`, `legal <FEN>`, `pins <FEN>`, `evasion <FEN>`,
  `passed <FEN> <square>`, `batch-perft <depth>`, `batch-legal` (FEN per stdin line).
- `tests/test_rule_oracle_rust_parity.py` — parity suite (6 tests, skip = HOLD
  when no binary and no cargo).
- `research/active/inspector/rule_oracle_rust.py` — Python-callable adapter
  (`batch_legal`, `perft`, `binary`).

Parity (all PASS, 2026-12-30, local Python 3.12.16 / rustc 1.101.0)
- `legal` UCI sets equal on 12 special FENs (start, Kiwipete both sides,
  en-passant, promotion, pins, castling shells).
- `legal` sets equal on all 21 start-tree positions and on all 2,039 Kiwipete
  second-ply positions (this sweep caught and fixed a queenside-gap bug:
  b1 must be empty for O-O-O; `KIWIPETE perft 3 = 97862` now anchors it).
- `perft` equal to the Python oracle on depths 1–2 for 8 FENs plus anchors
  start `20 / 400 / 8902`, Kiwipete `48 / 2039 / 97862` (start depth 4 `197281`
  was checked in the benchmark run below, not asserted in the suite).
- `pins`, `evasion_mask`, `passed` equal on every square of the 12 special FENs.

Wall-clock (best of 3, single host, release build `--target x86_64-unknown-linux-musl`)

| kernel | Python oracle | Rust (in-process) | Rust (CLI incl. spawn) | speedup |
| --- | ---: | ---: | ---: | ---: |
| `perft(start, 3)` = 8,902 nodes | 56.8 ms | 1.25 ms | 2.13 ms | 45× (24× w/ spawn) |
| `perft(start, 4)` = 197,281 nodes | 1,307 ms | 29.8 ms | 30.9 ms | 44× |
| `perft(kiwipete, 3)` = 97,862 nodes | 640.9 ms | 21.0 ms | 21.6 ms | 30× |
| `perft(2)` over 60 start children | 63.3 ms | — | 2.83 ms (batch) | 22× |
| `legal` over 21 start-tree FENs | 2.22 ms | — | 0.71 ms (batch) | 3.1× |

Reproduce
```sh
cargo test --manifest-path crates/c3x-rule-oracle/Cargo.toml
cargo build --release --manifest-path crates/c3x-rule-oracle/Cargo.toml
python3 tests/test_rule_oracle_rust_parity.py -v
```

Limits: this is a speed accelerator, not a second scientific claim; the Python
oracle remains the regression authority and the Rust crate is checked against
it. No workflow invokes the crate yet; the parity test is the local check.
