import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dynamics"))
import annotator_match as A
import annotator_match_2 as B

G = [str(i) for i in range(12)]
LENGTH = {g: 80 for g in G}
MARKED = {g: {10 + int(g): None, 31: None, 50: None} for g in G}


class MatchTests(unittest.TestCase):
    def run_it(self, scenes, plain, marked=MARKED):
        r = A.analyze(marked, scenes, plain, LENGTH, 500)
        return r["R"]["status"], r["L"]["status"]

    def test_verdicts(self):
        hit, miss = {g: set(MARKED[g]) for g in G}, {g: {1, 2, 3} for g in G}
        self.assertEqual(self.run_it(hit, miss), ("ABOVE_CHANCE", "STORY_ADDS"))
        self.assertEqual(self.run_it(miss, hit), ("NO_BETTER", "STORY_LOSES"))
        self.assertEqual(self.run_it(hit, hit)[1], "NO_DIFFERENCE_SHOWN")

    def test_choosing_every_move_is_chance(self):
        everything = {g: set(range(80)) for g in G}
        self.assertEqual(self.run_it(everything, everything)[0], "NO_BETTER")

    def test_few_notes_or_a_matching_shifted_control_hold(self):
        hit = {g: set(MARKED[g]) for g in G}
        self.assertEqual(self.run_it(hit, hit, {g: MARKED[g] for g in G[:8]}), ("HOLD", "HOLD"))
        wide = {g: set(MARKED[g]) | {p + A.SHIFT for p in MARKED[g]} for g in G}
        self.assertEqual(self.run_it(wide, hit), ("HOLD", "HOLD"))

    def test_only_moves_both_readings_name_and_that_were_played(self):
        n = lambda game, number, white, uci, better=None: {"game": game, "number": number, "white": white, "uci": uci, "better": better}
        games = {"1": ["e2e4", "e7e5", "g1f3"]}
        first = [n("1", 1, False, "e7e5"), n("1", 2, True, "g1f3"), n("1", 1, True, "d2d4"), n("9", 1, True, "e2e4")]
        second = [n("1", 1, False, "e7e5", "c7c5"), n("1", 1, True, "d2d4")]
        self.assertEqual(A.agreed(first, second, games), ({"1": {1: "c7c5"}}, 3))

    def test_plain_list_takes_the_largest_losses(self):
        rows = [{"index": i, "value_cp": 0, "loss_cp": x} for i, x in enumerate((5, 90, -3, 40))] + [{"index": 9, "loss_cp": 999}]
        self.assertEqual(A.plain_list(rows, 2), {1, 3})

    def test_second_comparison(self):
        hit, miss = {g: set(MARKED[g]) for g in G}, {g: {1, 2, 3} for g in G}
        run = lambda new, old: B.compare(MARKED, new, old, miss, new, LENGTH, 400)
        self.assertEqual([run(hit, miss)["N"]["status"], run(miss, hit)["N"]["status"], run(hit, hit)["N"]["status"]], ["IMPROVED", "WORSE", "NO_CHANGE_SHOWN"])
        self.assertEqual(run(hit, miss)["precision"]["new_errors"], [36, 36])
        few = {g: MARKED[g] for g in G[:5]}
        self.assertEqual(B.compare(few, hit, miss, miss, hit, LENGTH, 100)["N"]["status"], "HOLD")


if __name__ == "__main__":
    unittest.main()
