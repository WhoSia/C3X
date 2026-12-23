import unittest

from check_breadth import problems

TARGETS = "## Target capabilities and discriminating outcomes\n\n| Capability | T |\n|---|---|\n| Product | x |\n| Circuits | x |\n\n## Next\n"


def state(topics=("a", "b", "a", "c", "b"), dates=("2026-12-23", "never"), learner="a sentence", target="Product", pad=""):
    units = "".join(f"| 2026-12-23 | u{i} | {target} | {t} | {learner} |\n" for i, t in enumerate(topics))
    return ("# S\n## Breadth map\n\n| Target | Last | Next |\n|---|---|---|\n" + "".join(f"| {n} | {d} | x |\n" for n, d in zip(("Product", "Circuits"), dates))
            + "\n## Unit log\n\n| Date | Unit | Target | Topic | Learner |\n|---|---|---|---|---|\n" + units + "\n## End\n" + pad)


class BreadthTests(unittest.TestCase):
    def test_pass(self):
        self.assertEqual(problems(state(), TARGETS), [])

    def test_rejects_each_failure(self):
        cases = {"go wide": state(topics=("a", "b", "a", "c", "a")), "lacks target: Circuits": state(dates=("2026-12-23",)), "no date for: Product": state(dates=("soon", "never")),
                 "does not say": state(learner=""), "names no program target": state(target="Fun"), "limit": state(pad="x" * 15000)}
        for message, text in cases.items():
            found = problems(text, TARGETS)
            self.assertTrue(any(message in f for f in found), (message, found))

    def test_rejects_a_table_cut_by_a_blank_line(self):
        cut = state().replace("| 2026-12-23 | u3", "\n| 2026-12-23 | u3")
        self.assertEqual(problems(cut, TARGETS), ["blank line inside the table of: Unit log"])

    def test_two_tables_in_one_section_are_fine(self):
        self.assertEqual(problems(state(pad="\n| A |\n|---|\n| 1 |\n\n| B |\n|---|\n| 2 |\n"), TARGETS), [])

    def test_old_units_leave_the_window(self):
        self.assertEqual(problems(state(topics=("a", "a", "a", "b", "c", "d", "e", "f")), TARGETS), [])

    def test_missing_tables(self):
        self.assertTrue(problems("# S\n", TARGETS))
        self.assertTrue(problems(state(), "# none\n"))


if __name__ == "__main__":
    unittest.main()
