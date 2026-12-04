# R82B native feature dictionary — measured results
Parent 0.37. No scientific promotion. Source lock CI47344086917, native CI47344542609, model CI47345469402 all SUCCESS. 384 original white-mover game roots, 68 stable near-equal quiet pairs (57 train/11 test), 768 child traces, 706 actual readouts, 62 in-check unavailable, 330 complete pairs, 15 cross-bucket. Static original/instrument parity32. Requested 20k nodes per child, 766 nonterminal searches, actual total 15,224,610 (range489–20065). Same-engine finite search, not independent judge. Source groups 94 train/23 test. No test retuning.
## Reconstruction
All 33 observed groups, 9 fitted, 24 HOLD_SUPPORT. Transform train263/test67, bucket5 hidden train34/test15, bucket7 hidden train39/test11. Width16 and four coefficients except rank-limited width; all fitted dictionaries hit max_iter300, no convergence guarantee. Independent raw replay of stored atoms and coefficients reproduced all 27 reported residuals and coefficient budgets.
| Group | PCA | Learned | Random |
| --- | ---: | ---: | ---: |
| transform | .8698 | .8673 | .9928 |
| fc0/b5 | .0788 | .0755 | .3426 |
| mixed0/b5 | .1952 | .2421 | .6785 |
| fc1/b5 | .0547 | .0576 | .7223 |
| ac1/b5 | .2109 | .1763 | .7549 |
| fc0/b7 | .1316 | .0866 | .3132 |
| mixed0/b7 | .2263 | .2209 | .6876 |
| fc1/b7 | .1238 | .0888 | .6784 |
| ac1/b7 | .1600 | .1264 | .5911 |
Learned lower reconstruction residual than PCA 7/9, all random worse; hidden groups share cases, not independent replications. No semantic feature recurrence or causal claim.
## Behavioral result — NEGATIVE
CP463, BOUND286, MATE17, TERMINAL2 among768 child searches. Only158 pairs have two exact CP judge outputs; after trace and screen eligibility only138 transform pairs (104 train,34 test). Hidden fitted groups lack train label support (5 for bucket5,11 for bucket7), all behavioral HOLD.
| Model | Test MAE cp | direction agreement |
| --- | ---: | ---: |
| original classical d8 gap | 47.206 | 19/34 |
| zero | 66.412 | 3/34 |
| rule+classical+screen ridge | 139.057 | 17/34 |
| learned sparse | 158.726 | 12/34 |
| learned+base | 189.446 | 14/34 |
| PCA | 220.323 | 10/34 |
| PCA+base | 219.320 | 17/34 |
| random | 318.250 | 11/34 |
| random+base | 339.438 | 14/34 |
No learned predictor beats untrained screen gap or zero MAE. Test target max518cp, signed prediction range learned -422.4 to677.7. Do not claim feature discovery from compression. Missing-label selection and white-only source restrict scope. Future protocol: fixed depth completed search, explicitly capture bounds and mate, report coverage and compare static NNUE and classical d8 gap; residual-to-screen model rather than unconstrained replacement, only train-calibrated; independent black-mover cohort, no exposed retuning. Native feature interventions separate from behavioral prediction.
## Custody
Source JSON 2dec5f5ae34badcfbf919e77dd15deac904377572ffa1272b9ce6910fe9e8310; candidate e4349e3a9bcc43ff87d64869fc50839086d14399eb621cf746e4248cf69d8685; native edaccdc8e2fe132a5a5c1e8890f2383d3f7c72db0df8530c3cd59734851cc51b; analysis 50cabe3375e72b166cdfe2cfc88f8ef6581a389ffb34805a0bce5afa07e3b173; dictionaries bbcd1c680d66ca7f871c52594b18f081c0b6aa614ae6ff8be8994268b6b42b7f. Native ZIP artifact15845803430 SHA3c412699f4e3b92b834f52a09c3d6e3ffa95253d7e2a4384ad5c966e887ded4d; model artifact15847617223 SHA8f0d773a69130b420a3d8778f10069c945862d97150ba0e0d3e2327e90022006; both local exact SHA and CRC verified. Drive custody not verified in this round.
