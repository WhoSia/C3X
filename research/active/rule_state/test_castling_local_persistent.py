import unittest

import local_persistent_games as G


class LocalPersistentTests(unittest.TestCase):
    def test_local_implies_persistent_and_not_the_converse(self):
        c = G.run(60000, False)
        self.assertGreater(sum(k for (_, local, _p), k in c.items() if local), 50)
        for kind in ("REPLY", "FOLLOW_UP"):
            self.assertEqual(c[kind, True, False], 0)
            self.assertGreater(c[kind, False, True], 0)

    def test_control_the_condition_is_needed(self):
        self.assertGreater(sum(k for (_, local, p), k in G.run(60000, True).items() if local and not p), 0)

    def test_solver_on_a_hand_made_game(self):
        # 0 White to move: to 1 (won) or 2 (dead end)
        succ, white = [[(1, "x"), (2, "y")], [], []], [True, False, False]
        self.assertEqual(G.solve(succ, white, [1]), {0, 1})
        self.assertEqual(G.solve(succ, white, [1], "x"), {1})


if __name__ == "__main__":
    unittest.main()
