# 0.37 R82B native activation and persisted feature model — actual results
2026-12-04 KST. Frozen source 2dec5f5ae34badcfbf919e77dd15deac904377572ffa1272b9ce6910fe9e8310, 384 white-mover roots, proxy groups (not full event/historical independence). Previous source/UI report retains its time-of-check state.
## Native acquisition PASS
CI47344542609 SUCCESS at 1673d9fe. Original SF16 6458324545ef0f43b5a74de75c980e08413251247bba500d9befac113a43f325, passive 991340b4d50eddb13ddceb71e5585f7791cb3fc8da44a477c1ae440b008fc0fd, net 5af11540bbfefcb54e38c5dd000cab4b469dfa7599a1d55be5d2722c20a8929b, all match R80/R81.
384 pairs, 68 stable quiet near-equal (57 train,11 test); 768 child slots, 706 actual activation vectors, 62 missing in-check, 330 complete pairs (263/67), 315 same-bucket complete. 32 sampled original/patched static trace parity checks PASS. Original NNUE judge 15,224,610 actual nodes; 463 CP,286 BOUND,17 MATE,2 TERMINAL; requested20k nodes each nonterminal. 138 complete finite behavioral labels (104 train,34 test), of which stable34 (26/8). Censoring is substantial and potentially informative. Same-engine finite search, no causal or independent-engine authority. Native candidate SHA e4349e3a9bcc43ff87d64869fc50839086d14399eb621cf746e4248cf69d8685; activation SHA edaccdc8e2fe132a5a5c1e8890f2383d3f7c72db0df8530c3cd59734851cc51b; art15845803430 ZIP3c412699f4e3b92b834f52a09c3d6e3ffa95253d7e2a4384ad5c966e887ded4d. Local downloaded bytes SHA and CRC verified.
## Persisted feature model / reconstruction
CI47345469402 SUCCESS, frozen code ff1ed8d3 and native SHA, no refit or outcome tuning. 33 groups,9 fitted and24 HOLD_SUPPORT. Width16 budget4, max_iter300 reached by every learned dictionary (no convergence guarantee). Held-out relative squared residual:
| Group | Train/test | PCA | Random | Learned |
|---|---:|---:|---:|---:|
| transform |263/67|.86977|.99281|.86734|
| fc0 bucket5 |34/15|.07878|.34257|.07546|
| mixed0 bucket5 |34/15|.19523|.67851|.24208|
| fc1 bucket5 |34/15|.05471|.72233|.05757|
| ac1 bucket5 |34/15|.21089|.75489|.17632|
| fc0 bucket7 |39/11|.13158|.31324|.08655|
| mixed0 bucket7 |39/11|.22626|.68758|.22090|
| fc1 bucket7 |39/11|.12381|.67843|.08884|
| ac1 bucket7 |39/11|.15996|.59106|.12639|
Learned lower error than PCA 7/9; random worse all9. Hidden groups share the same test rows within bucket; transform still leaves 86.7% residual energy. No semantic feature or causal claim. Independent local reconstruction from persisted atoms/codes and raw held-out deltas matched all 27 group-method residuals within 1e-10, atom norms and coefficient budget checked; ordered train/test IDs verified. Not an independent refit or OMP implementation.
## Behavior: negative
Only transform support meets preregistered behavioral gate. 104 train/34 test exact CP cases, 3 ties; baseline d8 classical screen gap MAE47.21 cp, direction agreement55.88%; zero66.41,8.82%; rule/classical/screen ridge139.06,50.00%; learned158.73,35.29%; learned+base189.45,41.18%; PCA220.32,29.41%; PCA+base219.32,50.00%; random318.25,32.35%; random+base339.44,41.18%. Lower MAE better. Learned loses to screen, zero and base; combining features worsens baseline. 8 stable exact-CP test cases, exploratory post-hoc MAE: zero14.25, screen19.375, learned70.15, rule/classical/screen97.31, learned+base127.72. No inference from this tiny subgroup. Reconstruction is not predictive value, semantic discovery, or learning transfer. Raw persisted prediction MAEs independently checked. Do not tune on these now-exposed test outcomes.
Model JSON bbcd1c680d66ca7f871c52594b18f081c0b6aa614ae6ff8be8994268b6b42b7f; analysis JSON50cabe3375e72b166cdfe2cfc88f8ef6581a389ffb34805a0bce5afa07e3b173; art15847617223 ZIP8f0d773a69130b420a3d8778f10069c945862d97150ba0e0d3e2327e90022006. Local SHA and CRC exact. Drive custody not verified.
## Next gate
Preserve negative; R82C black-mover and prospective source (not exposed retuning); finite-search exact/bound-aware target design, strong screen/zero controls and groupwise uncertainty; separate feature recurrence and semantic validation on new positions. R83 exact native feature/sham intervention only after meaningful feature selection and quantization/off-manifold audit; can test fidelity even if prediction negative. P23 native UI pass separate from explanatory relevance. No new learner or causal authority.