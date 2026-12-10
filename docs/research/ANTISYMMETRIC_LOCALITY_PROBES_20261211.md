# Perspective-controlled antisymmetric kernel probes — 2026-12-11

Baseline 5f282a82d1cc49171681995614b34f3e96cc0c5b. Continuation of negative sparse linear screening and HalfKA perspective-locality work. No release or causal claim promotion.

## Executed experiment

[locality_control.py](../../research/active/inspector/locality_control.py) joins pinned B/C activation archives and contrast receipt via exact case, split, family and candidate identifiers. Use 472 eligible fixed-head cases (247 train,61 internal,164 external). From independent legal child replay, extract signed A-B root-to-child HalfKA removal/addition counts for both perspectives. Symmetric context uses sums and symmetric-difference counts. Compare 18 movement coordinates, signed input churn, separately the two 768-channel transform halves and 32 ac1 channels. Standardize signed blocks using train RMS (zero-variance train coordinates dropped); use dimension-normalized linear kernels and odd RBF kernel [k(x,z)-k(x,-z)]/2 with fixed unit bandwidth, additive equal block weights, dual ridge penalty 0.1, no intercept. Symmetric context gating of mover linear kernel is an additional comparator. Fit per material bucket on train, disjoint family check for each evaluation. All choices fixed within this run; already exposed cohorts and post-hoc inspection of several models make this diagnostic, not prospective confirmation. No new Stockfish search. This is not a sparse autoencoder.

| Model | Internal MAE | External MAE | External family-equal MAE |
|---|---:|---:|---:|
| zero |1.409836|1.304878|1.250708|
| movement |1.706714|1.313073|1.325859|
| architecture |1.750394|1.317119|1.323599|
| ac1 linear |2.708338|2.768150|2.333560|
| ac1 odd RBF |1.770864|1.361102|1.376292|
| opponent linear |2.320264|1.710988|1.700541|
| opponent odd RBF |1.556049|1.205323|1.223683|
| mover linear |2.098028|1.826037|1.904090|
| mover odd RBF |1.534551|1.213655|1.254318|
| both linear |2.014561|1.583433|1.606226|
| both odd RBF |1.443860|1.175697|1.209115|
| mover gated |1.726259|1.511485|1.578151|

Both odd RBF has external case-weighted MAE 10.7% below architecture comparator, but internal MAE worse than zero. External family-equal paired loss difference vs zero -.041592; 14/37 family means improve,23 worsen. Seeded family bootstrap (10000 resamples of observed family means, descriptive percentile interval) [-.217586,.115020]; internal +.073388, interval [-.264185,.450090],12/23 improve. Not a confirmatory interval for a selected model. External improves over zero in buckets4,5,7 only. Need new cohort and movement/architecture-only nonlinear controls, matched model flexibility and full candidate support before any generalization claim. No feature naming or search value inference.

## Verification and custody
[Tests](../../research/active/inspector/test_locality_control.py): two local unittest cases passed, covering odd kernel symmetry, PSD numerical check, zero coordinates, prediction reversal, held-out target isolation under reversal, and family overlap rejection. Executed source/test Git blob SHA e46664aa52a0b2d2b9dd94a456bf06f3c181488a / 84a653158e6b546cab756e54e33d61cd26c82bee match remote readback. Source commit f8e296e9a3ca1e2fedb92a4bb2c84aeb921a30ec. Result SHA e98c670ce6c86bce54bff8276f63c1f68496f8b77b66eaca0d30d175f5967052. [Drive archive](https://drive.google.com/file/d/1crgSCPsUooXnWKbga9smP1KBRT2JogRZ/view),46587 bytes SHA 1b299ad1ef536306b4042c7c3caac04cbb9a9cc7fee95d662c11ed8a63ab5959, downloaded readback CRC and three manifest member hashes passed. Reproduce from repository root with NumPy and PYTHONPATH=.:product (Windows semicolon separator):
```sh
python research/active/inspector/locality_control.py B.zip C.zip CONTRAST.zip --output NEW.json
python -m unittest discover -s research/active/inspector -p test_locality_control.py -v
```

## Literature and continuity

Owned Poupart (2024) arXiv:2406.04028v1 18pp PDF SHA 655eaaa6e738e71766ab49cb1e3063bfab22736e3230bcf0a0666068204d95cd, actual local bytes inspected pp1–9 and appendix A/B.1/B.2, table1 page render checked. [Shared study note](https://app.notion.com/p/432ef561cf9281fba6a4d1c3816d655a) created PARTIAL and read back. Common vs differentiating feature contrast, root/trajectory concatenation, sparse loss normalization, rollout sampling limitations, Table1 numeric F1 c=.537,d=.566 vs contradictory prose p6, teach-back and next experiment. Not a paper reproduction. Current archives lack full root/depth activation path for this method. The canonical missing ledger checked metadata SHA 0c1b32408f4cf60d5273de1a4a4db849bcedcfc63ecd014c35612bf7a661b391 (14 entries as supplied); arXiv PDF attempts for entries013/014 failed DNS; no new verified missing or acquired document, ledger left unchanged. No full intake audit. Official pinned NNUE download again failed DNS; no actual full-refresh parity, native/Windows run, new circuit intervention or product release. Continue these parallel tracks.
