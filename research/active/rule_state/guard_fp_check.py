"""Confusion table and invariants while the guard's false positives are repaired.

Frozen before the repairs. Baseline: product/ of cef103fa; candidate: the tree.
Same 172 stored sentences; labels from guard_refuted_labels_20261231.json.
Classes: HALLUCINATION (Rhe1) and INVENTED (Bxg2) must stay REFUTED; AMBIGUOUS
must not become SUPPORTED; GUARD_FALSE_POSITIVE should leave REFUTED; OTHER is
every unlabelled sentence and must not newly become REFUTED.
FAIL on any broken invariant. Every changed sentence is listed to be read.
Limit: the repairs are designed on these sentences; nothing here is held out.
No engine, network or model call. Learner sentence: none (tool defect).

Usage: python guard_fp_check.py BASELINE_PRODUCT_DIR
"""
import json
import sys
from collections import Counter
from pathlib import Path

from guard_before_after import rows

HERE = Path(__file__).resolve().parent


def labels():
    data = json.loads((HERE / "guard_refuted_labels_20261231.json").read_text())
    out = {tuple(x[:3]): x[3] for x in data["refuted"]}
    out.update({tuple(x[:3]): x[3] for x in data["unbound"] if x[3] == "INVENTED"})
    return out


def check(baseline, candidate, known):
    table, changed, broken = {}, [], []
    for old, new in zip(baseline, candidate, strict=True):
        key = (old[0].replace("llm_reasons_", ""), old[1], old[2])
        label, was, now = known.get(key, "OTHER"), old[3], new[3]
        cell = table.setdefault(label, Counter())
        cell[f"{was}->{now}"] += 1
        if was != now:
            changed.append([*key, label, was, now])
        if ((label in ("HALLUCINATION", "INVENTED") and now != "REFUTED")
                or (label == "AMBIGUOUS" and now == "SUPPORTED")
                or (label == "OTHER" and now == "REFUTED" != was) or new[5]):
            broken.append([*key, label, was, now])
    return {"status": "FAIL" if broken else "OK", "broken": broken,
            "table": {k: dict(sorted(v.items())) for k, v in sorted(table.items())},
            "changed": changed}


if __name__ == "__main__":
    result = check(rows(Path(sys.argv[1])), rows(HERE.parents[2] / "product"), labels())
    print(json.dumps(result, sort_keys=True))
