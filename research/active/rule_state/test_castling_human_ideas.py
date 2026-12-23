"""Named for the discovery pattern of verify_local; tests dynamics/human_ideas."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dynamics"))
import human_ideas as H

OK = {k: {"pass": True} for k in ("G1", "G2", "G3")}
FEN = "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1"


def result(pull=True, threat=False, oversight=True, kind="MISTAKE"):
    return {"kind": kind, "fen": FEN, "move": "e2e4", "loss_cp": 100, "pull_until": 5 if pull else None, "threat": {} if threat else None, "oversight": {} if oversight else None, "hidden_until": None}


def rows(n=80, control=None, placebo=False, **k):
    control = result(pull=False) if control is None else control
    return [{"year": 1850 + i, "result": result(**k), "control": control, "placebo": [placebo] * 3} for i in range(n)]


class HumanIdeaTests(unittest.TestCase):
    def status(self, data, gates=OK):
        return "".join(v["status"] + " " for v in H.analyze(data, gates, 300)["verdicts"].values()).split()

    def test_verdicts(self):
        self.assertEqual(self.status(rows()), ["HUMAN_PULL", "NO_AIM", "HUMAN_STORY", "BROAD"])
        self.assertEqual(self.status(rows(oversight=False)), ["HUMAN_PULL", "NO_AIM", "NO_STORY", "NARROW"])

    def test_a_story_that_fits_unplayed_moves_too_is_rejected(self):
        self.assertEqual(self.status(rows(control=result()))[:3], ["NO_PULL", "NO_AIM", "NO_STORY"])

    def test_trap_verdict_appears_only_when_measured(self):
        self.assertNotIn("T", H.analyze(rows(), OK, 50)["verdicts"])
        data = rows()
        for r in data:
            r["result"]["trap"], r["control"] = {}, {**r["control"], "trap": None}
        v = H.analyze(data, OK, 300)["verdicts"]
        self.assertEqual((v["T"]["status"], v["M"]["status"]), ("HUMAN_TRAP", "HUMAN_MOTIVE"))
        for r in data:
            r["control"]["trap"] = {}
        self.assertEqual(H.analyze(data, OK, 300)["verdicts"]["T"]["status"], "NO_TRAP")

    def test_holds(self):
        self.assertEqual(set(self.status(rows(placebo=True))), {"HOLD"})
        self.assertEqual(set(self.status(rows(), {**OK, "G3": {"pass": False}})), {"HOLD"})
        self.assertEqual(set(self.status(rows(n=40))), {"HOLD"})

    def test_position_is_before_the_played_move(self):
        import chess
        moves = "g1f3 g8f6 f3g1 f6g8".split() * 12
        r = H.position(" ".join(moves), 1900, moves)
        self.assertIn(chess.Move.from_uci(r["played"]), chess.Board(r["fen"]).legal_moves)


if __name__ == "__main__":
    unittest.main()
