# R62 — ACAS-inspired offline metric audit
2026-11-30 KST. Source audit bc3e53ca3093145d7058e3f49a6d9c693002d47c; independent runner 6e64ac5cf9fbfe79d7dbe91117cc4dc067756912. Executed locally against exact R61 ZIP SHA 817f2a5cb652196ceb6c6e02d449b64b7f999e3e6b8d082b9128f2bd2d3086eb, CRC PASS, JSON SHA 17a39ec385b27edb39635bba2543086030a58e62616441561c8d71e0178b5770. 36 archived rows, zero new searches, no refit. Held lock checked no label/judge. Retrospective, previously exposed outcomes.
| Feature | Calibration AUROC | Held AUROC |
|---|---:|---:|
| Geometry | .500 | .227 |
| PV nonmembership | .944 | .500 |
| Signed shallow cp gap | 1 | .909 |
| Logistic loss A (slope .00368208) | 1 | .909 |
| Logistic loss B (slope ln(10)/800) | 1 | .909 |
Only one low-cost resolved label in each split. Calibration 9 high/1 low/8 unresolved; held 11 high/1 low/6 unresolved. Negative judge gap present in 4/18 in each split; other unresolved 4/2 respectively. Neither transformation improves measured rank discrimination; no calibration or held-out claim. AUROC and frozen threshold accuracy differ: R61 shallow gap was 10/12 vs majority 11/12. Same 100cp loss from 100/500/1000 cp maps to 9.103/4.958/1.055 percentage points of curve A. These are heuristic scores, not measured outcome probabilities. Keep raw signed cp, WDL where available, support and uncertainty separate; do not clamp away negative constrained-search estimates. Result JSON SHA 21c9f5c7cb61b1b949c7e1ab19437a31dfbb0fb64780ad47dfcaddc1c6b18e45; local runner SHA 0ed2440d23c6b89281a4b25a5c5553b8bbfe3cc4547a0e024f0f36b186331319. No Drive upload verified.
## Next
New estimand: test separate trace equivalence, endpoint equivalence, policy distribution fidelity, and semantic claim correctness. Offline completed games only; no real-time assistance. Prospective multi-position goal support and exact all-entry score judge before calibration; retain abstention and mate/bound categories. ACAS code not executed, no efficacy claim, no upstream code imported.
