import unittest
from c3x_target_recurrence import recurring_targets

def branch(reply, uci, ply=3, square="c3", piece="나이트", actor="own", moved=False):
    return {"reply": reply, "reply_uci": reply, "line": {"targets": [
        {"actor": actor, "ply": ply, "uci": uci, "san": uci,
         "targets": [{"square": square, "piece": piece, "next_reply_moves_target": moved}]}
    ]}}

class TargetRecurrenceTests(unittest.TestCase):
    def test_distinct_actions_and_timings(self):
        a = recurring_targets([branch("a", "a1c1", moved=True), branch("b", "b5b4", 7)])
        self.assertEqual(len(a), 1)
        self.assertEqual(a[0]["square"], "c3")
        self.assertEqual([x["ply"] for x in a[0]["observed"]], [3, 7])
        self.assertEqual(a[0]["scope"], "sampled_geometric_target_recurrence")

    def test_missing_target_or_wrong_actor(self):
        a = branch("a", "a1c1")
        self.assertEqual(recurring_targets([a, branch("b", "b5b4", square="d3")]), [])
        self.assertEqual(recurring_targets([a, branch("b", "b5b4", actor="opponent")]), [])
        self.assertEqual(recurring_targets([a, branch("b", "b5b4", ply=1)]), [])
        self.assertEqual(recurring_targets([a, branch("b", "b5b4", piece="비숍")]), [])

    def test_same_move_covered_by_existing_plan(self):
        self.assertEqual(recurring_targets([branch("a", "b5b4"), branch("b", "b5b4", 5)]), [])

    def test_single_or_duplicate_reply(self):
        a = branch("a", "a1c1")
        self.assertEqual(recurring_targets([a]), [])
        self.assertEqual(recurring_targets([a, branch("a", "b5b4")]), [])

if __name__ == "__main__":
    unittest.main()
