# R70 — Goal-directed counterexample selection: actual five-ply results
2026-12-02 KST. [Frozen design](C3X_034_R70_COUNTEREXAMPLE_SELECTION_PREFREEZE_20261202.md), commit fe27944efaecc84e306e3e11af87b5eee365f000. [Native CI 46684380641](https://github.com/WhoSia/C3X/actions/runs/46684380641) SUCCESS, job142774176631, tested head 82244a10d4b04f0064a3f44be432e155972829b1. 4 unit tests passed. Exact R64/R68 JSON and pinned SF16 binary SHA checked.
24 fixed first-reply/own prefixes of 12 candidate roots across six exposed games. All 722 legal second replies produced eligible five-ply outcomes. 24 ranking queries +722 own final queries=746 new native searches; 342346 rank nodes +4243169 final nodes=4585515 estimated nodes. Geometric selector enumerated 24797 legal own final moves. 72 prefix-goal endpoints, 48 refutable by at least one eligible second reply.
| Goal | Refutable | Engine top2 | Geometry top2 | Hybrid | Lexical |
| --- | ---: | ---: | ---: | ---: | ---: |
| Central |22|18|22|20|19|
| Material |2|2|2|2|0|
| Mobility |24|24|24|24|18|
| All |48|44|48|46|37|
False unanimity: 4 engine, 0 geometry, 2 hybrid, 11 lexical. Uniform random expected 179154373428603500414/4611673369413685575 detections (about 38.85/48). Central-specific benefit concentrated in four prefix-goals; no detected improvement over engine for material/mobility. Material has only two refutable endpoints. No prevalence or independent game inference.
Self-critique: per-goal top2 can select more than two distinct replies across three goals, while engine top2 is shared. The frozen per-goal result is valid as stated, but NOT a common product budget or total time comparison. Selected-final node sums count shared selections per goal and exclude geometry/ranking overhead. R71 will test one shared two-reply portfolio per prefix; do not retrofit R70. Geometric capacity is a legal-action property, not optimal evaluation or strategy importance.
Artifact15507402279 ZIP43251 bytes SHA256 8c83f5ea7a6aecb217097b33253c2e852b1b7e97e60e99f9cb22e586710bca10; downloaded local SHA and CRC verified. JSON SHA256 6b7093e217af95f68b2d47518d0371a04d5ba049217eb296a7b53d54329437e5. Drive connector upload rejected file reference; remote custody not verified. No new independent cohort, learner effect, or 0.35 promotion.
