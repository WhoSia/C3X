"""C3X-H2 dry-run harness and validator: Stockfish delta-E against Maia delta-P.

Status: DRY-RUN / EXPLORATORY tooling for the C3X-H2 pre-registration draft of the
XAI 2027 REV2 follow-up research brief (2026-12-30). No engine, no Maia model and
no real sample are run here: the only inputs exercised are deterministic synthetic
fixtures, checked row by row by an independent validator. A dry run that passes
says the harness, schema and rejection controls work; it says nothing about any
chess position or about the two axes in real data.

Two axes, reported separately and never merged
-----------------------------------------------
- delta_e  Stockfish causal contribution, centipawns. One row carries the raw ban
           test numbers: gap_cp, blocked_cp, bands_cp at depths 12-15 and the
           verdict of c3x_reason_check.judge (EXPLAINS / CONTRIBUTES /
           NO_RESOLVED_EFFECT). Recaptures are excluded. This axis answers "does
           forbidding this move close this engine's gap", never "is this hard
           for a human".
- delta_p  Maia human difficulty. MultiPV 1, `go nodes 1`, 10 runs per tier
           over the 10 registered tiers 1100..2200; the stored quantity is the
           top-1 selection count n/10 of the better move per tier. It is a
           selection count, not a policy probability, and it is never called a
           reason.

Guards enforced by validate_batch():
- `composite` is null on every row and in the summary; no combined score is
  formed and no weighted sum is accepted.
- Axis fields may not appear on the other axis (delta_e keys inside delta_p or
  the reverse); unknown top-level row fields are rejected.
- Sample leakage: a row whose position_id or FEN belongs to the exposed
  LLM_REASONS_20261228 sample (research/active/rule_state/llm_reasons_20261228)
  is rejected; position_id, FEN and game_id must be unique (one position per
  game).
- Flipped labels: the stored delta_e verdict and kept value are not trusted.
  The validator recomputes c3x_reason_check.judge(gap_cp, blocked_cp, bands_cp)
  and rejects any row whose stored verdict or kept value disagrees. Each pair
  must be separated (gap > band at every depth) and the two moves must be
  distinct legal moves at the FEN.
- Degenerate inputs: empty or too-short batches, non-integer or out-of-range
  Maia counts (must be integers 0..10 on exactly the 10 registered tiers),
  missing gate results, malformed measurements, recapture rows, duplicates.

Primary endpoint as drafted
---------------------------
2x2 table of [delta_e present = verdict EXPLAINS vs other] x [Maia primary
support low vs high]. Low support = top-1 counts at tiers 1500 and 1900 sum to
at most 4 of 20 (at most 2/10 on average). Fisher exact test, two-sided,
alpha = 0.05. Reading:
  COUPLED     p < 0.05: engine contribution and human difficulty are not
              separated in this sample.
  SEPARATION  p >= 0.05 and all four cells positive: no significant association
              and the two axes disagree in both directions in the sample.
  DEGENERATE  p >= 0.05 but a cell is empty: no reading (not evidence of
              separation).
A deterministic game-cluster bootstrap (seeded) reports a 95% interval for the
difference in EXPLAINS share between low- and high-support positions; it is
secondary and never replaces the Fisher test.

CLI:
  python3 research/active/rule_state/h2_role_separation.py --dry-run
  python3 research/active/rule_state/h2_role_separation.py --input BATCH.json
  python3 research/active/rule_state/h2_role_separation.py --emit NAME --out PATH
"""
import argparse
import hashlib
import json
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "product")]

import chess  # noqa: E402

import c3x_reason_check as R  # noqa: E402

SCHEMA = "c3x-h2-role-separation-v1"
BATCH_SCHEMA = "c3x-h2-role-separation-batch-v1"
SUMMARY_SCHEMA = "c3x-h2-role-separation-summary-v1"

ALPHA = 0.05
BENCH = 2593605
DEPTHS = [12, 13, 14, 15]
TIERS = ("1100", "1200", "1300", "1400", "1500", "1600", "1700", "1800", "1900", "2200")
PRIMARY_TIERS = ("1500", "1900")
RUNS_PER_TIER = 10
LOW_SUPPORT_SUM = 4            # <= 2/10 on average over the two primary tiers (4 of 20)
N_REGISTERED = 200
VERDICTS = ("EXPLAINS", "CONTRIBUTES", "NO_RESOLVED_EFFECT")
SEED = "C3X-H2-role-separation-dryrun-20261230"
BOOT_ROUNDS = 2000

ROW_KEYS = {"position_id", "game_id", "fen", "pair", "delta_e", "delta_p", "composite"}
DELTA_E_KEYS = {"verdict", "recapture", "gap_cp", "blocked_cp", "bands_cp", "kept", "second_engine_kept"}
DELTA_E_REQUIRED = {"verdict", "recapture", "gap_cp", "blocked_cp", "bands_cp", "kept"}
DELTA_P_KEYS = {"tier_top1"}
BATCH_KEYS = {"schema", "n_registered", "gates", "rows", "dry_run", "sample_source"}
LLM_REASONS = Path(__file__).resolve().parent / "llm_reasons_20261228" / "engine_result.json"


class Invalid(ValueError):
    """A batch failed validation; `.issues` lists every reason found."""

    def __init__(self, issues):
        self.issues = list(issues)
        super().__init__("; ".join(self.issues))


# --------------------------------------------------------------------------- #
# Exposed prior sample (leakage guard)
# --------------------------------------------------------------------------- #
def exposed_sample(path=LLM_REASONS):
    """(ids, fens) of the 30-pair LLM_REASONS sample already used in the repo."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set(), set()
    sample = set(data.get("sample") or [])
    fens = {it["fen"] for it in data.get("items", []) if it.get("id") in sample}
    return sample, fens


# --------------------------------------------------------------------------- #
# Exact 2x2 Fisher test and reading
# --------------------------------------------------------------------------- #
def _hypergeom(k, row1, row2, col1):
    """P(X = k) = C(row1,k) C(row2,col1-k) / C(row1+row2,col1), exact."""
    total = row1 + row2
    if k < 0 or k > row1 or col1 - k < 0 or col1 - k > row2:
        return Fraction(0)
    return Fraction(math.comb(row1, k) * math.comb(row2, col1 - k), math.comb(total, col1))


def fisher_exact(a, b, c, d):
    """Two-sided Fisher exact p for [[a, b], [c, d]] (sum of tables <= observed)."""
    for name, v in (("a", a), ("b", b), ("c", c), ("d", d)):
        if type(v) is not int or v < 0:
            raise ValueError("Fisher table needs nonnegative integers: %s=%r" % (name, v))
    row1, row2, col1 = a + b, c + d, a + c
    total = row1 + row2
    if total == 0:
        return {"p_two_sided": 1.0, "p_exact": "1"}
    lo, hi = max(0, col1 - row2), min(row1, col1)
    p_obs = _hypergeom(a, row1, row2, col1)
    p = sum(_hypergeom(k, row1, row2, col1) for k in range(lo, hi + 1)
            if _hypergeom(k, row1, row2, col1) <= p_obs)
    return {"p_two_sided": float(p), "p_exact": str(p)}


def read_table(a, b, c, d, alpha=ALPHA):
    """COUPLED / SEPARATION / DEGENERATE from a 2x2 table; Fisher two-sided."""
    fisher = fisher_exact(a, b, c, d)
    p = fisher["p_two_sided"]
    if p < alpha:
        reading = "COUPLED"
    elif a == 0 or b == 0 or c == 0 or d == 0:
        reading = "DEGENERATE"
    else:
        reading = "SEPARATION"
    return {"reading": reading, "fisher": fisher, "alpha": alpha}


# --------------------------------------------------------------------------- #
# Row labels (recomputed from raw fields, never read from a stored label)
# --------------------------------------------------------------------------- #
def delta_e_present(row):
    return row["delta_e"]["verdict"] == "EXPLAINS"


def maia_low(row):
    counts = row["delta_p"]["tier_top1"]
    return counts[PRIMARY_TIERS[0]] + counts[PRIMARY_TIERS[1]] <= LOW_SUPPORT_SUM


def table_of(rows):
    """[[E present & low, E present & high], [E absent & low, E absent & high]]."""
    table = [[0, 0], [0, 0]]
    for row in rows:
        i = 0 if delta_e_present(row) else 1
        j = 0 if maia_low(row) else 1
        table[i][j] += 1
    return table


# --------------------------------------------------------------------------- #
# Validator
# --------------------------------------------------------------------------- #
def _is_number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _shape_ok(values, depth=len(DEPTHS)):
    return isinstance(values, list) and len(values) == depth and all(_is_number(v) for v in values)


def _validate_row(i, row, exposed_ids, exposed_fens, issues):
    tag = "row[%d]" % i
    if not isinstance(row, dict):
        issues.append("%s: degenerate_row_not_object" % tag)
        return
    pid = row.get("position_id")
    if isinstance(pid, str) and pid:
        tag = "row[%d] %s" % (i, pid)
    else:
        issues.append("%s: degenerate_position_id" % tag)

    keys = set(row)
    for k in sorted(keys - ROW_KEYS):
        if k == "composite":
            continue
        issues.append("%s: leakage_unexpected_field %s" % (tag, k))
    for k in sorted(ROW_KEYS - keys):
        issues.append("%s: missing_field %s" % (tag, k))

    if "composite" in row and row["composite"] is not None:
        issues.append("%s: leakage_composite_not_null %r" % (tag, row["composite"]))

    gid = row.get("game_id")
    if not isinstance(gid, str) or not gid:
        issues.append("%s: degenerate_game_id" % tag)
    fen = row.get("fen")
    if not isinstance(fen, str) or not fen:
        issues.append("%s: degenerate_fen" % tag)
        fen = None
    else:
        if fen in exposed_fens:
            issues.append("%s: leakage_exposed_fen" % tag)
        try:
            board = chess.Board(fen)
            if not board.is_valid():
                issues.append("%s: degenerate_fen_invalid" % tag)
                board = None
        except ValueError:
            issues.append("%s: degenerate_fen_invalid" % tag)
            board = None
    if isinstance(pid, str) and pid in exposed_ids:
        issues.append("%s: leakage_exposed_id" % tag)

    pair = row.get("pair")
    if not (isinstance(pair, list) and len(pair) == 2 and all(isinstance(m, str) for m in pair)):
        issues.append("%s: degenerate_pair_shape" % tag)
    elif pair[0] == pair[1]:
        issues.append("%s: degenerate_pair_same_move" % tag)
    elif fen is not None and board is not None:
        legal = {m.uci() for m in board.legal_moves}
        if pair[0] not in legal or pair[1] not in legal:
            issues.append("%s: degenerate_pair_illegal" % tag)

    de = row.get("delta_e")
    if not isinstance(de, dict):
        issues.append("%s: missing_field delta_e" % tag)
    else:
        for k in sorted(set(de) - DELTA_E_KEYS):
            issues.append("%s: leakage_cross_axis delta_e.%s" % (tag, k) if k in DELTA_P_KEYS
                          else "%s: leakage_unexpected_field delta_e.%s" % (tag, k))
        for k in sorted(DELTA_E_REQUIRED - set(de)):
            issues.append("%s: missing_field delta_e.%s" % (tag, k))
        if de.get("recapture") is not False:
            issues.append("%s: recapture_not_excluded %r" % (tag, de.get("recapture")))
        verdict = de.get("verdict")
        if verdict not in VERDICTS:
            issues.append("%s: invalid_verdict %r" % (tag, verdict))
        full, blocked, bands = de.get("gap_cp"), de.get("blocked_cp"), de.get("bands_cp")
        ok = _shape_ok(full) and _shape_ok(blocked) and _shape_ok(bands)
        if not ok:
            issues.append("%s: degenerate_measurement_shape" % tag)
        else:
            if any(g <= b for g, b in zip(full, bands)):
                issues.append("%s: degenerate_pair_not_separated" % tag)
            judged = R.judge(full, blocked, bands)
            if judged.get("status") not in VERDICTS or judged.get("kept") is None:
                issues.append("%s: degenerate_judge_status %r" % (tag, judged.get("status")))
            else:
                if verdict in VERDICTS and judged["status"] != verdict:
                    issues.append("%s: flipped_label verdict %s recomputed %s" % (tag, verdict, judged["status"]))
                kept = de.get("kept")
                if not _is_number(kept) or abs(float(kept) - float(judged["kept"])) > 1e-9:
                    issues.append("%s: flipped_label kept %r recomputed %.12f" % (tag, kept, judged["kept"]))

    dp = row.get("delta_p")
    if not isinstance(dp, dict):
        issues.append("%s: missing_field delta_p" % tag)
    else:
        for k in sorted(set(dp) - DELTA_P_KEYS):
            issues.append("%s: leakage_cross_axis delta_p.%s" % (tag, k) if k in DELTA_E_KEYS
                          else "%s: leakage_unexpected_field delta_p.%s" % (tag, k))
        counts = dp.get("tier_top1")
        if not isinstance(counts, dict):
            issues.append("%s: degenerate_tiers missing tier_top1" % tag)
        elif set(counts) != set(TIERS):
            issues.append("%s: degenerate_tiers expected the 10 registered tiers" % tag)
        else:
            for t in TIERS:
                c = counts[t]
                if type(c) is not int or not (0 <= c <= RUNS_PER_TIER):
                    issues.append("%s: degenerate_tiers %s=%r not an integer 0..%d" % (tag, t, c, RUNS_PER_TIER))


def validate_batch(batch, exposed=None, require_n=None):
    """Return a sorted list of issue strings (empty list = valid)."""
    issues = []
    if not isinstance(batch, dict):
        return ["batch_not_object"]
    if batch.get("schema") != BATCH_SCHEMA:
        issues.append("batch_schema %r" % (batch.get("schema"),))
    for k in sorted(set(batch) - BATCH_KEYS):
        issues.append("leakage_unexpected_field batch.%s" % k)
    if "composite" in batch and batch["composite"] is not None:
        issues.append("leakage_composite_not_null batch.composite")
    gates = batch.get("gates")
    if not isinstance(gates, dict):
        issues.append("gate_missing")
    else:
        if gates.get("bench") != BENCH:
            issues.append("gate_bench %r != %d" % (gates.get("bench"), BENCH))
        if gates.get("capability") is not True:
            issues.append("gate_capability not passed")
        if gates.get("repeat_first_three_identical") is not True:
            issues.append("gate_repeat_first_three not identical")
    rows = batch.get("rows")
    if not isinstance(rows, list) or not rows:
        issues.append("degenerate_empty_no_rows")
        return sorted(issues)
    if len(rows) < 2:
        issues.append("degenerate_row_count %d" % len(rows))
    if require_n is not None and len(rows) != require_n:
        issues.append("degenerate_row_count %d != registered %d" % (len(rows), require_n))
    ids, fens, games = set(), set(), set()
    exposed_ids, exposed_fens = exposed if exposed is not None else exposed_sample()
    for i, row in enumerate(rows):
        _validate_row(i, row, exposed_ids, exposed_fens, issues)
        if isinstance(row, dict):
            for key, seen, code in (("position_id", ids, "duplicate_position_id"),
                                    ("fen", fens, "duplicate_fen"),
                                    ("game_id", games, "duplicate_game_id")):
                v = row.get(key)
                if isinstance(v, str) and v:
                    if v in seen:
                        issues.append("row[%d]: degenerate_%s %s" % (i, code, v))
                    seen.add(v)
    return sorted(set(issues))


# --------------------------------------------------------------------------- #
# Summary with bootstrap (secondary, deterministic)
# --------------------------------------------------------------------------- #
def cluster_bootstrap(rows, seed=SEED, rounds=BOOT_ROUNDS):
    """95% percentile interval of P(EXPLAINS | low) - P(EXPLAINS | high) over games."""
    clusters = {}
    for row in rows:
        clusters.setdefault(row["game_id"], []).append(row)
    keys = sorted(clusters)
    rng = random.Random(seed)

    def stat(sample):
        low = [delta_e_present(r) for r in sample if maia_low(r)]
        high = [delta_e_present(r) for r in sample if not maia_low(r)]
        if not low or not high:
            return None
        return sum(low) / len(low) - sum(high) / len(high)

    observed = stat(rows)
    draws = []
    for _ in range(rounds):
        picked = [r for _ in keys for r in clusters[rng.choice(keys)]]
        v = stat(picked)
        if v is not None:
            draws.append(v)
    draws.sort()
    if not draws:
        return {"stat": observed, "ci": None, "rounds": 0, "seed": seed}
    return {"stat": observed,
            "ci": [draws[int(0.025 * len(draws))], draws[min(len(draws) - 1, int(0.975 * len(draws)))]],
            "rounds": len(draws), "seed": seed}


def summarize(batch):
    """Validate then reduce to the two separate axes, the 2x2 table and the reading."""
    issues = validate_batch(batch)
    if issues:
        raise Invalid(issues)
    rows = batch["rows"]
    table = table_of(rows)
    a, b = table[0]
    c, d = table[1]
    out = read_table(a, b, c, d)
    verdicts = {v: sum(r["delta_e"]["verdict"] == v for r in rows) for v in VERDICTS}
    tier_mean = {t: sum(r["delta_p"]["tier_top1"][t] for r in rows) / len(rows) for t in TIERS}
    return {
        "schema": SUMMARY_SCHEMA,
        "n": len(rows),
        "table": {"delta_e_present": {"low": a, "high": b}, "delta_e_absent": {"low": c, "high": d}},
        "table_oriented": [[a, b], [c, d]],
        "reading": out["reading"],
        "fisher": out["fisher"],
        "alpha": ALPHA,
        "delta_e": {"verdict_counts": verdicts,
                    "present_rule": "verdict == EXPLAINS (recapture excluded)"},
        "delta_p": {"tier_top1_mean": tier_mean,
                    "low_support_rule": "top1[1500] + top1[1900] <= %d of %d" % (LOW_SUPPORT_SUM, 2 * RUNS_PER_TIER),
                    "quantity": "top-1 selection count n/10, not a policy probability"},
        "cluster_bootstrap": cluster_bootstrap(rows),
        "composite": None,
        "dry_run": bool(batch.get("dry_run", False)),
    }


# --------------------------------------------------------------------------- #
# Deterministic synthetic fixtures (no engine, no Maia)
# --------------------------------------------------------------------------- #
SCENARIOS = {
    # table[delta_e][maia]: rows present/low, present/high, absent/low, absent/high
    "separation": {"table": [[50, 50], [50, 50]], "reading": "SEPARATION"},
    "coupled": {"table": [[80, 20], [20, 80]], "reading": "COUPLED"},
    "degenerate": {"table": [[0, 60], [0, 140]], "reading": "DEGENERATE"},
}


def _synthetic_position(rng):
    """A deterministic legal position and two distinct legal UCI moves."""
    while True:
        board = chess.Board()
        plies = rng.randrange(8, 36)
        ok = True
        for _ in range(plies):
            moves = sorted(m.uci() for m in board.legal_moves)
            if not moves:
                ok = False
                break
            board.push_uci(moves[rng.randrange(len(moves))])
        if not ok or board.is_game_over():
            continue
        legal = sorted(m.uci() for m in board.legal_moves)
        if len(legal) < 2:
            continue
        pair = rng.sample(legal, 2)
        return board.fen(), pair


def _synthetic_delta_e(rng, want_explains):
    bands = [rng.randrange(5, 13) for _ in DEPTHS]
    gap = [b + rng.randrange(40, 140) for b in bands]
    if want_explains:
        blocked = [g // 2 - rng.randrange(0, 5) for g in gap]       # halved everywhere
    else:
        r = rng.random()
        if r < 0.5:                                                  # CONTRIBUTES
            blocked = [g - b - rng.randrange(1, 5) for g, b in zip(gap, bands)]
            if any(bl <= g // 2 for bl, g in zip(blocked, gap)):
                blocked = [g // 2 + 2 for g in gap]                  # still not halved
        else:                                                        # NO_RESOLVED_EFFECT
            blocked = [g - rng.randrange(0, b + 1) for g, b in zip(gap, bands)]
    judged = R.judge(gap, blocked, bands)
    status = judged["status"]
    if status not in VERDICTS or (status == "EXPLAINS") != want_explains:
        raise AssertionError("synthetic measurement did not give the wanted verdict: %r" % status)
    return {"verdict": status, "recapture": False, "gap_cp": gap, "blocked_cp": blocked,
            "bands_cp": bands, "kept": judged["kept"], "second_engine_kept": None}


def _synthetic_delta_p(rng, want_low):
    others = [t for t in TIERS if t not in PRIMARY_TIERS]
    counts = {t: rng.randrange(0, RUNS_PER_TIER + 1) for t in others}
    if want_low:
        total = rng.randrange(0, LOW_SUPPORT_SUM + 1)
    else:
        total = rng.randrange(LOW_SUPPORT_SUM + 1, 15)
    a = rng.randrange(0, min(RUNS_PER_TIER, total) + 1)
    b = total - a
    if b > RUNS_PER_TIER:
        b = RUNS_PER_TIER
        a = total - b
    counts[PRIMARY_TIERS[0]], counts[PRIMARY_TIERS[1]] = a, b
    return {"tier_top1": counts}


def synthetic_batch(scenario, seed=SEED):
    """One deterministic 200-row batch for a registered scenario."""
    if scenario not in SCENARIOS:
        raise KeyError(scenario)
    table = SCENARIOS[scenario]["table"]
    n = N_REGISTERED
    cells = [[True, True] for _ in range(table[0][0])] + [[True, False] for _ in range(table[0][1])] + \
            [[False, True] for _ in range(table[1][0])] + [[False, False] for _ in range(table[1][1])]
    assert len(cells) == n
    rng = random.Random(seed + "|assign")
    rng.shuffle(cells)
    rows, seen = [], set()
    for i, (want_e, want_low) in enumerate(cells):
        pos_rng = random.Random(hashlib.sha256(("%s|pos|%d" % (seed, i)).encode()).hexdigest())
        for _ in range(50):
            fen, pair = _synthetic_position(pos_rng)
            if fen not in seen:
                break
        else:
            raise AssertionError("could not build a unique synthetic position")
        seen.add(fen)
        m_rng = random.Random(hashlib.sha256(("%s|meas|%d" % (seed, i)).encode()).hexdigest())
        rows.append({
            "position_id": "H2-SYN-%04d" % i,
            "game_id": "H2-SYN-G%04d" % i,
            "fen": fen,
            "pair": pair,
            "delta_e": _synthetic_delta_e(m_rng, want_e),
            "delta_p": _synthetic_delta_p(m_rng, want_low),
            "composite": None,
        })
    return {
        "schema": BATCH_SCHEMA,
        "n_registered": N_REGISTERED,
        "gates": {"bench": BENCH, "capability": True, "repeat_first_three_identical": True},
        "dry_run": True,
        "sample_source": "deterministic synthetic fixture; no engine and no Maia",
        "rows": rows,
    }


def dry_run():
    """Run all deterministic scenarios through validate + summarize."""
    results, ok = {}, True
    for name, spec in SCENARIOS.items():
        batch = synthetic_batch(name)
        issues = validate_batch(batch, require_n=N_REGISTERED)
        summary = None
        if not issues:
            summary = summarize(batch)
            if summary["table_oriented"] != spec["table"]:
                issues = ["scenario table mismatch: %r != %r" % (summary["table_oriented"], spec["table"])]
            if summary["reading"] != spec["reading"]:
                issues = ["scenario reading mismatch: %s != %s" % (summary["reading"], spec["reading"])]
            if summary["composite"] is not None:
                issues = ["summary composite not null"]
        if issues:
            ok = False
        results[name] = {"valid": not issues, "issues": issues, "expected_reading": spec["reading"],
                         "summary": summary}
    return {"schema": "c3x-h2-role-separation-dryrun-v1", "ok": ok, "scenarios": results}


def verify_reading_prose(summary):
    """Guard that the summary never labels a degraded table as Separation."""
    if summary["composite"] is not None:
        raise ValueError("composite must stay null")
    table = summary["table_oriented"]
    a, b = table[0]
    c, d = table[1]
    out = read_table(a, b, c, d)
    if out["reading"] != summary["reading"]:
        raise ValueError("stored reading does not match recomputed table")
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true", help="run the deterministic synthetic scenarios")
    g.add_argument("--input", type=Path, help="validate and summarize a batch JSON file")
    g.add_argument("--emit", choices=sorted(SCENARIOS), help="write a deterministic synthetic batch")
    p.add_argument("--out", type=Path, help="output path for --emit")
    a = p.parse_args(argv)
    if a.dry_run:
        out = dry_run()
        print(json.dumps(out, indent=1, sort_keys=True))
        return 0 if out["ok"] else 1
    if a.emit:
        batch = synthetic_batch(a.emit)
        text = json.dumps(batch, indent=1, sort_keys=True) + "\n"
        if a.out:
            a.out.write_text(text, encoding="utf-8")
        else:
            print(text)
        return 0
    batch = json.loads(a.input.read_text(encoding="utf-8"))
    issues = validate_batch(batch)
    if issues:
        print(json.dumps({"valid": False, "issues": issues}, indent=1, ensure_ascii=False))
        return 1
    summary = summarize(batch)
    verify_reading_prose(summary)
    print(json.dumps({"valid": True, "summary": summary}, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
