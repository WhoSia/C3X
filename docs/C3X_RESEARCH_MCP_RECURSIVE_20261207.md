# Opt-in research MCP and two-opponent-decision policy bounds

2026-12-07 KST. Continuation of [policy effects](C3X_POLICY_EFFECT_RESEARCH_20261207.md). Keep scientific and learner HOLD gates. No default tool promotion.

## Loop 1 — application and native transport

- product/c3x_research_application.py (be55c20b): validate explicit distinct legal nonterminal candidate pair; adaptive acquisition with explicit terminal pair detection, preserve score origin, candidate-specific engine top two + optional human top two. Maximum four probes per candidate; per-call requested ceiling 720k (two 40k screens + eight 80k possible adaptive probes). Standalone adaptive request ceiling 80k. Requested nodes are not a hard native cap; no session budget across calls.
- Application/harness (8fb53559, 241e37f0) separate assistant_evidence from deterministic/LLM synthesis. The existing browser path still synthesizes, the harness never invokes the language model. Candidate fingerprints include schema and Elo context.
- MCP 87bf99f3 keeps default three tools; --research exposes adaptive_reply and compare_policies. Optional Maia remains optional. No HTTP listener, live-game support, arbitrary file/network access, persistent evidence lookup or claim certification.
- Native [CI 47705993115](https://github.com/WhoSia/C3X/actions/runs/47705993115), head 71318bc9, SUCCESS: real pinned Stockfish16 NNUE, Maia3-5M CPU, real SDK stdio, default 3 and opt-in 5 tool discovery, 2 invalid requests rejected, three adaptive probes, two contrasts on exposed B5 and QC3 positions. 27 engine calls, 1,080,830 reported / 1,080,000 requested nodes. One full first probe, one suffix-rescued probe, one still short; both receipts retained. Recompute legal UCI/SAN and trajectories/intervals. No particular user AI host or Windows runtime tested. Artifact 16009904922, ZIP SHA256 7d1e167f34a7c8f630c3b45fd3ff58a3be0989805a347ff5bcc621d9ad12dd78, JSON SHA256 72403b8028b5d5fa92de91b345a0daa88216832a7680479f18d32d4b6f5a671a, verified downloaded bytes and CRC.
- [Regression 47706061196](https://github.com/WhoSia/C3X/actions/runs/47706061196): 257 Python + 18 JS passed, including default and opt-in fixture stdio and evidence-only LLM non-invocation. Earlier cancelled run superseded.

## Loop 2 — downstream conditional distributions

product/c3x_recursive_policy_bounds.py bd031436, tests a9ebcb5d, native experiment eb398527, workflow 6ef2eb81. A conditional policy tree propagates path mass as products; a missing edge/unknown leaf retains unresolved mass. Bound is [observed hit mass, hit+unresolved mass]. Depth/node traversal limits and policy validation. The recursive tree is a mathematical observation model, not all downstream chess play or causal proof.

Frozen exposed B5 and QC3 candidate pairs. Root candidate fixed. Maia1800 full legal distribution after candidate, select top two first opponent replies. From each resulting position use an unrestricted 40k engine search, fix the returned own continuation; at the next opponent node use full Maia1800 conditional distribution, select top two plus original PV reply if different. Search 40k after each selected second reply; replay to horizon 8, no padding terminal or short paths. Remaining own/opponent actions use one engine continuation. Single-reply comparison uses the initial 40k continuation for each first reply. Thus the estimands differ (one versus two opponent decisions); not a proof that nested is more correct, nor a matched-budget victory. No model calibration/learner validation.

[Native CI 47706163504](https://github.com/WhoSia/C3X/actions/runs/47706163504) SUCCESS. Repeated native MCP receipt identical to earlier SHA. Additional recursive diagnostic 24 calls / 928,693 reported nodes, 16 root/event keys. Single resolved 9, nested resolved 7. Both resolved same direction 5, single-only 4, nested-only 2, both unresolved 5, opposite resolved directions 0. All six status changes in QC3. Complete nested mass B5 candidates .274310/.223611, QC3 .408562/.761865. Example QC3 a3c3 vs a3a7, decreasing opponent nonpawn geometric destinations: single difference [.278436,.652349], nested [-.238135,.591438], thus abstain. Another effect (decrease own nonpawn geometric destinations) changes from unresolved to B higher [-.885386,-.055814]. These are finite observation-model changes, not strategic merit or generalization.

Artifact 16010893013 ZIP SHA256 e1fc3caa9c2812bf62c8b27c9bb94fd5b339d61bbd2fb63aa5fdaabaecf30e30, recursive JSON SHA256 5bcb83d3c37a425bd40ec65c142f9495e8155ca329232d378940279d77da1d3c, repeated MCP JSON identical. Downloaded ZIP and both JSON hashes/CRC verified. Total actual native work in both runs 78 calls (27+27+24), 3,090,353 reported nodes, including repeated acceptance; not independent observations.

## Next priorities and limits

- Recursive evidence is diagnostic only, not an MCP tool. Explore budget-aware frontier allocation, multiple continuations, termination semantics, fresh cohorts and measured downstream policy calibration.
- Selective structured claims still require independent semantic/expert/learner evaluation. Do not infer merit from effect frequency. Need an authenticated policy provenance contract and optional host tests.
- Floating point endpoint clamp e3143ff8 + regression a866dd5f (after native head); verify latest regression separately. No archive deletion or Drive upload.
