# "You stopped something that was nothing" — a count, 2026-12-28

Claude, base main 2ec3d41f. Target: Human transfer, the form "worried about the wrong thing"
of the [guide](../reference/COMMENTARY_GUIDE.md): "17.f4 stops ...Qg3, but that was nothing."

**Answer.** No sentence. The pattern fits 31 of 1815 mistakes, 1.7% [1.2, 2.4], and on the
board only 7 of the 31, 0.4%, really stop anything. The best of them:

> `r1b1k1nr/pp2bppp/2n1p3/1N1pq3/4P3/1NP2P2/PP1B2PP/R2QKB1R w KQkq - 1 15`. 15.Bd3 guards e4
> once more against ...dxe4. The better 15.g3 lets Black take, and nothing is lost by it.

The registered verdict is WORTH_A_TEST. We do not run that test; the reason is below.

## Count

[wrong_worry.py](../../research/active/dynamics/wrong_worry.py), rules pushed in 5e3fb202 before
any search for this question, on the stored rows of [half right](HALF_RIGHT_20261228.md) (games
of 2006, one mistake per game). The mover passes; if at depths 5 and 6 the same reply T costs
him 100 cp, that is a worry. The played move stops it if T becomes illegal or costs at most half
as much. It was nothing if at depth 14 T costs at most 50 cp, after the pass or after the better
move, which simply allows it.

| Of 1815 mistakes | |
|---|---|
| A worry at low depth | 840 |
| The played move stops it (no capture, no check) | 447 |
| and it was nothing (after the pass 17, after the better move 14) | 31, 1.7% [1.2, 2.4] |
| Of 1477 pairs: played move / equally bad unplayed move | 28 / 15, +0.9 points [0.2, 1.6] |

Gates pass: `bench`, SHA-256 of the rows, three rows repeated identically.

## Reading

All 31 were read. In 24 only the engine's number for T falls: 49.e7 "stops" ...a2 because White
has threats of his own, 24...Re2 "stops" Bxf7+ and leaves f7 as it was. Nobody would call that
preventing. In 7 the board shows it: T is illegal (1), its target has left (2) or its square is
guarded once more (4). This split was made after the result and is exploratory.

## What it means

- The rule let the case for a fresh test through by a hair (upper end .024, line .020). A test on
  fresh games would need about 1800 mistakes for some seven readable sentences. The form is
  **closed** as an automatic sentence, below the 2% line of the guide. This is a judgement about
  cost made after the result, not the registered verdict.
- The played moves fit more often than unplayed ones. That is a hint about people, on known
  rows; it is not told.
- "It costs less now" is a poor definition of stopping something. Whoever takes this up should
  start from the board: illegal, target gone, square guarded.

## Limits

Known rows, one engine, a pass as the picture of a worry, shallow depths as the picture of what a
player sees. Forms with a real threat that was parried in the wrong way are not counted here.

Result file (Drive, gzip): [wrong_worry_20261228.json.gz](https://drive.google.com/file/d/1SdKfQsJ9674QukcdhNW1DPXotOUpBz7M/view), SHA-256 of the JSON
10775fb225e13577bb8fcd4f7be8a9112c63143ab37cadd88dbb81e3e385c29b.
