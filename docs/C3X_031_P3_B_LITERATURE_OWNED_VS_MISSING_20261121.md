# C3X 0.31/P3 — Literature inventory and controlled Work parallelization, 2026-11-21

> **Canonical ledger (synced 2026-12-24):** the single Research OS missing-literature ledger is the Google Doc [Google Doc `00_MISSING_LITERATURE`](https://docs.google.com/document/d/163NnGfwurMuP8ihqBphrns2v3fWYw956yCLgPoDYGwY/edit).

**2026-12-23 sync status — all 6 MISSING-CANDIDATE rows in §"MISSING-CANDIDATE ONLY" are ACQUIRED in Drive:** Kishimoto & Müller (2004) `1jlEb5vv_a5xxpIeD6dFOrfBW9XebZF3k`; Schaeffer (1989) `30_OCR_WORKSHOP/IMAGE_SCANS` `1avc608vvNCui68Uzluh6_gwiaH3jQBoj`; Schaeffer (1983) `15l2A0uQPQ9UaUxrV9fQmif6nKapCksdN`; Pîslar, Magliacane & Geiger (2025) `1B9AxEppQNP2ynpE3LqLOpz_lc_Yyiano`; Zilberstein (1996) `1cuVO2TX9nVLvxx8WiWRVrO-aZs_NMu5x`; Hansen & Zilberstein (1996) `30_OCR_WORKSHOP/IMAGE_SCANS` `1WHYcLw9vVHlazHc6HphL31TFP4ktoBvI`.

## Evidence scale
Google Drive search (accessible items, titles/author variants) plus direct fetched original PDF opening content for five core records. A returned PDF is evidence of possession, NOT evidence of full text reading or raw-byte SHA verification. A missing search result is evidence of not-yet-located original standalone file, NOT a proof that a copy does not exist anywhere. Do not confuse a follow-up publication with a different year's original.

## Confirmed possessed PDF records
| Exact paper | Actual Drive original | Verification |
| --- | --- | --- |
| Russell & Wefald (1991), Principles of Metareasoning | [Drive PDF](https://drive.google.com/file/d/1SAvlhQSvPEXTV4QxmsnrCZtzWk-x9ZWT/view) | Direct PDF fetch confirms original publication page AI 49 pp361-395 |
| Geiger et al. (2025), Causal Abstraction | [Drive PDF](https://drive.google.com/file/d/1i_i_cFFv6vqYHaBOgKK9AbuprPtj8v91/view) | Original JMLR paper opening text fetched; separate duplicate file exists |
| Kishimoto & Müller (2005), GHI for Depth-First Proof-Number Search | [Drive PDF](https://drive.google.com/file/d/1Q_T8JQT2Wa0aqWEJeLQAUq_c09fBSgOV/view) | Original paper first page extracted; not the 2004 AAAI original |
| Breuker et al. (1994), Replacement Schemes for Transposition Tables | [Drive PDF](https://drive.google.com/file/d/18cL-ECAavR4ZDw3rfwB2VOR7_GQCFEUg/view) | Original image scan PDF exists; no extracted text; full-text verification pending |
| Horvitz (1987), Reasoning Under Computational Resource Constraints | [Drive PDF](https://drive.google.com/file/d/1L5oo5mrF6CwC5YMN3KzXjgJCI-keAHdr/view) | Original first page extracted |
| Schaeffer & Plaat (1996), New Advances in Alpha-Beta Searching | [Drive PDF](https://drive.google.com/file/d/1hOKgvI6s3ZlWApX8zamOoJEABXJuslun/view) | Separate original from 1983 and 1989 Schaeffer |
| Marsland (1986), A Review of Game-Tree Pruning | [Drive PDF](https://drive.google.com/file/d/1c9-iqvrTW_6JZqHM6VUtSvCYRuM-E_fZ/view) | Survey, not source of each individual earlier discovery |
| Callaway et al. (2022), Rational Use of Cognitive Resources in Human Planning | [Drive PDF](https://drive.google.com/file/d/11lmR6cdEBj38-HL8jRh_WJMMkrsJfPr3/view) | Human planning, no C3X learner outcome |
| Griffiths, Lieder & Goodman (2015), Rational Use of Cognitive Resources | [Drive PDF](https://drive.google.com/file/d/1Oh9BTVK4mtY6uRhN2r2WqSDGn64IOM9g/view) | General resource-rationality theory |
| Rischel & Weichwald (2021), Compositional Abstraction Error | [Drive PDF](https://drive.google.com/file/d/1J4cc0r8CTnaKiLOQgeV30GFRmz933-9l/view) | Causal abstraction composition |

## MISSING-CANDIDATE ONLY — exact original PDFs not currently located by Drive search
| Priority | Exact distinct original paper | Official/legal download link | Research reason |
| --- | --- | --- | --- |
| P0 | Kishimoto & Müller (2004), A General Solution to the Graph History Interaction Problem | [Source PDF or publication](https://s.aaai.org/Papers/AAAI/2004/AAAI04-102.pdf) | Do not confuse with owned 2005 proof-number-search GHI paper |
| P0 | Schaeffer (1989), The History Heuristic and Alpha-Beta Search Enhancements in Practice | [Source PDF or publication](https://webdocs.cs.ualberta.ca/~jonathan/publications/ai_publications/pami.pdf) | Source for history score and alpha-beta order effects |
| P0 | Schaeffer (1983), The History Heuristic | [Source PDF or publication](https://journals.sagepub.com/doi/pdf/10.3233/ICG-1983-6305) | Earlier distinct original history heuristic paper |
| P1 | Pîslar, Magliacane & Geiger (2025), Combining Causal Models for More Accurate Abstractions of Neural Networks | [Source PDF or publication](https://proceedings.mlr.press/v275/pislar25a.html) | Combining causal abstractions, no automatic chess-mediator equivalence |
| P1 | Zilberstein (1996), Using Anytime Algorithms in Intelligent Systems | [Source PDF or publication](https://anytime.cs.umass.edu/shlomo/papers/Zaimag96.pdf) | Intermediate-vs-terminal anytime choice |
| P1 | Hansen & Zilberstein (1996), Monitoring the Progress of Anytime Problem-Solving | [Source PDF or publication](https://cdn.aaai.org/AAAI/1996/AAAI96-182.pdf) | Finite-cost stopping policy vs choice trajectory |

Read-only literature status until a genuine original PDF is acquired, DOI and version identity checked, and byte hash verified. Maintain explicit states CONFIRMED_OWNED, NOT_FOUND_BY_DRIVE_SEARCH, SCANNED_PDF_TEXT_UNVERIFIED, DUPLICATE_UNHASHED, DOWNLOADED_NOT_SEALED, FULL_TEXT_REVIEWED.

## Research guard and connection
The physical source gate and search-memory study must preserve exact Stockfish16 source commit 68e1e9b3811e16cad014b590d7443b9063b3eb52 and original P3-B preregistration. P3-A0 and P3-A1 target inter-iteration state persistence; P3-X4 target off-target root choice. Theory of bounded metareasoning and graph history interaction are existing prior art; do not claim a new conceptual discovery. First legitimate new causal mediator claim requires source-linked TT/history full-key writer-reader audit and reciprocal state restoration (not available yet).

Main scientific references: [P3-B prereg](C3X_031_P3_B_STATE_FAMILY_TRANSPLANT_PREREG_20261121.md), [P3-X4 report](C3X_031_P3_X4_TWO_HISTORIES_THIRD_WINNER_CAUSAL_SPILLOVER_20261121.md), [P3-A1 falsifier](C3X_031_P3_A1_ROOT_ONLY_STATE_SUFFICIENCY_COUNTEREXAMPLE_20261121.md). Source raw bytes to user-owned Drive Research OS, small proofs and tests to author-signed GitHub commit, scientific verdict to Notion. No github-actions[bot] commits.
