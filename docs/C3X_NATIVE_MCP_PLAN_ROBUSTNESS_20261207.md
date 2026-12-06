# C3X — Native MCP integration and conditional-plan robustness diagnostic
2026-12-07 KST. Research-first harness directive; UI is a parallel adapter track.

## Native integration
CI [47696478865](https://github.com/WhoSia/C3X/actions/runs/47696478865), head 998471ba, SUCCESS. Actual pinned original SF16 source 68e1e9b3811e16cad014b590d7443b9063b3eb52; binary SHA256 6458324545ef0f43b5a74de75c980e08413251247bba500d9befac113a43f325; NNUE SHA256 5af11540bbfefcb54e38c5dd000cab4b469dfa7599a1d55be5d2722c20a8929b; both checked in CI. Actual MCP stdio server and client, 3 tools, two exposed R86/R88 positions, manual alternatives, legal move enumeration, SAN/UCI replay, evidence IDs, invalid probe rejected. No Maia or LLM used. Native engine calls 57 (18 initial analyses + 39 single-reply probes); total reported nodes 2,121,560. Engine name Stockfish 16 and NNUE recorded. No particular external AI host or Windows runtime tested.

Artifact [16006338830](https://github.com/WhoSia/C3X/actions/runs/47696478865/artifacts/16006338830). ZIP SHA256 025b27652aa98a4d9141b54a8f09433b67e83482d032c10efd81e97d4e8671b2; receipt JSON SHA256 bbfb6e4d47b5763c0c65fb56e9d74891d74fba5d3250f497e0bfda8792f98fa8; downloaded archive matched both hashes, ZIP CRC clean. Drive archive not performed.

## Frozen finite first-reply diagnostic
Existing R88 exposed b5 FEN (see script). Fixed candidate b7b5; enumerate all 39 legal opponent replies; independently constrain one reply per probe at 40k requested nodes and retain up to eight root-relative plies. Plan witness: our b5b4 adds a geometric attack to the occupied opponent c3 knight square. Original initial assistant selected h3, Qe1, f3; all 3 contained the witness. Reprobes used different search budgets from the initial sampled reply search (20k vs 40k) and are not a parity test.

| Outcome | Count |
| --- | ---: |
| Observed witness | 12 |
| Full 8-ply line without witness | 22 |
| Shorter line without witness | 5 |
| Previously sampled replies with witness on reprobe | 2/3 |
| Other replies with witness on reprobe | 10/36 |

Qe1 and h3 retain the witness, f3 has a two-ply upper-bound PV, so its missing witness is censored, not a genuine contrary trajectory. Four probes report score bounds; no bound values are used as exact CPs. All 12 observed witnesses were in full-horizon lines. A lack of witness is not proof of impossibility or lack of strategic intent. Enumerating first replies is not exhaustive game-tree search. This single exposed position is a diagnostic, not generalization.

## Post-hoc competitive-reply audit
New pure module product/c3x_plan_audit.py; local copy blob SHA 855a6d94e41ff06ea87c061922bd2ff4591c2909 verified against main. Executed against downloaded native receipt. Among 35 unbounded CP reports the minimum was +248 (g4, root mover POV); a post-hoc +30cp window includes 13, of which 5 full-horizon lines lack the witness: Kb1 +257, f4 +265, Bh3 +265, Rhe1 +266, h4 +270. The f3 upper bound may change the actual comparative ordering; no claim of true best reply or exact minimax value. All scores are finite-search estimates. Threshold chosen after inspection, so exploratory.

Uniform without-replacement baseline at k=3 over the observed finite set:
- 22 full nonwitness replies: probability of at least one = 1-C(17,3)/C(39,3) = 0.92559361.
- 5 competitive full nonwitness replies: 1-C(34,3)/C(39,3) = 0.34522377.
These are exact combinatorial properties of the recorded finite set, not measured performance of a proposed selection algorithm. No independence across replies or positions assumed.

## Research decision
Do not promote a sampled-unanimous concrete follow-up to a generally robust plan.
Use separate axes: first-reply coverage, horizon/censoring, opponent relevance,
evidence recurrence, and comparison with alternative realizations. Next:
preregister a fresh completed-game cohort, compare PV-only/top-k/random and a
counterexample-directed response policy at matched requested budgets; measure
competitive nonwitness detection and false plan promotion. Include quiet cases,
distinct actions with the same strategic effect, and delayed/transient effects
from R87. Preserve causal and learner HOLD gates. Build this in the harness
rather than spending the current loop on browser styling.
