# The units for "defended" share work with pawn attacks, not with blockades — 2026-12-23

Claude, base main 08c28a3d. Program target: Mechanistic features. A learner can
now read: "a pawn that attacks your knight costs you about 67 cp in the
network's eyes, in the very same position", and "your own piece in front of
your pawn costs about 7".

**Answer.** Three of four concepts have a price when only that one thing is
changed. The 32 units that carry the price of a defender are neither a part of
their own nor a general one: **MIXED**. They overlap with the units for a knight
under pawn attack and have nothing to do with a blocked pawn. For the pawn in
front of the king, the question that started this, no price was shown, so its
units cannot be judged.

## Design

[concept_units.py](../../research/active/inspector/concept_units.py), rules
committed before any evaluation. Each case changes the place of one piece and
asks how much another piece's value depends on it, as in the
[defender test](LOOSE_DEFENDER_20261223.md). 12,000 new positions, eight modern
players. Units are chosen on set 1 and judged on set 2; the defender's 32 units
come unchanged from the earlier study.

| Gate | Result |
|---|---|
| Evaluation against the audited one | 200 of 200 |
| Interaction in the accumulators | 0 |

## Prices, cp with 99% intervals

| One change | Set 1 | Set 2 | Verdict | Screen by comparison |
|---|---|---|---|---|
| Enemy pawn steps so that it attacks the knight | 67.3 [60.3, 74.5] | 67.1 [59.7, 74.6] | SHOWN | 118, 115 |
| Last defender of an attacked piece leaves | 11.1 [6.5, 15.6] | 9.1 [4.8, 13.3] | SHOWN again | 104 to 192 |
| Own piece steps in front of a pawn | 6.6 [5.6, 7.7] | 7.0 [5.9, 8.0] | SHOWN | 3.2, 4.8 |
| King's pawn at home, enemy queen on the board | 1.6 [-0.2, 3.3] | 1.2 [-0.6, 3.1] | NOT_SHOWN | 28, 31 |
| Same with a pawn far from the king (control) | -8.0 | -8.5 | | |

The last row but one asks whether the pawn's place matters more *because* of the
queen. It does not ask what the pawn itself is worth; the screen's +28 may still
be right for that. The [screen](CONCEPT_PRICES_20261223.md) and the intervention
disagree by a factor of ten for defenders, by less than two for pawn attacks and
blocked pawns. Correlation was a poor guide for one concept and a fair one for
two.

## Units: share of a price removed on set 2

| 32 units of … | Defender | Pawn attacks knight | Blocked pawn |
|---|---|---|---|
| Defender | **70%** | 14% (chance: up to 9%) | 5% (4%) |
| Pawn attacks knight | 40% (8%) | **59%** | 3% (4%) |
| Blocked pawn | 0% (5%) | 2% (4%) | **58%** |

In brackets: what 95% of random sets with equal dose stay below. The defender's
units and the knight's share 7 of 32; about one would be expected by chance. The
blocked pawn shares none with either. When the defender's units are chosen
again on these games, 18 of 32 are the same.

So there is a group for "this piece is under fire", used by both kinds of
attack, and a separate one for "this pawn cannot move". By the registered labels
the defender's units are PARTLY involved in both; for the blocked pawn that is 5%
against a chance level of 4% and should not be read as a link.

## Exploratory

Whose move it is matters again: a knight attacked by a pawn costs 97 and 84 cp
with the opponent to move, 50 and 57 with the owner to move; a missing defender
22 and 15 against 4 and 5.

## Limits

Averages, one network, no search. Units were picked for a positive effect, so
shares flatter them. "Under fire" is our name for an overlap of two concepts;
a third kind of attack would test it.
