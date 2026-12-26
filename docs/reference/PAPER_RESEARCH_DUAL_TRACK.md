# Paper-Research Dual Track

User direction 2026-12-27: "실험이 곧 우리 지식이다." A lab that is writing a paper never freezes its experiments. Writing and research run as two parallel tracks on every paper-active lab (C3X, RNE-2027, EvoNOMOS and any other lab with a manuscript in the loop). This document is the shared guideline; it extends `docs/reference/PAPER_LOOP_PROTOCOL.md` and does not replace `AGENTS.md` or `CLAUDE.md`.

## 1. Rules

### D1. Parallel tracks, no freeze

- While a paper is in draft, revision or review, the experiment track keeps running.
- Every paper revision round carries one follow-up experiment (or one declared scope reduction) that closes a tackle from the previous round.
- A revision that only edits prose is not a round.

### D2. Every tackle closes as EXP-NEXT or a scope downgrade

- Each adversarial review tackle (`single-sample`, `missing control`, `aliased window`, `scope gap`, `citation recency/bias`) closes in one of two ways: a preregistered follow-up experiment ticket (`EXP-NEXT`) with data, endpoint, stopping rule and falsification conditions, or an explicit scope downgrade recorded in the response table.
- Prose alone never closes a tackle.

### D3. Round contract

`review tackle -> sealed preregistered experiment EXP-NEXT (SHA-256 recorded before the first count) -> measured result with raw receipts -> paper revision vN to vN+1 with verify_numbers.py exit 0, paper_gate.py 0 errors, slop_gate.py 0 errors and citation_recency_gate.py recorded -> owner approval`

### D4. Refutations stay in the record

- A refuted hypothesis, a failed threshold check or an unexpected range stays in the paper, the ledger and the receipt.
- Do not retune a threshold, definition or control after seeing the result. A post-hoc analysis carries the exploratory label and sits apart from preregistered claims.

### D5. Same-sample reuse is not confirmation

- Reanalysing the same stored sample is exploratory (post-hoc) and cannot promote a candidate.
- Only a new sample (new games, new seeds, new data, new people) confirms.

### D6. Honest substitute when an experiment cannot run

- Before an experiment, check the required resources in the environment (for example `which stockfish gcc g++ clang zig make node`) and record the outcome.
- If a resource is missing, record what is missing, never imitate its output, and design and run a sealed non-engine follow-up experiment on the stored evidence: definition ablation, exact interval comparison, stopping-rule operating table, threshold grid, Fisher exact test, permutation test, year or opening split, or a reproduction-gap statement.
- A result file states at its head what was executed and what was not.

### D7. Sealed preregistrations are immutable

- Record the SHA-256 of a preregistration in a separate seal file (`*_SEAL.txt`) right after writing it.
- Never edit the preregistration after the seal; later clarifications go into a separate addendum file.
- `verify_numbers.py` pins the preregistration hash and reruns the follow-up audit from the stored evidence.

### D8. Citation recency and bias gate (local, offline)

Run `citation_recency_gate.py` every round (or `paper_gate.py --citation-gate`, group P7, which delegates to the same module). Default thresholds:

| Check | Metric | Threshold |
|---|---|---|
| Reference count | n | error < 8, warn < 12 |
| Staleness | median age (current year - median year) | warn > 10, error > 20 |
| Recency share | refs from the last 5 years | warn < 25% |
| Year coverage | refs without a parsable year | warn >= 1 |
| Single-author concentration | share of 1-author refs | warn > 40%, error > 60% |
| Author concentration | share of refs with the most frequent author | warn > 35%, error > 50% |
| Self-citation | share with `--self-authors` | warn > 20%, error > 35% |
| Venue diversity | distinct venues (n >= 8) | error < 3 |
| Venue concentration | share of the most frequent venue | warn > 50%, error > 70% |
| Counter-evidence tracker | `--counter-evidence` JSON row status (`addressed`, `none_found`, `declared_gap` ok; `open`, `planned` warn; unknown or missing status error; missing file warn) | 0 findings target |

- The gate reads BibTeX, LaTeX `\bibitem` lists and markdown `References` / `참고 문헌` lists. It is offline and free; never upload an unpublished manuscript or its reference list to a commercial AI detector or a paid service.
- Record the gate output in the loop folder (JSON and text) and print any warning in the paper's Data Availability or Limitations section instead of hiding it.
- A counter-evidence tracker lists each competing explanation or counter-evidence, what the paper says against it, where that is recorded, and its status.

## 2. EXP-NEXT ticket

| Field | Content |
|---|---|
| ID | `EXP-NEXT-NNN` |
| Tackle | review round, issue id, one-line quote |
| Data | stored files, commit, SHA-256 |
| Question / hypothesis | registered H0/H1 and decision rule |
| Design | definitions, groups, sample, seed, test |
| Stopping rule | block count, sample cap, stop condition |
| Falsification | which result rejects the hypothesis |
| Execution environment | engine, compiler, runtime; if missing, the reason |
| Result files | `*_results_*.json`, `*_RESULTS_*.md` |
| Verdict | supported / rejected / not executable, and the paper location |
| Seal | preregistration SHA-256 and seal file path |

## 3. C3X application, 2026-12-27 (v3 to v4)

- The v3 diagnostic rested on a post-hoc column (drop recaptures, withhold TAKES), a Wilson replication band, TRADE thresholds, a same-refutation split and a row-independent interval assumption, and G1 was sealed but not run.
- EXP-NEXT-001 (E1, `E1_PREREGISTRATION_20261227.md`) ran `e1_stored_audit.py` on the same pinned evidence (10 of 10 checks passed): four column definitions all inside the G1 band; Clopper-Pearson [28.3, 46.8] against Wilson [28.8, 46.4]; the G1 stopping-rule table for n = 60 to 84 (k*(84) = 19, exact power 0.8061); TRADE 4 to 8 of 42 over the threshold grid; same-X 4 of 24 against other-X 7 of 18 (Fisher p = 0.1586); year homogeneity chi-square 7.0548, permutation p = 0.3256; the 7 dropped recaptures (3 old tactic words).
- Not executable here and declared: G1 (no patched Stockfish 16/17.1 binary, no C/C++ compiler, no fresh 2011 to 2019 corpus), G2 (the first-run raw JSON is needed; the stored `tried` lists keep only post-filter candidates), G3 (no Stockfish 18/19), G4 (no human learner).
- Paper: `c3x_paper_v4.md` adds sections 2.4, 2.5 and 3.5 and updates Threats, Limitations, Falsification, Data Availability and References. `verify_numbers.py` v1.2.0 207 of 207 PASS, `paper_gate.py` 0E/0W (with `--citation-gate`: 2 recorded warnings, 9 references and arXiv 5 of 9), `slop_gate.py` 0E/0W.

## 4. Boundaries

- Submission, mail and release stay owner actions; a post-hoc result adds no product sentence and no learner claim.
- Other paper-active labs (RNE-2027, EvoNOMOS and others) adopt this document by adding a pointer in their own AGENTS or README when next touched.
