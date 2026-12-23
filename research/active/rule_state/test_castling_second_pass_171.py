import unittest

import second_pass_171 as S


def rows(n=40, kept=36, fake=0, same=True, placebo="NO_RESOLVED_EFFECT"):
    s = lambda ok: [{"status": "EXPLAINS" if ok else "CONTRIBUTES"}]
    return [{"status": "SEPARATED", "better": "a" if same else "b", "pair": ["a", "b"], "own": {}, "placebo": [placebo] * 3,
             "asked": {"A": s(i < kept), "C": []}, "controls": {"A": s(i < fake), "C": []}} for i in range(n)]


class SecondPassTests(unittest.TestCase):
    def status(self, data, gate=True):
        return S.analyze(data, {"G1": {"pass": gate}}, 400)["kinds"]["A"]["status"]

    def test_verdicts(self):
        self.assertEqual(self.status(rows()), "TRANSFERS")
        self.assertEqual(self.status(rows(kept=22)), "PARTLY")
        self.assertEqual(self.status(rows(kept=8)), "ENGINE_BOUND")
        self.assertEqual(self.status(rows(kept=36, fake=36)), "ENGINE_BOUND")
        for bad in (rows(n=24, kept=24), rows(same=False), rows(placebo="EXPLAINS")):
            self.assertEqual(self.status(bad), "HOLD")
        self.assertEqual(self.status(rows(), gate=False), "HOLD")

    def test_only_named_options_are_asked(self):
        o = lambda ok, m: {"status": "EXPLAINS" if ok else "NO", "moves": [m], "controls": [{"moves": ["r" + m], "status": "NO"}]}
        r = {"case": 1, "group": "ERROR", "fen": "f", "pair": ["a", "b"], "options": {"A": [o(True, "x"), o(False, "y")], "B": [o(True, "z")], "C": []}}
        got = S.tasks([r, {**r, "options": {"A": [], "B": [o(True, "z")], "C": []}}])
        self.assertEqual([t["named"] for t in got], [{"A": [{"moves": ["x"], "controls": [["rx"]]}], "C": []}])


if __name__ == "__main__":
    unittest.main()
