import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dynamics"))
import mistakes_at_20 as Q

GATES = {"G1": {"pass": True}, "G3": {"pass": True}}


def rows(n=100, alive=95, played_story=True, control_story=False, noisy=False, same=True):
    out = []
    for i in range(n):
        base = {"same_path": same, "loss14": 100, "story14": True}
        kind = "MISTAKE" if i < alive else "SOUND"
        out.append({**base, "id": f"1|{i}|played", "kind": kind, "story": played_story and i % 4 == 0, "clocked": "SOUND" if noisy and i % 2 else kind})
        out.append({**base, "id": f"1|{i}|control", "kind": "MISTAKE", "story": control_story and i % 4 == 0})
        out.append({**base, "id": f"1|{i}|sound", "kind": "SOUND", "story": False})
    return out


class MistakesAt20Tests(unittest.TestCase):
    def verdict(self, **k):
        r = Q.analyze(rows(**k), GATES, 400)
        return r["K"]["status"], r["S"]["status"]

    def test_verdicts(self):
        self.assertEqual(self.verdict(), ("ROBUST", "HOLDS"))
        self.assertEqual(self.verdict(alive=70, control_story=True), ("PARTLY", "FAILS"))
        self.assertEqual(self.verdict(alive=40), ("FRAGILE", "HOLD"))

    def test_an_unstable_label_or_another_search_path_holds(self):
        self.assertEqual(self.verdict(noisy=True), ("HOLD", "HOLD"))
        self.assertEqual(self.verdict(same=False), ("HOLD", "HOLD"))

    def test_label_follows_the_rule_of_the_study(self):
        gap = lambda v: {d: v for d in range(1, 21)}
        self.assertEqual([Q.label(gap(-100), *x) for x in ((-50, 50), (350, 450), (-450, -350))], ["MISTAKE", "STILL_WINNING", "ALREADY_LOST"])
        self.assertEqual([Q.label(gap(v), 0, 0) for v in (-60, -40, 5, None)], ["INACCURACY", "SOUND", "SOUND", "HOLD"])
        self.assertEqual(Q.label({**gap(-100), 19: -70}, 0, 0), "INACCURACY")


if __name__ == "__main__":
    unittest.main()
