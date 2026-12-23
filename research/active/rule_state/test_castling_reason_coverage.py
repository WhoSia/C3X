import unittest

import chess

import reason_coverage as C

OK = {k: {"pass": True} for k in ("G1", "G2", "G3")}
S = lambda status: {"status": status}


def rows(n=80, reply="EXPLAINS", random_reply="NO_RESOLVED_EFFECT", placebo="NO_RESOLVED_EFFECT", every=1):
    return [{"group": C.GROUPS[i % 2], "status": "SEPARATED", "placebo": [placebo] * 3, "bishop": [],
             "reasons": {"REPLY": S(reply if i % every == 0 else "NO_RESOLVED_EFFECT"), "FOLLOW_UP": S("NO_RESOLVED_EFFECT")},
             "controls": {"RANDOM_REPLY": S(random_reply), "RANDOM_FOLLOW": S("NO_RESOLVED_EFFECT")}} for i in range(n)]


class CoverageTests(unittest.TestCase):
    def verdicts(self, *a, gates=OK, **k):
        r = C.analyze(rows(*a, **k), gates, 500)
        return tuple(r[x]["status"] for x in "VRFC")

    def test_verdicts(self):
        self.assertEqual(self.verdicts(), ("BAND_VALID", "INFORMATIVE", "NOT_INFORMATIVE", "BROAD"))
        self.assertEqual(self.verdicts(every=10), ("BAND_VALID", "INFORMATIVE", "NOT_INFORMATIVE", "NARROW"))

    def test_a_check_that_names_random_moves_too_is_not_informative(self):
        self.assertEqual(self.verdicts(random_reply="EXPLAINS")[1], "NOT_INFORMATIVE")

    def test_holds(self):
        self.assertEqual(self.verdicts(placebo="CONTRIBUTES"), ("BAND_INVALID", "HOLD", "HOLD", "HOLD"))
        self.assertEqual(self.verdicts(gates={**OK, "G3": {"pass": False}})[1:], ("HOLD",) * 3)
        self.assertEqual(self.verdicts(n=40)[1:], ("HOLD",) * 3)

    def test_family_counts(self):
        f = C.analyze(rows(), OK, 50)["families"]
        self.assertEqual((f["REPLY"]["explains"], f["REPLY"]["only_source"], f["BREAK"]["proposed"]), (80, 80, 0))

    def test_pairs(self):
        self.assertEqual(C.classify(("a", 50), ("b", 40), "c", -10), ("ERROR", ["a", "c"]))
        self.assertEqual(C.classify(("a", 50), ("b", 30), "a", 50), ("CLOSE", ["a", "b"]))
        for case in ((("a", 50), ("b", 40), "a", 50), (("a", 50), ("b", 40), "c", 30), (("a", 500), ("b", 40), "c", 30), (("a", None), ("b", 40), "c", 30)):
            self.assertIsNone(C.classify(*case))

    def test_random_controls_avoid_the_named_move(self):
        lines = [["g8f6", "e1g1", "c7c5"], ["f7f6", "d2d4"]]
        fen = "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3"
        lines[0][2] = "f8c5"
        for i in range(30):
            out = C.randoms(fen, lines, f"{i:012x}")
            self.assertNotIn("wPd2d4", out["RANDOM_REPLY"])
            self.assertNotEqual(out["RANDOM_FOLLOW"], ["bBf8c5"])
            self.assertTrue(out["RANDOM_REPLY"][0].startswith("w") and out["RANDOM_FOLLOW"][0].startswith("b"))

    def test_candidate_is_before_the_played_move(self):
        moves = "g1f3 g8f6 f3g1 f6g8".split() * 10
        fen, played = C.candidate(moves, "5")
        self.assertIn(chess.Move.from_uci(played), chess.Board(fen).legal_moves)
        self.assertIsNone(C.candidate(moves[:20], "5"))


if __name__ == "__main__":
    unittest.main()
