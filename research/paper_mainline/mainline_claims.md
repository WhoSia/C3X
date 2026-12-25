# Mainline claims and their evidence

Working title: *Testing the reason for a chess move by forbidding it*. Ids are
rows of `claim_ledger.json`. A sentence enters the draft only with its ids.

| Part | Claim | Evidence | What stands against it |
|---|---|---|---|
| 1 | About half of ordinary comparisons are within search noise; no reason is given there | S5, X3 | the share differs by source, 44.5 to 50.3% |
| 2 | One forbidden move removes at least half of a clear difference in about half of cases once recaptures no longer count, a random one almost never | P3, S1, S2, S5, X2 | F4: wider bans remove differences anywhere; random moves only test the noise band, a cheap rule names none of them either ([test](../../docs/research/PAPER_CHEAPER_RULES_20261224.md)) |
| 3 | In a solved ending the named reasons are true, if a reason is a move the line can never do without | P1 | if it must be played at once, about half are (111 of 205); one tiny ending; 11 of 138 were random moves; silence is right only about half of the time |
| 4 | A second engine gives the same reasons | P2, S3 | same program family; F7: newer versions not asked |
| 5 | Half of the silences have a later or a double reason | P4, S3, X4 | one in eight silences also gets a reason from random moves; F2 |
| 6 | What the method does not say | F1, F3, F4, F6, F7, F8 | part of the paper, not an appendix |

Measured on 2026-12-24: forbidding and comparing the engine's two best moves name
different moves (agreement 0.50, the ban with itself 0.88). Each is right by its
own meaning of "reason". In Stockfish 17.1 the ban's reasons hold in 99 of 114
cases, those of two lines in 60 of 93. The draft leads with the ban, defines a
reason as a move the line can never do without, and shows the other rule beside it.

Measured on 2026-12-25: with recaptures no longer counted, the two largest samples
give 510 of 998 separated comparisons, 51.1% [48.0, 54.2], against 58.4% as counted
([recount](../../docs/research/RECAPTURE_RECOUNT_20261225.md)). The 59% of the Stage 0
snapshot is superseded; the online and tournament samples were not recounted.

Not claimed: that the text teaches, that a named move is the only reason, that
the network "thinks" the reason, that anything is first.
