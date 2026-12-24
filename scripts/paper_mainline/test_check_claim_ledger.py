import copy
import unittest

import check_claim_ledger as L

TEXTS = {"A_20261223.md": "**Right** in 51 of\n61 pairs, 84% [74, 92]. Random: 0 of 61. **TRANSFERS.** Another part is **HOLD**.", "B_20261224.md": "Now 56 of 80 pairs."}
ROW = {"id": "A1", "class": "core", "claim": "SF17.1 agrees in 51 of 61 pairs", "target": "Product", "report": "A_20261223.md", "quotes": ["51 of 61 pairs, 84%"],
       "n": "61 pairs", "ci": "[74, 92]", "control": "Random: 0 of 61", "labels": ["TRANSFERS"], "prereg": "abc", "runner": "x.py", "receipt": "-",
       "relation": "", "replaces_or_repeats": [], "withdrawn_by": ""}
OTHER = {**ROW, "id": "B1", "class": "support", "claim": "56 of 80", "report": "B_20261224.md", "quotes": ["56 of 80"], "n": L.NONE, "ci": L.NONE, "control": L.NONE, "labels": [], "prereg": L.NONE}
CONFLICT = {"id": "X1", "measure": "m", "a": {"report": "A_20261223.md", "quote": "51 of 61"}, "b": {"report": "B_20261224.md", "quote": "56 of 80"},
            "status": "resolved", "reason": "a later rule", "decided_by": {"report": "B_20261224.md", "quote": "Now 56"}}
GOOD = {"rows": [ROW, OTHER], "waived": {"A_20261223.md": {"HOLD": "concerns another part"}}, "contradictions": [CONFLICT]}


class LedgerTests(unittest.TestCase):
    def broken(self, change, message):
        x = copy.deepcopy(GOOD)
        change(x)
        found = L.problems(x, TEXTS)
        self.assertTrue(any(message in f for f in found), (message, found))

    def test_good_ledger_passes(self):
        self.assertEqual(L.problems(GOOD, TEXTS), [])

    def test_each_rule_rejects(self):
        row = lambda **kw: lambda x: x["rows"][0].update(kw)
        cases = [
            (row(quotes=["52 of 61 pairs, 84%"]), "not in A_"), (row(claim="agrees in 52 of 61"), "number 52"), (row(ci="[75, 92]"), "not in A_"),
            (row(labels=["TRUSTED"]), "not in A_"), (row(labels=["TRANSFERS", "HOLD"]), "failure label"), (row(control=L.NONE), "without control"),
            (row(prereg=L.NONE), "without prereg"), (row(quotes=[]), "no quote"), (row(replaces_or_repeats=["Z9"]), "unknown row"),
            (row(withdrawn_by="C.md"), "unknown report"), (lambda x: x["rows"].pop(), "without a row: B_"), (lambda x: x["waived"].clear(), "failure label lost: HOLD"),
            (lambda x: x["rows"].extend({**ROW, "id": f"C{i}"} for i in range(5)), "6 core rows"), (lambda x: x["rows"][1].update({"class": "duplicate"}), "duplicate of nothing"),
            (lambda x: x["contradictions"][0].pop("decided_by"), "resolved by nothing"), (lambda x: x["contradictions"][0]["b"].update(quote="50 of 80"), "not in B_"),
            (lambda x: x["waived"]["A_20261223.md"].update(HOLD="ok"), "waiver without a reason"), (lambda x: x["rows"][1].update(id="A1"), "id used twice")]
        for change, message in cases:
            with self.subTest(message):
                self.broken(change, message)

    def test_digits_inside_names_are_not_numbers(self):
        self.assertEqual(L.numbers("SF17.1 and R82B: 1,120 of 0.5, then 7."), {"1120", "0.5", "7"})

    def test_history_rejects_a_commit_that_is_not_there(self):
        found, held = L.history([{**ROW, "prereg": "0" * 40}])
        self.assertTrue(held or "no commit" in found[0])

    def test_history_rejects_a_registration_after_its_result(self):
        """Real history: a later registration of another study cannot stand for this row."""
        if L.git("rev-parse", "--is-shallow-repository").stdout.strip() != "false":
            self.skipTest("shallow history: HOLD")
        kpk = {**ROW, "report": "KPK_TRUTH_20261223.md", "quotes": ["is right 137 times"], "prereg": "caaea94d", "runner": "research/active/rule_state/kpk_reasons.py"}
        self.assertEqual(L.history([kpk])[0], [])
        self.assertIn("does not touch", L.history([{**kpk, "prereg": "932da487"}])[0][0])
        late = {**kpk, "prereg": "894de324", "runner": "research/active/rule_state/why_strong.py"}
        self.assertIn("not before", L.history([late])[0][0])

    def test_a_new_report_is_noted_and_a_missing_one_fails(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            for n in ("NEW_20261224.md", "PAPER_X_20261224.md", "A_20261223.md"):
                (Path(d) / n).write_text("x", encoding="utf-8")
            self.assertEqual(L.unlisted(Path(d), ["A_20261223.md"]), ["NEW_20261224.md"])
        self.assertTrue(any("not in B_" in f for f in L.problems(GOOD, {**TEXTS, "B_20261224.md": ""})))

    def test_rendered_table_keeps_one_line_per_row(self):
        text = L.render({**GOOD, "rows": [{**ROW, "control": "a | b\nc"}, OTHER]})
        self.assertIn("| a / b c |", text)


if __name__ == "__main__":
    unittest.main()
