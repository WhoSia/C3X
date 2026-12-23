# C3X — Current working state

Updated 2026-12-23 KST through the story audit, aims and defender test. This is a handoff,
not a history: the [previous long version](https://github.com/WhoSia/C3X/blob/3980bf44e22cdd9e157754b37a669a913356416f/docs/research/CURRENT_STATE.md)
and the [evidence index](../RESEARCH_INDEX.md) keep the detail. Limits on size
and focus are enforced by `scripts/check_breadth.py`.
[Intent](../reference/RESEARCH_INTENT.md) · [Targets](PROGRAM_TARGETS.md) · [Rules](../../CLAUDE.md)

## What we are doing

The founding question: *why is this move good, and why slightly better than
that one*, for people who cannot learn from engine lines. Everything else
serves it: reading the engine exactly, finding what it distinguishes, turning
that into sentences that are checked before they are said.

Where that stands: on ordinary decisions, 45% of comparisons do not differ
beyond search noise. When they do, C3X can name one checked move as the reason
in 50 of 80 and, on other games, 50 of 73 cases ([second source](AIM_COVERAGE_20261223.md)).
It cannot yet say why that move is strong. Finished games are told as their decisive scenes:
why a move was natural, which tactic refutes it, what is lost, what the better
move does ([story](GAME_STORY_20261223.md)). For human mistakes it can
name an aim and an overlooked reply; the story fits 26 of 106 played mistakes
and 4 of 106 equally bad unplayed moves, 27 and 7 of 100 on other masters
([test](HUMAN_IDEAS_20261223.md), [examples](../user/CLASSICAL_GAMES_IDEAS.md)). No
learner is being recruited (user, 2026-12-23): human games are the human side.

## Breadth map

| Target | Last | State | Next candidate |
|---|---|---|---|
| Exact computation | 2026-12-23 | SF16 network rebuilt bit-exactly, 1061/1061 native traces; static evals of root children are frozen at iteration 1 | None needed for the product; reuse as a tool |
| Mechanistic features | 2026-12-23 | 15 of 24 textbook concepts priced by the network in two cohorts ([screen](CONCEPT_PRICES_20261223.md)); outpost and passed pawn not shown. Channel probes earlier: no advantage over reply counts | Repeat the prices of loose pieces and king pawns as interventions; the screen is correlational |
| Circuits | 2026-12-23 | One defender moved: 11 cp for an attacked piece; 32 of 1536 units carry 56% of the net effect, 35% of the positive part ([test](LOOSE_DEFENDER_20261223.md)) | Do the same units answer to another concept (king pawns)? |
| Chess concepts | 2026-12-23 | Priced concepts serve as vocabulary for position differences; bishop colour is weak and unused | Pins and passed pawns need an edit that keeps the piece on the board |
| Search and planning | 2026-12-23 | A single move explains 62–68% of separated pairs in two sources; forbidding whole aims does not beat equal controls | Unexplained gaps as sums of small advantages: test additivity, not wider bans |
| Human transfer | 2026-12-23 | `ideas` comments classical games: threat, trap, depth of attraction, overlooked reply. Full story for 26–29% of mistakes, replicated. Threat or trap alone is not evidence of intent | Plans over several moves; only after another target has had its turn |
| Product | 2026-12-23 | `story` and `why` behind the shared application: CLI, web `/story`, MCP. The older `/review` page still uses the sampled comparison | Compare chosen scenes with published annotations (public-domain text needed); then retire or merge `/review` |

## Unit log

| Date | Unit | Target | Topic | What a learner can read |
|---|---|---|---|---|
| 2026-12-23 | [Castling mechanism](CASTLING_MECHANISM_20261223.md) | Search and planning | castling | castling matters as a later option, not as the next move |
| 2026-12-23 | [Bishop colour, static](BISHOP_COLOUR_SWAP_20261223.md) | Chess concepts | bishop | pawns on the bishop's colour cost a little, apart from blocking |
| 2026-12-23 | [Bishop colour, search](BISHOP_COLOUR_SEARCH_20261223.md) | Chess concepts | bishop | the same holds at depth 12 |
| 2026-12-23 | [Castling sentence](CASTLING_CLAIM_20261223.md) | Product | castling | "this comparison depends on castling kingside", when checked |
| 2026-12-23 | [Reason survey](REASON_COVERAGE_20261223.md) | Product | reasons | "A is better because of this move; without it the gap falls to x" |
| 2026-12-23 | [Human ideas](HUMAN_IDEAS_20261223.md) | Human transfer | human ideas | "it aims at Qh2 mate and looks best to depth 7, but overlooks the second rook check R1f6+" |
| 2026-12-23 | [Traps and replication](HUMAN_IDEAS_20261223.md) | Human transfer | human ideas | "if the opponent takes the bait ...b5, Nxb5 punishes it" |
| 2026-12-23 | [Concept screen](CONCEPT_PRICES_20261223.md) | Mechanistic features | concepts | "the network counts doubled pawns, loose pieces and the bishop pair" |
| 2026-12-23 | [Game story](GAME_STORY_20261223.md) | Product | commentary | whole scenes: "best down to depth 16, but Rxe7+; Qh3 would have held" |
| 2026-12-23 | [Story and reason audit](STORY_END_AUDIT_20261223.md) | Product | commentary | "after this line White is winning" is now checked at the end of the line; one wrong losing move withdrawn |
| 2026-12-23 | [Aims](AIM_COVERAGE_20261223.md) | Search and planning | reasons | none from aims; "better because of this move" holds on tournament games |
| 2026-12-23 | [Defender](LOOSE_DEFENDER_20261223.md) | Circuits | loose pieces | "an attacked piece loses value when its last defender steps away" |

## Closed or parked

- Castling as an explanation source: 1 of 80 separated comparisons. Closed;
  the check stays available. The opening question about e4, d4 and b4 without
  rights remains open only for the user's exact position.
- Forbidding whole aims: 65 of 73 "explained", but 33 by equal bans elsewhere.
- Pawn breaks as a separate source: no coverage beyond reply and follow-up.
- Quality loss from refreshed static evals: not replicated on 2400 roots.
- Odd RBF, kernel and sparse probes on the exposed B/C cohort: negative; no
  retuning without a changed hypothesis.
- July M4 and September M3v2 prospective predictions: did not improve M0.

## Evidence boundaries

- Best-move flips have a noise floor: +1 internal unit flips 17–21% of best
  moves when all root children move, 7% when one does. Measure it per harness.
- Compare CP only at equal reported depth and equal MultiPV width. MultiPV rows
  not updated in an iteration are printed with old scores.
- A channel intervention that reaches search only through the output equals a
  scalar shift of the same size. Pair controls by dose.
- Exact Shapley and swap arithmetic describe the network's number, not a
  mechanism, a search result or advice.
- A ban wider than one move needs a control of equal width.
- Judge a line by its last position, not by the score of its first move.
- An average effect is not a reason in one position.
- B/C, July and September cohorts are exposed. The TWIC 1665 file has now fed
  six studies; new confirmations should come from another source.

## Holds and user actions

- Fresh games: rozim/ChessData on GitHub (pgnmentor mirror) can be cloned here;
  most of its player files are still unread.
- Exact PGN or FEN of the user's b4 example, and a Stockfish 20 dev binary.
- Literature: [missing register](https://docs.google.com/document/d/163NnGfwurMuP8ihqBphrns2v3fWYw956yCLgPoDYGwY/edit); Tomašev et al. 2020 bytes not acquired.

## Working notes

Verification: `scripts/verify_local.py --mode full`. Zero skips need
`C3X_STOCKFISH`, `C3X_CASTLING_ENGINE`, `C3X_SF16_SRC`, `C3X_SF16_NET`,
`C3X_R82_DIR` ([archive](https://drive.google.com/file/d/12swpnpiszOezB0y7Gim7ZXyiazPidCfG/view), `inputs/`)
and the MCP SDK. Long runs need a checkpoint file: one run was lost to a
container restart. Records: [Notion Lab](https://app.notion.com/p/3c4ef561cf92817ab76bcab15e7d1faf) ·
[ledger](https://app.notion.com/p/425ef561cf928191be10d1f82d7e322a) · [Study Library](https://app.notion.com/p/42eef561cf928185a465f396bb365054).
