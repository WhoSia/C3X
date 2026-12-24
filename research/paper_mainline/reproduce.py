"""Count the paper's numbers again from the stored scores of every search.

python research/paper_mainline/reproduce.py FOLDER [--write]
FOLDER holds the result files of manifest.json, unpacked, under the names given
there; each is refused unless its SHA-256 agrees. Paper mainline Stage 3, first
part, written 2026-12-24 (Claude) with the reports' numbers known.

The verdict "explains" is computed here from the stored centipawns, without the
product's code: at each depth the gap must exceed the noise, the ban must leave
at most half of it, and what it removes must exceed the noise too. A count that
differs from CLAIMS, the numbers of the ledger, is a failure and is printed, not
adjusted. Without --write the tables must equal those in tables/.

New here, with no earlier number to agree with: intervals for unions, and the
shares without the random moves. Shares carry Wilson 95% intervals; pairs come
one per game, so they are treated as independent.

Not repeated: the searches. Three things are taken as stored: the verdicts of
Stockfish 17.1 (its files keep shares, not centipawns), the exact results of the
solved ending, and the number of pairs within noise in the two later samples,
whose files keep only the pairs that were used further.
"""
import argparse
import hashlib
import json
import sys
from math import isfinite, sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
EARLY = ("REPLY", "FOLLOW_UP", "BREAK", "CASTLING")
CLAIMS = {"online": [50, 80], "tournaments": [50, 73], "Bundesliga": [331, 556], "national": [252, 442], "endings precision": [137, 138], "endings recall": [137, 148],
          "second engine": [51, 61], "second engine, random move": [0, 61], "later move": [67, 225], "later move, random": [13, 225], "two replies": [65, 225], "two replies, random": [16, 225],
          "either": [106, 225], "either, random": [29, 225], "together": [48, 225], "together, random": [36, 225], "later move in 17.1": [30, 39], "two replies in 17.1": [31, 43],
          "wins": [79, 252], "threatens": [73, 252], "wins or threatens": [133, 252], "wins in 17.1": [43, 52], "threatens in 17.1": [33, 40],
          "games, ban or two lines: named by both": [95, 191], "games, ban and its repeat: named by both": [149, 169], "endings, ban, whole line": [205, 205], "endings, ban, at once": [111, 205],
          "endings, two lines, whole line": [90, 92], "endings, two lines, at once": [91, 92], "ban kept by 17.1": [99, 114], "two lines kept by 17.1": [60, 93]}


def explains(gap, left, noise, keep=.5, when="every", band=True):
    """The rule; False for missing or unequal rows. The options are for ablate() only.

    keep: largest share of the gap that may be left; when: at every depth, on
    average, or at the last depth; band: whether what the ban removes must
    exceed the noise.
    """
    rows = (gap, left, noise)
    if not all(isinstance(r, list) and r for r in rows) or len({len(r) for r in rows}) != 1:
        return False
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not isfinite(x) for r in rows for x in r):
        return False
    if any(g <= n for g, n in zip(gap, noise)):
        return False
    small = {"every": all(b <= keep * g for g, b in zip(gap, left)), "average": sum(left) <= keep * sum(gap), "last": left[-1] <= keep * gap[-1]}[when]
    rows = list(zip(gap, left, noise))[-1 if when == "last" else 0:]
    return small and (not band or all(g - b > n for g, b, n in rows))


def wilson(k, n, z=1.959964):
    """[share, low, high] in percent with one decimal; None for n = 0."""
    if n == 0:
        return None
    p, d = k / n, 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / d, z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(100 * x, 1) for x in (p, max(0.0, mid - half), min(1.0, mid + half))]


def load(folder):
    out = {}
    for name, info in json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))["results"].items():
        raw = (folder / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != info["sha256"]:
            raise ValueError(f"SHA {name}")
        out[name[:-5]] = json.loads(raw)
    return out


def count(d):
    """{name: [hits, of]} from the stored rows."""
    out, named = {}, {}
    hit = lambda r, o: bool(o) and explains(r["gap_cp"], o.get("blocked_cp"), r["bands_cp"])
    for source, key in (("reason", "online"), ("aim", "tournaments")):
        used = [r for r in d[source]["rows"] if r["status"] == "SEPARATED"]
        reasons = {r["case"]: {f for f in EARLY if hit(r, r["reasons"].get(f))} for r in used}
        named[source] = reasons
        out[key] = [sum(map(bool, reasons.values())), len(used)]
        fakes = [hit(r, r["controls"].get(c)) for r in used for c in ("RANDOM_REPLY", "RANDOM_FOLLOW") if r["controls"].get(c)]
        out[key + ", random moves"] = [sum(fakes), len(fakes)]
    for source, key in (("fresh", "Bundesliga"), ("why", "national")):
        p = d[source]["pairs"]
        out[key] = [p["NAMED"], p["NAMED"] + p["SILENT"]]
    out["national, named rows that pass the rule"] = [sum(hit(r, r["option"]) for r in d["why"]["rows"]), len(d["why"]["rows"])]

    every = [(r, o) for r in d["kpk"]["rows"] for o in r["options"]]
    for label, part in (("", every), (" without random moves", [(r, o) for r, o in every if not o["kind"].startswith("RANDOM")])):
        says = [(o["status"] == "EXPLAINS", o["exact"]) for _, o in part]
        both = sum(s and e for s, e in says)
        out["endings precision" + label] = [both, sum(s for s, _ in says)]
        out["endings recall" + label] = [both, sum(e for _, e in says)]
    proposed = [o["exact"] for _, o in every if not o["kind"].startswith("RANDOM")]
    out["endings, every proposed move named untested"] = [sum(proposed), len(proposed)]

    rows = [r for r in d["second"]["second_engine"]["rows"]]
    agree = [r for r in rows if r["status"] == "SEPARATED" and r["better"] == r["pair"][0]]
    sf16 = {**{(1, c): f for c, f in named["reason"].items()}, **{(2, c): f for c, f in named["aim"].items()}}
    both = [(r, sf16[r["source"], r["case"]]) for r in agree]
    both = [(r, f) for r, f in both if f]
    out["second engine agrees on the move"] = [len(agree), len(rows)]
    out["second engine"] = [sum(any(r["asked"][x]["status"] == "EXPLAINS" for x in f if x in r["asked"]) for r, f in both), len(both)]
    out["second engine, random move"] = [sum(any(c["status"] == "EXPLAINS" for c in r["controls"].values()) for r, _ in both), len(both)]

    silent = d["fresh"]["rows"]
    ok = lambda r, k: any(hit(r, o) for o in r["options"][k])
    fake = lambda r, k: any(hit(r, c) for o in r["options"][k] for c in o["controls"])
    for label, kinds in (("later move", "A"), ("two replies", "C"), ("either", "AC"), ("together", "B")):
        out[label] = [sum(any(ok(r, k) for k in kinds) for r in silent), len(silent)]
        out[label + ", random"] = [sum(any(fake(r, k) for k in kinds) for r in silent), len(silent)]
    for label, k in (("later move in 17.1", "A"), ("two replies in 17.1", "C")):
        part = [r for r in d["second_pass"]["rows"] if r["status"] == "SEPARATED" and r["better"] == r["pair"][0] and r["named"][k]]
        out[label] = [sum(any(x["status"] == "EXPLAINS" for x in r["asked"][k]) for r in part), len(part)]

    rows = d["why"]["rows"]
    for label, kinds in (("wins", ("WINS",)), ("threatens", ("THREATENS",)), ("wins or threatens", ("WINS", "THREATENS"))):
        out[label] = [sum(any(r[k]["yes"] for k in kinds) for r in rows), len(rows)]
        out[label + ", random"] = [sum(any(r["controls"][k] and r["controls"][k]["yes"] for k in kinds) for r in rows), len(rows)]
    for label, k in (("wins in 17.1", "WINS"), ("threatens in 17.1", "THREATENS")):
        part = [r for r in d["why171"]["rows"] if r["explains"] and k in r["said"]]
        out[label] = [sum(bool(r["holds"].get(k)) for r in part), len(part)]
    said = lambda r, o, x: hit(r, o[x])
    pairs = [(r, o) for r in d["two_lines"]["rows"] for o in r["options"]]
    for label, x in (("games, ban or two lines: named by both", "TWO"), ("games, ban and its repeat: named by both", "AGAIN")):
        out[label] = [sum(said(r, o, "BAN") and said(r, o, x) for r, o in pairs), sum(said(r, o, "BAN") or said(r, o, x) for r, o in pairs)]
    solved = [(r, o) for r in d["two_lines"]["solved"] for o in r["options"]]
    for rule, x in (("ban", "BAN"), ("two lines", "TWO")):
        for word, truth in (("whole line", "WHOLE"), ("at once", "ONCE")):
            out[f"endings, {rule}, {word}"] = [sum(said(r, o, x) and o[truth] for r, o in solved), sum(said(r, o, x) for r, o in solved)]
        old = {(r["case"], o["kind"]): said(r, o, x) for r, o in pairs}
        new = [(old[r["case"], o["kind"]], said(r, o, x)) for r in d["two171"]["rows"] for o in r["options"]]
        out[f"{rule} kept by 17.1"] = [sum(a and b for a, b in new), sum(a for a, _ in new)]
    total = [out[k] for k in ("online", "tournaments", "Bundesliga", "national")]
    out["all four samples"] = [sum(a for a, _ in total), sum(b for _, b in total)]
    return out


VARIANTS = {"as used: half, every depth, beyond noise": {}, "a third may stay": {"keep": 1 / 3}, "two thirds may stay": {"keep": 2 / 3}, "half on average": {"when": "average"},
            "half at the last depth only": {"when": "last"}, "no noise band on the change": {"band": False}}


def ablate(d):
    """{variant: {measure: [hits, of]}}: what each part of the rule does. Chosen after the results."""
    out = {}
    surveys = [r for s in ("reason", "aim") for r in d[s]["rows"] if r["status"] == "SEPARATED"]
    # The solved ending keeps no noise band per pair; its gaps are thousands of centipawns.
    ends = [(r, o) for r in d["kpk"]["rows"] for o in r["options"] if not o["kind"].startswith("RANDOM")]
    for name, how in VARIANTS.items():
        hit = lambda r, o: bool(o) and explains(r["gap_cp"], o.get("blocked_cp"), r.get("bands_cp") or [0] * len(r["gap_cp"]), **how)
        fakes = [hit(r, r["controls"].get(c)) for r in surveys for c in ("RANDOM_REPLY", "RANDOM_FOLLOW") if r["controls"].get(c)]
        says = [(hit(r, o), o["exact"]) for r, o in ends]
        both = sum(s and e for s, e in says)
        out[name] = {"pairs explained": [sum(any(hit(r, r["reasons"].get(f)) for f in EARLY) for r in surveys), len(surveys)], "random moves named": [sum(fakes), len(fakes)],
                     "right in endings": [both, sum(s for s, _ in says)], "found in endings": [both, sum(e for _, e in says)]}
    return out


def ablation_table(rows):
    names = list(next(iter(rows.values())))
    show = lambda c: f"{c[0]} of {c[1]}" + (f", {wilson(*c)[0]}%" if c[1] else "")
    lines = ["# What each part of the rule does", "", "Written by `reproduce.py`; do not edit. Chosen after the results were known.", "Two surveys of 153 clear differences, and the solved endings without the random moves.", "",
             "| Rule | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|"]
    return "\n".join(lines + ["| " + " | ".join([k] + [show(v[n]) for n in names]) + " |" for k, v in rows.items()]) + "\n"


def compare(counts, claims=CLAIMS):
    return [f"{k}: counted {counts.get(k)}, claimed {v}" for k, v in claims.items() if counts.get(k) != v]


def table(counts):
    lines = ["# Numbers counted again from the stored searches", "", "Written by `reproduce.py`; do not edit.", "", "| Measure | Count | Share, Wilson 95% | Checked against a claimed count |", "|---|---|---|---|"]
    for k, (a, b) in counts.items():
        w = wilson(a, b)
        lines.append(f"| {k} | {a} of {b} | {f'{w[0]}% [{w[1]}, {w[2]}]' if w else 'none'} | {'equal' if k in CLAIMS else 'no'} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("folder", type=Path)
    p.add_argument("--write", action="store_true")
    a = p.parse_args(argv)
    data = load(a.folder)
    counts = count(data)
    found, texts = compare(counts), {HERE / "tables" / "COUNTS.md": table(counts), HERE / "tables" / "ABLATION.md": ablation_table(ablate(data))}
    for x in found:
        print("REPRODUCE_FAIL:", x, file=sys.stderr)
    for target, text in texts.items() if not found else ():
        if a.write:
            target.write_text(text, encoding="utf-8", newline="\n")
        elif not target.is_file() or target.read_text(encoding="utf-8") != text:
            found.append(target.name)
            print(f"REPRODUCE_FAIL: tables/{target.name} is not this output", file=sys.stderr)
    if not found:
        print(f"REPRODUCE_PASS: {len(CLAIMS)} claimed counts, {len(counts)} in all")
    return int(bool(found))


if __name__ == "__main__":
    raise SystemExit(main())
