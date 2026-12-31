# C3X — Current working state

Updated 2026-12-30 KST, commentary first ([guide](../reference/COMMENTARY_GUIDE.md)). This is a handoff,
not a history: the [previous long version](https://github.com/WhoSia/C3X/blob/3980bf44e22cdd9e157754b37a669a913356416f/docs/research/CURRENT_STATE.md)
and the [evidence index](../RESEARCH_INDEX.md) keep the detail. Limits on size
and focus are enforced by `scripts/check_breadth.py`.
[Intent](../reference/RESEARCH_INTENT.md) · [Targets](PROGRAM_TARGETS.md) · [Rules](../../CLAUDE.md)

## What we are doing

The founding question: *why is this move good, and why slightly better than
that one*, for people who cannot learn from engine lines. Everything else serves it: reading the engine exactly, finding what it
distinguishes, turning that into checked sentences.

**Recounted 2026-12-25:** without recaptures one checked move explains 510 of 998 separated comparisons in the two largest samples, 51% ([recount](RECAPTURE_RECOUNT_20261225.md)); was 57 to 68% ([count](BETTER_MOVE_20261224.md)).

On ordinary decisions, 45 to 50% of comparisons do not differ
beyond search noise. When they do, a second pass over
later moves and pairs of replies adds 106 of 225 silences ([test](FRESH_SILENCES_20261224.md)).
Stockfish 17.1 confirms 84% and contradicts no preference
([second engine](SECOND_ENGINE_20261223.md)); in solved pawn endings 137 of 138
are right, if a reason is a move the line can never do without; half must also
be played at once. Comparing the engine's two best moves names other reasons and
carries over worse to SF17.1, 65% against 87% ([two rules](PAPER_CHEAPER_RULES_20261224.md)). The paper mainline is chosen:
[claims](../../research/paper_mainline/mainline_claims.md), [outlets](PAPER_TARGET_VENUES_20261224.md). For 53% of the early reasons it
says what the move does: the material it wins or the blow it prepares ([test](WHY_STRONG_20261224.md)). Finished games are told as their decisive scenes:
why a move was natural, which tactic refutes it, what is lost, what the better
move does ([story](GAME_STORY_20261223.md)). Which moves deserve a scene was
wrong until two annotators were asked ([match](ANNOTATOR_MATCH_20261223.md)). For human mistakes it can
name an aim and an overlooked reply; the story fits 26 of 106 played mistakes
and 4 of 106 equally bad unplayed moves, 27 and 7 of 100 on other masters
([test](HUMAN_IDEAS_20261223.md), [examples](../user/CLASSICAL_GAMES_IDEAS.md)). No
learner is recruited (user, 2026-12-23): human games are the human side.

## Breadth map

| Target | Last | State | Next candidate |
|---|---|---|---|
| Exact computation | 2026-12-28 | SF16 network rebuilt bit-exactly, 1061/1061 native traces; static evals of root children are frozen at iteration 1 | None needed for the product; reuse as a tool |
| Mechanistic features | 2026-12-28 | 15 of 24 concepts priced by comparison ([screen](CONCEPT_PRICES_20261223.md)); as interventions: pawn attacks knight 67 cp, doubled pawn 27 (few pieces 42, else 16), neighbour pawn 17 ([test](PAWN_NEIGHBOURS_20261224.md)), defender 10, blocked pawn 7, king pawn against the queen not shown ([panel](CONCEPT_UNITS_20261223.md)); open file not shown ([test](PAIR_AND_FILE_20261224.md)). Bishop pair, in the search of two engines: 14 to 18 cp on a full board, 39 with 17 to 24 men, 62 to 68 with fewer ([test](BISHOP_PAIR_MEN_20261228.md)) | Ask the search, with a control, about the open file: the network alone missed the pair |
| Circuits | 2026-12-23 | One defender moved: 11 cp for an attacked piece; 32 of 1536 units carry 56% of the net effect, 35% of the positive part ([test](LOOSE_DEFENDER_20261223.md)) | [Pin swaps](PIN_MICROSTRUCTURE_20261223.md): immobile/mobile top32 overlap 12; cross-transfer; [relative pin](RELATIVE_PIN_INTERACTION_20261223.md) reverses mean sign. Rotate to third attack or fresh matched concepts |
| Chess concepts | 2026-12-26 | What a refutation at depth 20 does: a tactic for 18 of 113, a confirmed threat or needed second move for 53 of the other 95; SF17.1 84% ([test](REFUTATION_WORDS_20261224.md)). The 42 silent: 18 quiet piece moves, 14 captures, 6 pawns, 3 king, 1 check; 17 end without queens, 7 trade; SF17.1 names 11 and keeps a pawn for 3 more, 28 stay silent ([test](SILENT_REFUTATIONS_20261226.md)). What a named move does: wins material 31%, threatens 29%, stops 15% (held back: two solved cases) of 252; SF17.1 confirms 83% and 82% of the first two ([test](WHY_STRONG_20261224.md)). Priced concepts serve as vocabulary for position differences; bishop colour is weak and unused | A preregistered fresh-series test of the 11 words and 3 pawns. Prevention: the better move stops the explaining reply in 77%, no more than other replies ([test](PREVENTED_REPLY_20261223.md)). Reasons tested against exact pawn endings |
| Search and planning | 2026-12-30 | Given Stockfish's two lines a model confirms 27 of 56 reasons against 19 without, but 7 of the 10 gains copy the engine's own option; without it 11 against 10, p = 1.0 ([v2](LLM_REASONS_V2_20261230.md)). A single early move explains 51% of separated pairs in the two largest samples without recaptures, 57–68% before ([recount](RECAPTURE_RECOUNT_20261225.md)); 84% hold in SF17.1; a later move or two replies together explain 47% of the rest, random bans 13%, 77% and 72% hold in SF17.1 ([test](FRESH_SILENCES_20261224.md)). Whole aims and reply plus follow-up fail | The two smaller samples not recounted yet. [Draft 2](PAPER_DRAFT2_KO_20261224.md) is paused (XAI 2027, due 02-01) |
| Human transfer | 2026-12-28 | Right square, wrong piece: 39 of 1815 mistakes, SF17.1 32 of 36, told in `story`; right piece, wrong square fits unplayed moves as often and is not told ([test](HALF_RIGHT_20261228.md)). After 45% of mistakes one single reply punishes; opponents found it 81% of the time, no worse if it is quiet, 74% if the engine needs more than depth 6 ([test](ONLY_REPLY_20261225.md)). `ideas`: full story for 26–29% of mistakes, replicated. Threat or trap alone is not evidence of intent | [Human reason corpus](HUMAN_REASON_CORPUS_20261224.md): get the source, then match reasons blind; plans over several moves later |
| Product | 2026-12-28 | `story` and `why` behind the shared application: CLI, web `/story`, MCP. `story` says how a mistake let the reply in: a guard left or a line opened, 71 of 1008 mistakes, SF17.1 66 of 66. "The threat stood already" fits 27% but missed its control, not told ([test](OLD_THREAT_20261228.md)). The older `/review` page uses the sampled comparison. Reasons for quiet errors: HOLD ([test](STORY_REASONS_20261224.md)) | The 41 of 114 mistakes without any reply as reason; retire `/review`. No "good moves all meet the threat" test: a move within 50 cp of best cannot lose 80 cp to any reply, so it holds by definition and is no control for the standing threat |

## Unit log

Older units are in the ledger of the paper.

| Date | Unit | Target | Topic | What a learner can read |
|---|---|---|---|---|
| 2026-12-24 | [Right idea](RIGHT_IDEA_20261224.md) | Human transfer | human ideas | "right idea, a move too early" is no longer said: 26% in the lines, 4% when asked |
| 2026-12-24 | [Better move](BETTER_MOVE_20261224.md) | Product | commentary | "25.Rb1 runs into ...Nxd3; after 25.Bf1 the bishop has left and cannot be taken" |
| 2026-12-24 | [Refutation words](REFUTATION_WORDS_20261224.md) | Chess concepts | purpose of a move | "33.Rxb7 runs into ...Qf2, which threatens ...Qg2+, a fork of king and rook" |
| 2026-12-24 | [Reply words](REFUTATION_WORDS_20261224.md#the-same-words-for-small-mistakes) | Product | purpose of a move | "Nf3 runs into ...e4, which threatens ...exf3; after Qd3 the queen guards e4 and takes there" |
| 2026-12-25 | [Only reply](ONLY_REPLY_20261225.md) | Human transfer | difficulty | "after 13...Qd5 White must answer 14.Rh4 at once; any other move gives half of the gain away" |
| 2026-12-25 | [Recapture recount](RECAPTURE_RECOUNT_20261225.md) | Search and planning | reasons | a move that only takes back is no reason; 51% have one, was 58% |
| 2026-12-26 | [Silent refutations](SILENT_REFUTATIONS_20261226.md) | Chess concepts | refutation words | a wordless refutation is usually a quiet piece move; SF17.1 names 11 of the 42 |
| 2026-12-27 | [Sharded runner](C3X_HYBRID_SHARDED_RUNNER_20261227.md) | Product | sharded runner | none yet; laptop shards push small result files for G1 or exploratory runs |
| 2026-12-28 | [Half right](HALF_RIGHT_20261228.md) | Human transfer | human ideas | "taking on e5 is right, but with the knight, not the bishop" |
| 2026-12-28 | [Wrong worry](WRONG_WORRY_20261228.md) | Human transfer | human ideas | none; "you stopped something that was nothing" is too rare to be told |
| 2026-12-28 | [Bishop pair and men](BISHOP_PAIR_MEN_20261228.md) | Mechanistic features | piece features | "two bishops are worth more than twice one, most of all with few men on the board" |
| 2026-12-28 | [Pair in place](BISHOP_PAIR_MEN_20261228.md) | Product | piece features | not "the pair counts here": a search says it nearly as often without a pair |
| 2026-12-28 | [LLM reasons](LLM_REASONS_20261228.md) | Search and planning | grading model commentary | "the commentary says because ...Bxh3; forbid it and the advantage goes, so the reason holds" |
| 2026-12-28 | [Let in or there before](OLD_THREAT_20261228.md) | Product | commentary | "before 19.Qd2 the move ...Nf3 did not work: the queen on e3 guarded f3" |
| 2026-12-28 | [4-axis margins](../../research/active/c3x_4axis/C3X_4AXIS_160ROW_DOGFOOD.md) | Exact computation | tool defect | none; KPK c4 may no longer be called unique by a centipawn gap: no engine showed one |
| 2026-12-28 | [G1 forbid gate](../../research/active/sharded_runner/README.md) | Search and planning | tool defect | none; a stock Stockfish 16 passed the G1 gate and would have made every move look unexplained |
| 2026-12-30 | [LLM reasons v2](LLM_REASONS_V2_20261230.md) | Search and planning | grading model commentary | "with the lines the model mostly names the engine's own option; reasons outside it do not rise" |
| 2026-12-31 | [Castling sixteen](CASTLING_SIXTEEN_20261231.md) | Exact computation | castling sixteen | none; 16 rights masks on a rule oracle, synthetic static baseline |
| 2026-12-31 | [Claim guard replay](CLAIM_GUARD_REPLAY_20261231.md) | Product | grading model commentary | none; a guard removal is still not a model error |
| 2026-12-31 | [Table 1 rerun](../../research/paper_mainline/table1_rerun.py) | Search and planning | paper | none; Table 1 and the b3 "88 of 111" reproduce exactly from a rebuilt engine whose SHA-256 equals the manifest pin |

## Closed or parked

- "Worried about the wrong thing": 31 of 1815 mistakes, 7 visible on the board ([count](WRONG_WORRY_20261228.md)).
- Castling as an explanation source: 1 of 80 separated comparisons. Closed;
  the check stays. The e4, d4, b4 question is open for the user's position.
- Forbidding whole aims: 65 of 73 "explained", but 33 by equal bans elsewhere.
- Reply and follow-up forbidden together: 48 of 225, its controls 36. Not offered.
- Missed material as a reason of its own: 2 of 76 mistakes, reversed control 2. Playing on at low depth: 6 falls, control 6. Tried by hand.
- Pawn breaks as a separate source: no coverage beyond reply and follow-up.
- Quality loss from refreshed static evals: not replicated on 2400 roots.
- Odd RBF, kernel and sparse probes on the exposed B/C cohort: negative; no retuning without a new hypothesis.
- July M4 and September M3v2 prospective predictions: did not improve M0.

## Evidence boundaries

- Best-move flips have a noise floor: +1 internal unit flips 17–21% of best
  moves when all root children move, 7% when one does. Measure per harness.
- Compare CP only at equal reported depth and width. MultiPV rows
  not updated in an iteration are printed with old scores.
- A channel intervention that reaches search only through the output equals a
  scalar shift of the same size. Pair controls by dose.
- Exact Shapley and swap arithmetic describe the network's number, not a
  mechanism, a search result or advice.
- A ban wider than one move needs a control of equal width.
- Judge a line by its last position, not the score of its first move.
- A shift of a few moves is no neutral control: errors come in clusters.
- An average effect is not a reason in one position.
- The static network alone can miss what the search prices; ask both before removing a sentence.
- Pin and pawn-pair screens reuse exposed B/C roots with synthetic relocations; prevalence in ordinary games and causal attribution are HOLD.
- B/C, July and September cohorts are exposed. TWIC 1665 fed
  six studies; new confirmations need another source.

## Holds and user actions

- Paper: author 김우준 (user, 2026-12-24); he rewrites the draft in Notion, leave his text alone.
- Fresh games: rozim/ChessData can be cloned here; most player files are unread. Bundesliga, Britbase and ChessNostalgia 1941–1960 are read.
- Annotated games with variations, to compare our reasons with a human's: none
  in the mirror. Hastings 1895 is the candidate, site HTTP 403: please attach
  [the file](https://saund.org.uk/britbase/pgn/189508hast.pgn).
- Exact PGN or FEN of the user's b4 example, and a Stockfish 20 dev binary.
- Stockfish 18/19 networks (`nn-c288c895ea92.nnue`, `nn-1a298aa575a0.nnue`): Git LFS
  blocked; attach them or allow the host.
- Literature: [missing register](https://docs.google.com/document/d/163NnGfwurMuP8ihqBphrns2v3fWYw956yCLgPoDYGwY/edit); Tomašev et al. 2020 bytes not acquired.

## Working notes

Verification: `scripts/verify_local.py --mode full`. Zero skips need
`C3X_STOCKFISH`, `C3X_CASTLING_ENGINE`, `C3X_SF16_SRC`, `C3X_SF16_NET`,
`C3X_R82_DIR` ([archive](https://drive.google.com/file/d/12swpnpiszOezB0y7Gim7ZXyiazPidCfG/view), `inputs/`)
and the MCP SDK. Long runs need a checkpoint: one was lost to a
container restart. Records: [Notion Lab](https://app.notion.com/p/3c4ef561cf92817ab76bcab15e7d1faf) ·
[ledger](https://app.notion.com/p/425ef561cf928191be10d1f82d7e322a) · [Study Library](https://app.notion.com/p/42eef561cf928185a465f396bb365054).
