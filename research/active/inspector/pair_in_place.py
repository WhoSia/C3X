"""Can a search tell, in one position, that the bishop pair counts there?

Preregistered 2026-12-28 (Claude) before any search of these cases. Target: Product.
BISHOP_PAIR_MEN_20261228 showed an average: two bishops bring 23 cp more than their sum
with 17 to 24 men and 35 cp with at most 16. An average is not a reason in one position.
In the search only half of the real pairs brought 20 cp or more, but SF16 and SF17.1
agreed on the sign in 77 to 81% of the positions, so the search measures something
there. Is it the pair? Sentence at stake: "the bishop pair is worth something HERE",
checked by four short searches in `story`, against the bare fact "loses the pair".

Cases: rows of that study which were not searched. APART: a side with bishop and knight
or two knights on squares of different colours. ALIKE: squares of one colour, so that
two bishops there are no pair. Bands FEW (<= 16 men) and MID (17 to 24), up to 2000 of
each kind and band in the order of a hash of game and kind. Both put bishop or knight on
the two squares, I = E(B,B) - E(B,N) - E(N,B) + E(N,N), owner's view, depth 12, SF16 and
SF17.1, one thread, 16 MiB, a new game for each board. Mates and |score| >= 1000 out.

HIT: I >= 20 cp in SF16, what `story` could ask. Rate ratio = share of HIT among APART
over share among ALIKE, 99% bootstrap interval (5000 draws).
  PLACE      ratio >= 2 and low end >= 1.5: the check speaks about the pair
  NOT_PLACE  high end < 1.5: the check says it nearly as often where there is no pair
  else UNCLEAR
Average in the search: mean I of APART minus mean I of ALIKE, 99% interval, per engine.
  COLOUR     low end > 0 in both engines
  NO_COLOUR  high end < 5 cp in both engines
  else OPEN
Use fixed in advance. PLACE in a band: `story` asks before it names the pair there.
NOT_PLACE or UNCLEAR: no check, no "here"; the clause stays the bare difference it is.
NO_COLOUR in a band: the clause is withdrawn in that band, whatever the network says.
Gates (else HOLD): SHA-256 of the rows; bench of both engines; five cases repeated with
the same result; >= 500 cases left per kind and band.
Descriptive: HIT shares in SF17.1 and in both engines together.
Known before: the searched PAIR rows of the first study (HIT 51 to 54%) and every static
value; no APART or ALIKE case has been searched.

Addition, registered 2026-12-28 after the result above and before any search of these
cases: --bands MANY. In MID the network alone gave the colour of the squares 4 to 7 cp
and the search 39 cp. The clause was withdrawn with 25 men and more because the network
alone gave it nothing there (-2 cp). That reason may be too weak: the search was asked
about real pairs with MANY men (+24, +26 cp) but never about its control. Same kinds,
order, numbers and gates, band MANY.
  COLOUR: the clause returns with 25 men and more, i.e. PAIR_MEN is dropped.
  NO_COLOUR or OPEN: it stays away there. PLACE is computed but decides nothing.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

import bishop_pair_men as P
from inspector import require

ROWS = "f1fe154c618d7449e2a125de575acdd0c479d9ea5d84cd9226063443364930e2"
BANDS, KINDS, MOST, LEAST, HIT, DRAWS = ("FEW", "MID"), ("APART", "ALIKE"), 2000, 500, 20, 5000


def interval(x):
    return [float(v) for v in np.percentile(x, [.5, 99.5])]


def analyze(rows, gates, draws=DRAWS, bands=BANDS):
    ok, out = all(gates.values()), {}
    for i, b in enumerate(bands):
        v = {k: {e: np.array([r["search"][e] for r in rows if r["band"] == b and r["kind"] == k and None not in r["search"].values()], float) for e in P.BENCH} for k in KINDS}
        n = [len(v[k]["sf16"]) for k in KINDS]
        if not ok or min(n) < LEAST:
            out[b] = {"cases": n, "place": "HOLD", "colour": "HOLD"}
            continue
        rng = np.random.default_rng(i)
        at = [rng.integers(m, size=(draws, m)) for m in n]
        hits = [(v[k]["sf16"] >= HIT).astype(float) for k in KINDS]
        ratio = hits[0].mean() / hits[1].mean()
        low, high = interval(hits[0][at[0]].mean(1) / hits[1][at[1]].mean(1))
        means = {e: [float(v["APART"][e].mean() - v["ALIKE"][e].mean()), *interval(v["APART"][e][at[0]].mean(1) - v["ALIKE"][e][at[1]].mean(1))] for e in P.BENCH}
        out[b] = {"cases": n, "hit16": [float(h.mean()) for h in hits], "ratio": [float(ratio), low, high],
                  "hit171": [float((v[k]["sf171"] >= HIT).mean()) for k in KINDS], "hit_both": [float(((v[k]["sf16"] >= HIT) & (v[k]["sf171"] >= HIT)).mean()) for k in KINDS],
                  "mean": {e: [float(v[k][e].mean()) for k in KINDS] for e in P.BENCH}, "difference": means,
                  "place": "PLACE" if ratio >= 2 and low >= 1.5 else "NOT_PLACE" if high < 1.5 else "UNCLEAR",
                  "colour": "COLOUR" if all(m[1] > 0 for m in means.values()) else "NO_COLOUR" if all(m[2] < 5 for m in means.values()) else "OPEN"}
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("rows", type=Path, help="result file of bishop_pair_men.py")
    p.add_argument("--sf16", type=Path, required=True)
    p.add_argument("--sf171", type=Path, required=True)
    p.add_argument("--bands", nargs="+", choices=P.BANDS, default=list(BANDS))
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    raw = a.rows.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == ROWS, "ROWS_SHA")
    everything = [r for mine in json.loads(raw)["rows"].values() for r in mine]
    rows = []
    for b in a.bands:
        for k in KINDS:
            mine = [r for r in everything if r["band"] == b and r["kind"] == k]
            rows += sorted(mine, key=lambda r: P.sha("place", r["game"], k))[:MOST]
    gates, got = {}, {}
    for name, path in (("sf16", a.sf16), ("sf171", a.sf171)):
        got[name] = P.search_all(path, rows)
        gates[name + "_repeat"] = P.search_all(path, rows[:5]) == got[name][:5]
        gates[name + "_bench"] = P.bench(path) == P.BENCH[name]
        print(name, gates, flush=True)
    keep = [{**{x: r[x] for x in ("game", "kind", "band", "men", "real", "x", "y", "cp")}, "search": {e: got[e][i]["cp"] for e in got}, "scores": {e: got[e][i]["scores"] for e in got}} for i, r in enumerate(rows)]
    result = {"schema": "c3x-pair-in-place-v1", "gates": gates, "bands": analyze(keep, gates, bands=a.bands)}
    text = json.dumps({**result, "rows": keep})
    with a.output.open("x", encoding="utf-8") as f:
        f.write(text)
    print(json.dumps(result, indent=1))
    print("sha256", hashlib.sha256(text.encode()).hexdigest())


if __name__ == "__main__":
    main()
