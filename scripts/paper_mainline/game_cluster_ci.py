"""Game-level cluster bootstrap intervals on the committed research rows (no engine).

Each stored row (a move or a separated pair) comes from one game. This script
recomputes reported proportions with three 95% intervals over the same rows:
Wilson (treats rows as independent), row bootstrap, and game-level cluster
bootstrap (resample game clusters with replacement; fixed seed; 10,000 draws).
A cluster is the game name for the dynamics files and the `case` (sha256 of the
game's moves) hash for the recapture recount files. No committed row carries a
game id for the LLM-reasons v2 pairs (`llm_reasons_v2_20261230/grade_result.json`
has 56 distinct `id`s such as critical200-068 but no game), so the 47-game
[3.4, 26.2] interval in LLM_REASONS_V2_20261230.md is reported UNVERIFIED here.
"""
import argparse
import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEED, RESAMPLES = 20270101, 10000


def wilson(k, n, z=1.959963984540054):
    """Wilson 95% score interval, in percent (0 if n is 0)."""
    if not n:
        return [0.0, 100.0]
    p, den = k / n, 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(100 * (mid - half), 1), round(100 * (mid + half), 1)]


def row_bootstrap(bits, resamples=RESAMPLES, seed=SEED):
    """Percentile 95% interval resampling individual rows (bits of 0/1)."""
    rng, n = random.Random(seed), len(bits)
    vals = sorted(100 * sum(bits[rng.randrange(n)] for _ in range(n)) / n for _ in range(resamples))
    return [round(vals[int(0.025 * resamples)], 1), round(vals[int(0.975 * resamples) - 1], 1)]


def cluster_bootstrap(clusters, resamples=RESAMPLES, seed=SEED):
    """Percentile 95% interval resampling clusters [(game, rows, hits), ...]."""
    rng, m = random.Random(seed), len(clusters)
    vals = []
    for _ in range(resamples):
        pick = [clusters[rng.randrange(m)] for _ in range(m)]
        n = sum(c[1] for c in pick)
        vals.append(100 * sum(c[2] for c in pick) / n if n else 0.0)
    vals.sort()
    return [round(vals[int(0.025 * resamples)], 1), round(vals[int(0.975 * resamples) - 1], 1)]
