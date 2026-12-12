# Group-CV probe controls and single-command lab execution — 2026-12-13

Baseline 0b36f167be412b1140c45035e256f8492d967718. User requested further research and stronger Lab-level capability so more substantive work can be completed from one prompt. Scope: C3X, not a change to global Research OS or Notion topology.

## New research experiment

[group_cv_probes.py](../../research/active/inspector/group_cv_probes.py) joins the same four pinned archives and 472 eligible pairs used in the prior matched-kernel experiment. B train 247, internal61, external164; exposed cohorts. For each bucket, deterministically hash-sort training families into three disjoint folds; normalize signed feature blocks on each fold's training subset. Tune ridge in {.1,1,10} and neural block weight in {.25,1,4} by mean of fold family-equal MAEs, with deterministic tie preference for stronger ridge and smaller weight. Refit on all bucket training data. No held-out labels or features enter tuning. Unit bandwidth retained, not a continuous or exhaustive hyperparameter search. All methods evaluated, no held-out winner selection as scientific confirmation.

The exact first-order envelope control is K_env(x,z)=exp(-(a+b)/2)*s, where a=||x||²/d, b=||z||²/d, s=x·z/d. The odd RBF is exp(-(a+b)/2)*sinh(s); cosine is an additional normalized linear control. Both respect pair reversal. Architecture-only linear and odd models use movement plus input-churn blocks, neural models add both transformer halves to the linear architecture kernel. Address Claude's 12-12 request for envelope/cosine and group-CV; no claim of matching all possible model flexibility or reproducing Claude's prediction-scale control.

| Model | Internal MAE | Internal family-equal | External MAE | External family-equal |
|---|---:|---:|---:|---:|
| Zero |1.409836|1.574534|1.304878|1.250708|
| Architecture linear |1.298002|1.414074|1.219906|1.203634|
| Architecture odd |1.425665|1.634136|1.310895|1.267321|
| Neural linear |1.330806|1.460401|1.295483|1.291585|
| Neural cosine |1.313783|1.465366|1.260753|1.242040|
| Neural envelope |1.299195|1.421022|1.227566|1.209669|
| Neural odd |1.306377|1.433132|1.232477|1.215429|

Architecture linear wins both case- and family-weighted MAE in both splits. External odd is also slightly worse than envelope. Earlier fixed-penalty improvement does not survive this train-only tuning comparison. This is a diagnostic negative for reply-count prediction in this archive, not a proof that NNUE has no chess information or no nonlinear semantic content. Avoid additional minor retuning on these exposed cohorts. New targets, fresh groups, and trajectory/causal evidence are necessary. Both-odd ridge10 in buckets1–6, .1 in bucket7; other selection values retained in result. Claude's requested per-bucket correlations/dispersion and median bandwidth control are still not executed here.

Two local [tests](../../research/active/inspector/test_group_cv_probes.py) PASS: exact envelope formula, odd reversal, kernel PSD, full family fold coverage, held-out target isolation, overlap rejection. Result SHA f137df48ea6c00943e0a7e58df5372babba8082bff567d8775c52e8168d247f1.

## Lab execution capability

[scripts/lab_run.py](../../scripts/lab_run.py) is a deterministic local orchestrator for three explicitly allowlisted existing tasks, not an autonomous research planner. One command runs arithmetic inspector, FC1 recovery and group-CV probes using five pinned inputs, separate subprocesses, bounded timeout, distinct result and log paths and exclusive new output directory. Verify input SHA before dispatch, record source hashes and output/log hashes, classify missing input/source HOLD versus invalid hash/process/schema/timeout FAILED. Continue independent tasks after a stage failure. Return 0 all stages executed, 1 failure, 2 HOLD without failure. EXECUTED means process and schema contract passed, not scientific claim acceptance. No download, arbitrary shell, network service, native engine or remote mutation. NumPy required for group-CV. Python 3.13.5 executed in this environment; Windows not tested.

Actual run, all three EXECUTED: arithmetic JSON exactly matches old SHA 1a1479f8cc41a9d1589b2b9d84630c76ede8e2d6a5290cb6e7827abb1c255260; FC1 exact old SHA 8a1c36b6b71b85dde4e86a564ff4e0188e2bf40145a75ea656824db75786edd5; group-CV exactly matches standalone result SHA above. Receipt SHA f19d4f24dcad0e51fea19bc49d021102251f830a6270663a3f1b2f8b5bf40618. Two [runner tests](../../scripts/test_lab_run.py) PASS: missing/tampered input, existing-output rejection, actual failing and successful child processes, wrong-schema output, injected timeout and independent continuation. Initial real-process one-second fixture failed under scheduling latency; replaced with deterministic timeout injection and 30s timeout for other child processes. Not a real wall-clock timeout stress test.

Example (from repository root, use actual local paths and a new output directory):

```sh
python scripts/lab_run.py --b B.zip --c C.zip --readout R83.zip --contrast CONTRAST.zip --indices INDICES.zip --output-dir NEW_RUN
```

Read receipt.json and stage results before deriving claims. Existing result schemas preserve scientific boundaries. Inputs are in the [original inspector archive](https://drive.google.com/file/d/12swpnpiszOezB0y7Gim7ZXyiazPidCfG/view), [contrast](https://drive.google.com/file/d/1MN1OxZMDhs32y2Fcf8RuVwYvqBIFjr0F/view), [indices](https://drive.google.com/file/d/1g9opeorrqly3ZiJvLUGMICJqiPRONf0S/view). Explicit inputs only; no automatic download.

## Custody and Lab continuity

Source commit 5a7f9569711159fc882de09caef080ee682646d7, four new executed source/test blobs match remote: 194ae5cf625bd7208f4169c28feb1ecbe3f3874f, ed582910964eb764f18964954eccf496e67e3716, 09ee484f5e18784fd247d4ccd8e06dfecc43d94f, 1a92db90404258c92eea96513e32513fb2e97cb1. CI49002450216 success (repository hygiene, not native or full product tests). Previous final CI48848377104 success. [Drive archive](https://drive.google.com/file/d/1Gtp8uBtTekeZ_7N0IfkNx6nwa4Ng-MZI/view) 129550 bytes SHA20db6a2913ae5842ac72dd8ca4e4177d0d6a7a783b44c4ffbd350e60468579a5, actual download CRC and all14 manifest member digests verified. Contains executed source, tests, results, logs and receipt; inputs referenced by hashes, not duplicated.

Read current intent/status, latest Claude audit, Notion Lab and Telegram, existing Poupart note. No full-history scan. Notion read-only: Lab properties still older native state; no move, edits, new study note or ACK. Missing register metadata unchanged (14 entries, SHA0c1b32408f4cf60d5273de1a4a4db849bcedcfc63ecd014c35612bf7a661b391). No new primary acquisition, new native engine search, original network parity, independent fresh cohort, actual learner or Windows acceptance. Continue parallel tracks; next use new behavioral/temporal outcomes and a concrete product slice instead of more fixed-cohort kernel variants. Lab orchestrator is a bounded replay tool, not a substitute for researcher judgment or global automation.
