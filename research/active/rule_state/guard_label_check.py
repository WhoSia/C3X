"""Which labelled sentences does the illegal-capture rule move?

Frozen before the guard is changed. Labels: guard_refuted_labels_20261231.json.
Baseline: product/ of ff92d420. Candidate: product/ of the working tree. Same
172 stored sentences, no engine, no network, no model call.
Change under test: in a sentence's line, a capture by the side to move, onto a
square the other side occupies, that no piece of that type can legally make, is
REFUTED instead of UNVERIFIABLE (not after a contrast word).
AMENDED after the first run (HOLD, 0 changes): "while the bishop stays tied up,
so Black grabs ... Bxg2" counted as a contrast. A contrast followed by ", so"
now continues the line. PASS criteria unchanged.
PASS only if every changed sentence goes UNVERIFIABLE->REFUTED, each one is
labelled INVENTED, and no other verdict moves. Otherwise HOLD.
Limit: the rule was designed on the one invented capture in these sentences.
It is a regression result, not a held-out detection rate. Non-capture inventions
are not addressed. Learner sentence: none (tool defect).

Usage: python guard_label_check.py BASELINE_PRODUCT_DIR
"""
import json
import sys
from collections import Counter
from pathlib import Path

from guard_before_after import compare, rows

HERE = Path(__file__).resolve().parent


def check(baseline, candidate):
    data = json.loads((HERE / "guard_refuted_labels_20261231.json").read_text())
    invented = {tuple(x[:3]) for x in data["unbound"] if x[3] == "INVENTED"}
    refuted = {tuple(x[:3]): x[3] for x in data["refuted"]}
    changed = []
    for old, new in zip(baseline, candidate, strict=True):
        key = (old[0].replace("llm_reasons_", ""), old[1], old[2])
        if old[3] != new[3]:
            changed.append([*key, old[3], new[3]])
    ok = all(c[3:] == ["UNVERIFIABLE", "REFUTED"] and tuple(c[:3]) in invented for c in changed)
    after = Counter(label for label in refuted.values())
    after["INVENTED"] = sum(1 for c in changed if tuple(c[:3]) in invented)
    return {"status": "PASS" if ok and changed else "HOLD", "changed": changed,
            "refuted_by_label_before": dict(Counter(refuted.values())),
            "refuted_by_label_after": {k: v for k, v in after.items() if v}}


if __name__ == "__main__":
    old, new = rows(Path(sys.argv[1])), rows(HERE.parents[2] / "product")
    table = compare(old, new)
    print(json.dumps({**check(old, new), "groups": table["groups"]}, sort_keys=True, indent=1))
