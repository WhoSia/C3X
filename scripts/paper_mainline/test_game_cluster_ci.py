"""Unit tests for game_cluster_ci (deterministic; synthetic clusters only in memory)."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_cluster_ci as ci


class GameClusterCiTests(unittest.TestCase):
    def test_wilson_matches_reported_bounds(self):
        self.assertEqual(ci.wilson(510, 998), [48.0, 54.2])
        self.assertEqual(ci.wilson(32, 35), [77.6, 97.0])
        self.assertEqual(ci.wilson(0, 0), [0.0, 100.0])

    def test_row_and_cluster_bootstrap_are_deterministic(self):
        bits = [1, 0, 1, 1, 0, 0, 1, 0]
        clusters = [("g%d" % i, 1, b) for i, b in enumerate(bits)]
        self.assertEqual(ci.row_bootstrap(bits, resamples=500, seed=7),
                         ci.row_bootstrap(bits, resamples=500, seed=7))
        self.assertEqual(ci.cluster_bootstrap(clusters, resamples=500, seed=7),
                         ci.cluster_bootstrap(clusters, resamples=500, seed=7))

    def test_cluster_bootstrap_widens_interval_for_clustered_rows(self):
        # SYNTHETIC test-only clusters: two games all-hit, two all-miss, 10 rows each.
        clusters = [("a", 10, 10), ("b", 10, 10), ("c", 10, 0), ("d", 10, 0)]
        bits = [1] * 20 + [0] * 20
        wide = ci.cluster_bootstrap(clusters, resamples=2000, seed=3)
        narrow = ci.row_bootstrap(bits, resamples=2000, seed=3)
        self.assertEqual(wide, [0.0, 100.0])
        self.assertGreater(narrow[0], 20.0)
        self.assertLess(narrow[1], 80.0)

    def test_committed_datasets_are_singleton_clusters(self):
        for name, rows in ci.datasets().items():
            keys = [k for k, _ in rows]
            self.assertEqual(len(keys), len(set(keys)), name)

    def test_report_marks_v2_game_cluster_unverified(self):
        rep = ci.report()
        self.assertEqual(rep["schema"], "c3x-game-cluster-ci-v1")
        self.assertEqual(rep["unverified"][0]["status"], "UNVERIFIED")
        self.assertIn("game id", rep["unverified"][0]["reason"])
        by = {d["name"]: d for d in rep["datasets"]}
        self.assertEqual((by["recapture_pooled"]["rows"], by["recapture_pooled"]["clusters"]), (998, 998))
        self.assertEqual(by["recapture_pooled"]["share"], 51.1)
        self.assertEqual(by["only_reply_endgame"]["rows"], 35)


if __name__ == "__main__":
    unittest.main()
