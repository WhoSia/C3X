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


def _load(rel, key, keep, hit):
    rows = json.loads((ROOT / rel).read_text(encoding="utf-8"))["rows"]
    return [(str(r[key]), bool(hit(r))) for r in rows if keep(r)]


# name -> [(game_key, hit), ...] built only from committed JSON rows.
def datasets():
    b = "research/active/rule_state/recapture_recount_bundesliga_20261225.json"
    n = "research/active/rule_state/recapture_recount_national_20261225.json"
    sep, named = (lambda r: r["old"] in ("NAMED", "SILENT")), (lambda r: r["new"] == "NAMED")
    out = {}
    out["recapture_bundesliga"] = _load(b, "case", sep, named)
    out["recapture_national"] = _load(n, "case", sep, named)
    out["recapture_pooled"] = ([("B:" + g, h) for g, h in out["recapture_bundesliga"]]
                               + [("N:" + g, h) for g, h in out["recapture_national"]])
    out["only_reply_endgame"] = _load(
        "research/active/dynamics/only_reply_endgame_20261225.json", "game",
        lambda r: r["truth"] != "NO_CONTRAST", lambda r: r["truth"] == "AGREE")
    out["refutation_words_tactic"] = _load(
        "research/active/dynamics/refutation_words_20261224.json", "game",
        lambda r: True, lambda r: bool(r["ask"]["old"]))
    return out


def summarise(name, rows):
    """One table row: rows, clusters, share, Wilson/row/cluster 95% intervals."""
    groups = {}
    for key, hit in rows:
        n, k = groups.get(key, (0, 0))
        groups[key] = (n + 1, k + int(hit))
    clusters = [(key, n, k) for key, (n, k) in sorted(groups.items())]
    n, k = len(rows), sum(hit for _, hit in rows)
    return {"name": name, "rows": n, "clusters": len(clusters),
            "max_rows_per_cluster": max((c[1] for c in clusters), default=0),
            "share": round(100 * k / n, 1) if n else None,
            "wilson": wilson(k, n),
            "row_bootstrap": row_bootstrap([int(hit) for _, hit in rows]),
            "cluster_bootstrap": cluster_bootstrap(clusters)}


def report():
    data = datasets()
    return {
        "schema": "c3x-game-cluster-ci-v1", "seed": SEED, "resamples": RESAMPLES,
        "rule": "cluster = game name (dynamics files) or case sha256 of the game's moves "
                "(recapture recount); clusters resampled with replacement, share recomputed",
        "datasets": [summarise(name, rows) for name, rows in data.items()],
        "unverified": [{
            "item": "LLM_REASONS_V2_20261230.md game-level cluster bootstrap over 47 games [3.4, 26.2]",
            "status": "UNVERIFIED",
            "reason": "grade_result.json rows carry 56 distinct critical200-### ids and no game id; "
                      "the 47 game clusters cannot be formed from the committed rows"}],
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out")
    a = p.parse_args()
    text = json.dumps(report(), indent=1, ensure_ascii=False)
    if a.out:
        Path(a.out).write_text(text + "\n", encoding="utf-8")
    print(text)
