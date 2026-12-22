# Native rule-state driver: startup, stale bounds, edge selection — 2026-12-23

Claude, base main 53ea8ff2. Closes three defects reported in the 12-13 and
12-14 audits that were still in `main`.

## 1. The engine-default profile could not start (f1600b95)

`configure_engine` passed MultiPV, UCI_Chess960 and Ponder to python-chess,
which manages them itself and raises `EngineError`. Every engine-default
session failed before its first search. Its only caller is the rule-state
driver (`--all-rights` and the depth-75 fixture). The options are no longer
passed; python-chess sets them per search to the values the receipt reports.

Correction: the commit message of f1600b95 also names the product runtime.
That is wrong. CLI, web and MCP offer only the classical and nnue profiles,
which never passed these options.

## 2. Long searches were always HOLD (f1600b95)

python-chess merges info lines, so a `lowerbound` printed earlier survived a
later exact line. Stockfish prints such lines after 3 seconds.
[LastLineBounds](../../product/c3x_engine_lines.py) takes the bound from the
last score line; all product engine sessions use it.

[Tests](../../product/test_c3x_engine_lines.py) drive a scripted UCI engine
through the real `popen_uci`. Before the fixes they failed for these two
reasons separately. A control confirms that unwrapped python-chess still shows
the stale flags, and a genuine final bound is still held. With
`C3X_STOCKFISH` set, the actual `--all-rights` driver runs too; it passed on
Stockfish 16 and 17.1. The Stockfish 20 development binary was not tested.

## 3. Edge selection is gated (1e42ce47)

The atlas chose follow-up edges from single-depth sign flips of a few
centipawns. `--all-rights --depth-ladder N` now also searches depths -N..+N.
An edge qualifies only if its forced-gap evidence exceeds the noise band with
one sign at every depth. The band is the largest difference between the
unrestricted and forced score of the same move in the same world. Best-move
switches do not qualify alone. Single-depth selections are labelled
`SINGLE_DEPTH_UNGATED`.

Actual runs, depths 14–18, Threads 1, Hash 256, 240 searches each:

| Position, pair | Engine | Width | Band by depth (cp) | Ungated picks | Gate |
|---|---|---|---|---|---|
| Start, e4 / d4 | 16 | 1 | 27 33 32 27 13 | 4 | NO_RESOLVED_EDGE |
| Start, e4 / d4 | 16 | 3 | 23 35 21 23 29 | 4 | NO_RESOLVED_EDGE |
| Start, e4 / d4 | 17.1 | 1 | 13 16 19 13 14 | 4 | NO_RESOLVED_EDGE |
| Start, e4 / d4 | 17.1 | 3 | 25 20 10 12 17 | 4 | NO_RESOLVED_EDGE |
| Symmetric Italian, h3 / a3 | 16 and 17.1 | 1 and 3 | not measurable | 4 each | HOLD_BAND_UNMEASURED |

The SF16 width-1 bands equal those of the 12-14 audit. The Italian case shows
the gate's limit: the band needs the engine's best move to be one of the pair
in at least 8 of 16 worlds.

**Consequence.** No single-right edge at the start position earns a deeper
search at these depths. The planned depth-75 follow-up on atlas picks should
not be run on that evidence. This does not show that castling rights are
irrelevant, only that these gaps are not distinguishable from search noise.

**Next.** Choose a pair that contains the engine's best move in a position
where castling is a real decision, and run the ladder there first.
