# Paper mainline, Stage 1: which one paper — 2026-12-24

Claude, base main e75a12fe. Paper mainline Stage 1
([workflow](../reference/PAPER_MAINLINE_WORKFLOW.md)). Claims are named by their
id in the [Stage 0 ledger](PAPER_STAGE0_EVIDENCE_LEDGER_20261224.md); no number
here is new unless marked.

**Choice.** The paper is M1: *a reason for a move can be tested by forbidding
it*. Before a draft it must survive one test it has not faced: whether a much
cheaper rule gives the same answers (see "The attack to answer first").

## Four candidates

Scores are my estimates of priority, not measured chances of success.

| | M1 Forbid the reason | M2 Most differences are noise | M3 Compare or intervene | M4 Human mistakes have a story |
|---|---|---|---|---|
| Question | When an engine prefers A to B, can a named move be shown to be the reason? | How often is there anything to explain? | Do concept prices from comparing positions survive changing one thing? | Do reasons fit the mistakes people make, and not equally bad others? |
| Claim | Forbidding the named move and searching again separates reasons from moves that only stand in the line; this agrees with solved endings and carries over to a second engine | About half of ordinary comparisons, and many best-move changes, are within search noise | For some concepts yes, for others the comparison is ten times too large | Yes, on two groups of masters |
| Evidence | P1, P2, P3, P4; S1, S2, S3 | S5, S10, S12, S13 | S15, S16, S17, S18 | S7, S8 |
| Strongest counter-evidence | F4: wide bans "explain" almost anything; in P1's silences the true reason was often outside the lines | the noise band is our definition | F13: one of four concepts not shown | F9: threat or trap alone fails; F8: the annotator control failed |
| Missing | the cheap-rule test; intervals for unions; a per-sample table | another engine family | search, a second network | independent annotations |
| Novelty risk | medium, see below | high: engine noise is well known | medium | high: Biswas and Regan |
| Sessions to a draft | 4 | 5 | 6 | 8 |
| Learner sentence | "A is better because of ...Nb6; without that move the gap falls to 15" | "these two moves are equally good here" | "a pawn that attacks your knight costs about 67 cp" (S16) | "it looks best until depth 7, but overlooks R1f6+" |
| Estimate | 0.80 | 0.55 | 0.60 | 0.45 |

M1 wins because its evidence is of two unlike kinds, exact truth and a second
engine, both with rules fixed in advance, and because it asks for the least new
work. M2 becomes a section of M1: a method that says "no difference" in half of
the cases must say so first.

## The nearest earlier work

Read in the original here, to the extent given. "First" is claimed nowhere.

| Work | What it does | What M1 adds or lacks |
|---|---|---|
| Krarup et al., JAIR 2021, [arXiv 2103.15575](https://arxiv.org/abs/2103.15575) (sections 1 to 4.2) | "Why A rather than B?" in planning: turn the question into a constraint, solve the restricted problem, show both plans | The idea of restricting and solving again is theirs. There the user names the foil and judges the plan; here the restriction is a test with a threshold, a control and a truth check. It has user studies; M1 has none |
| Baier and Kaisers, *Towards Explainable MCTS*, AAAI workshop 2021 ([library copy](https://drive.google.com/file/d/1w6GBaN-dr1-Ei3mFeco8SMIY4NYYPn8a/view); searched for its passages on constraints and contrast) | For a game search: "expect response" does the whole search again under a constraint on the opponent's answer and contrasts both results | Closest in setting: a constrained second search explains a move. There the constraint fixes a reply the user expects, and no test says when a difference counts |
| Choudhury et al. 2026, [TRACE-Chess, arXiv 2611.36459](https://arxiv.org/abs/2611.36459) ([study note](https://app.notion.com/p/42eef561cf92818eac53c944c3b2ddcd); original not reopened) | A language model explains from a selected search tree; claims are checked against the board | A true fact need not be the reason. M1 tests the reason, but writes plain sentences and has no human ratings |
| *Explaining Chess and Go with Discovered Motifs* 2026, [arXiv 2610.23166](https://arxiv.org/abs/2610.23166) (sections 1 to 5.4) | Motifs that separate positions after the better and the worse move, judged on new positions; 15 titled players compare explanations | Says itself that it does not measure the engine's reasoning. M1 names one move, not a concept |
| Anantharaman, Campbell and Hsu, *Singular Extensions*, AIJ 43, 1990 (Definition 2.3; added after Stage 1) | A move is singular if it beats every other by a margin; then it is searched deeper | The ancestor of the two-line rule. It compares within one position and forbids nothing |
| DeYoung et al. 2020, [ERASER, arXiv 1911.03429](https://arxiv.org/abs/1911.03429) (section 4.2, through a summary; added after Stage 1) | Erase the words a classifier names as its grounds and see how far the prediction falls, against random words | The same idea outside games: take the reason away and ask again. No case with a known answer |
| Hooker et al. 2019, [arXiv 1806.10758](https://arxiv.org/abs/1806.10758) (introduction, through a summary; added after Stage 1) | Erasing makes inputs the model never saw, so a fall proves little; retrain, and compare with random | The same doubt holds here: chess without one move is not chess. The solved ending answers part of it |
| Miller, AIJ 267, 2019 (sections 2.3, 4.3, 4.4; added after Stage 1) | People ask "why P rather than Q" and undo events in thought | Why the paper always compares two moves |
| Parfenova 2026, [arXiv 2609.22245](https://arxiv.org/abs/2609.22245) (sections 1 to 8) | Can the move be recovered from a language model's explanation? | About a language model's text, not a search |

## The attack to answer first

> Measured the same day: the two rules name different moves, and each is right by
> its own meaning of a reason; the ban carries over better to Stockfish 17.1 ([test](PAPER_CHEAPER_RULES_20261224.md)).

Forbidding the opponent's best reply makes the engine take the second best. So
"the reply explains the gap" may say no more than "the second reply is much
worse", which any engine prints with two lines (MultiPV 2) and no change to its
code. Our controls forbid *random* moves. Those are mostly bad moves, and
forbidding a bad move changes nothing in any method. Beating them does not
answer this attack.

A second cheap rule is to name the first reply of the engine's line without any
test. From the table in [KPK](KPK_TRUTH_20261223.md) it would be right in 68 of
147 comparisons, 46%, and the first follow-up in 66 of 147, 45%, against 126 of
127 for the test (arithmetic on printed counts, new here). So testing beats not
testing. Whether *forbidding* beats *two lines* is open.

If two lines do as well, the paper must recommend them and M1 becomes a paper
about testing reasons by any cheap means. That result would be worth having
before a draft, not after.

## Kind of outlet, for Stage 2

| Kind | Form usually asked for (to be checked at the source) | Fit |
|---|---|---|
| Conference on AI or explainability | short, anonymous, code as supplement | best: method, controls and truth check in few pages; the lack of a human study will be raised |
| Journal | long, full supplement | good: room for the failure table and all samples |
| Preprint only | free form | fallback; when to post is the user's decision |

An education venue is left out: no learner has been studied, by the user's
decision of 2026-12-23.

## Exit gate

| Gate | State |
|---|---|
| 3 to 5 candidates scored, choice explained | yes, four |
| One mainline, two or three [derivatives](PAPER_DERIVATIVE_SKETCHES_20261224.md) | yes, three |
| A learner sentence for each | yes |
| Mainline names three or more core claims, counter-evidence and limits | yes: [claims](../../research/paper_mainline/mainline_claims.md) |
| Three kinds of outlet | yes |

## Limits

The search for earlier work was four web queries and the project's own register;
arXiv's search was unavailable, and the papers on arXiv were read as the arXiv text,
without their figures. Work on "only moves", singular
extensions and causal testing of search was not searched. That belongs to
Stage 2 before any word on novelty.
