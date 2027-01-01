# Game-level cluster bootstrap on the committed research rows (2027-01-01)

**Sentence for a learner: none.** Answers C3X-F07 ("Wilson intervals treat every
comparison as independent") with what the committed JSON rows allow; no engine,
no new data. Base `aaa103b3`. Script:
[game_cluster_ci.py](../../scripts/paper_mainline/game_cluster_ci.py) (seed 20270101,
10,000 resamples, cluster = game name for the dynamics files, `case` sha256 of the
game's moves for the recapture recount files).

| Dataset | rows | clusters | share | Wilson 95% | row bootstrap | game-cluster bootstrap |
|---|---|---|---|---|---|---|
| recapture Bundesliga | 556 | 556 | 52.5% | [48.4, 56.6] | [48.4, 56.7] | [48.4, 56.7] |
| recapture National | 442 | 442 | 49.3% | [44.7, 54.0] | [44.8, 54.1] | [44.6, 53.8] |
| recapture pooled | 998 | 998 | 51.1% | [48.0, 54.2] | [48.0, 54.2] | [47.9, 54.2] |
| only_reply_endgame AGREE | 35 | 35 | 91.4% | [77.6, 97.0] | [80.0, 100.0] | [80.0, 100.0] |
| refutation_words old tactic | 120 | 120 | 17.5% | [11.7, 25.3] | [10.8, 24.2] | [10.8, 25.0] |

## What this shows

- **Every committed row is its own game cluster** (max rows per cluster = 1 in all
  five datasets: 120 refutation games, 37 endgame games, 998 recapture cases).
  A game-level cluster bootstrap resamples the same units as the row bootstrap, so
  the two intervals differ by at most 0.3 points and both agree with Wilson. No
  design effect can be estimated from committed data; C3X-F07 is not refuted or
  closed by this run - it says the stored rows carry no repeated-game clustering.
- **UNVERIFIED:** the §6.8 sentence "game-level cluster bootstrap over the 47 games
  (20,000 resamples, seed 20261230) gives 95% interval [3.4, 26.2] points" in
  [LLM_REASONS_V2](LLM_REASONS_V2_20261230.md). `llm_reasons_v2_20261230/grade_result.json`
  rows carry 56 distinct `critical200-###` ids and **no game id**, so 47 game clusters
  cannot be formed and the interval is not reproduced here. Treat [3.4, 26.2] as
  unverified until the game id is stored with the rows.
- Design rule for v3 (see [PREREGISTRATION_V3_DESIGN_20270101.md](PREREGISTRATION_V3_DESIGN_20270101.md)):
  every row stores its `game_id`; the game-level cluster bootstrap (seed and resample
  count fixed in the preregistration) is the primary interval, Wilson secondary.

## Limits and checks

- Descriptive check of stored rows only; it changes no paper number.
- Wilson assumes independent rows; without game ids for the LLM v2 rows that
  assumption cannot be tested.
- `python3 scripts/paper_mainline/game_cluster_ci.py` prints the table as JSON;
  `python3 -m unittest discover -s scripts/paper_mainline -p "test_game_cluster_ci.py"`
  runs 5 tests (synthetic clustered-clusters test shows a wider interval when rows
  share a cluster). `scripts/verify_local.py --mode smoke` stays PASS.
