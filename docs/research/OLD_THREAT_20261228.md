# The move that let the reply in — 2026-12-28

Claude, base main cb9a055b. Target: Product, column 3 of the
[guide](../reference/COMMENTARY_GUIDE.md). `story` named the reply that punishes a mistake,
but not whether it was there before. It can now say:

> `r1r3k1/2q1bppp/3p1n2/p2Pn3/1p3BP1/1N2Q2P/PPP4R/1K1R1B2 w - - 0 19`, Pitl–Van der Weide 2007.
> 19.Qd2 Nf3 costs almost two pawns. **Before this move ...Nf3 did not work: the queen on e3
> guarded f3.**

Until today that scene said only "it does not collapse in one move".

**Answer.** Let the mover pass instead of making his mistake, and play the punishing reply. In
358 of 1008 mistakes the reply then does not work: the mistake let it in. Where the board shows how
(a guard left, a line opened) `story` says so; a second engine agreed in 66 of 66. The opposite
sentence, "the threat was there already", fits 271 mistakes, 27% [24, 30], and 17.1 agrees in 65
of 68, but it **missed its control and is not told**.

## Test

[old_threat.py](../../research/active/dynamics/old_threat.py), rules pushed in 962d45a1 before
any search on these games; code under test [c3x_old_threat.py](../../product/c3x_old_threat.py).
1640 games of 2007, 1323 of them eligible, one mistake per game: at least 80 cp lost at depths 14,
15 and 16. STOOD: after the pass the reply costs at least 80 cp and half of the loss, and it takes,
checks or prepares something. NEW: it costs less or is illegal, and a guard or line explains why.

| Of 1008 mistakes | STOOD: a threat already | NEW: let in by the move |
|---|---|---|
| By the pass alone | 382 | 358 |
| With a visible sign, the registered count | 271, 27% [24, 30] | 90, 8.9% [7.3, 10.8] |
| Stockfish 17.1 says the same of that reply | 65 of 68, 96% [88, 98] | 66 of 66 [94, 100] |
| Played / equally bad unplayed move (809 pairs) | 223 / 290, -8 points [-11, -5] | 78 / 83, -1 [-3, 2] |
| Verdicts as registered | USEFUL, TRUST, LESS | SOME, TRUST, SAME |

In the other 268 mistakes it takes a trade (106), the moved piece itself (88), a check (21) or
disagreeing depths (53).

**The control.** The opponent's best reply to the *better* move punishes nothing. Asked in the same
way, it was "a threat already" in 76 of 542 cases, the punishing reply in 171. The rule wanted more
than twice as many: 171 - 2 x 76 is +3.5 points [-3.3, +10.5]. **SPECIFIC: UNCLEAR**, so STOOD stays
out of `story`. All gates pass: both `bench` numbers, three mistakes repeated identically.

## Reading

- **NEW, all 77 with a sentence.** (13 of the 90 have no clear count of punishing replies.) Six
  named a guard in name only: after 9...g6 10.Bh6 "the pawn on g7 guarded h6", but taking there
  loses. Found by asking the engine, after the result: the guard must now be within 50 cp of the best
  answer after the pass. In 47 the guard is the best answer, in 7 nearly, in 17 the reply was
  illegal; 71 remain. "Was no threat" became "did not work" or "could not be played", because
  some replies are quiet king moves.
- **In whole scenes.** Read again to depth 20 as `story` does, 67 of the 77 are still errors and
  46 scenes carry the sentence, 8 of them with no confirmed refutation until now. That is about one
  mistake in twenty. All 46 were read; none was false or empty. It is left out where the text has
  just named the same guard for the better move.
- **STOOD, 40 read.** Most are what a coach would say ("hxg5 was coming"). The rule was not bent
  for that.

## What it means

- A learner has two different questions to ask before a move: *what does he want?* and *what
  does my move leave?* A scene can now point at the second one with a checked fact.
- Do players overlook standing threats? **Less** than equally bad random moves would: 28% against
  36% of the pairs. People do look at threats, and "players miss threats that are already
  there more than chance" must not be said.
- Exploratory: opponents punished the mistake in 82% of STOOD, 84% of NEW and 86% of all others, so a
  threat that stood is not found more often. By Elo the STOOD share varies from 22 to 30% without order.

## Limits

- A pass is a thought experiment; where every legal move hurts, it flatters the position.
- The registered control may ask too much: the reply to the better move can have been a real
  threat too, one that the better move meets. In 30 of the 76 cases both stood. That is a guess
  made after the result and would need new games and a better control.
- "Guarded" is a fact of the board plus one search after a pass. It is not shown that leaving
  the guard is the only reason for the loss.
- The counts in the table come from the code of 962d45a1; the guard check was added afterwards, so a
  rerun with the present code gives fewer NEW.
- Depths 14 to 16, one engine family, no history, rated players. Corus 2007 is inside the file and was
  read before for another question. Nobody but the author has read the sentences.
- The preregistration let the sentence follow "the very reply that the scene has named". Reading that
  as "named or first in the line shown" was decided after the result, on Pitl's scene.

Result files (Drive, gzip), SHA-256 of the JSON:
[rows](https://drive.google.com/file/d/1me7ns_ljIrrW6heaklaCRSiNtBL0tx1A/view)
21c771924bb6ee7cc7e3ae046e9a411ac964bfe227d7779b4afc9eb3e798a415,
[whole scenes](https://drive.google.com/file/d/10I3Vr1RiqUv6y3XQLz29VhcukHv2GMeJ/view)
f38a2213a4df6645a3a78de6a9524c35c7d191b1fc52d55c84d7748d337ea94e.
