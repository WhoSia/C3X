import contextlib
import os
import unittest
import unittest.mock

import chess

import c3x_bishop_colour as B
import c3x_reason_check as R

BANDS = [10] * 4
flat = lambda v: [v] * 4


class JudgeTests(unittest.TestCase):
    def status(self, full, blocked, bands=BANDS):
        return R.judge(full, blocked, bands)["status"]

    def test_labels(self):
        self.assertEqual(self.status(flat(100), flat(40)), "EXPLAINS")
        self.assertEqual(self.status(flat(100), flat(-30)), "EXPLAINS")
        self.assertEqual(self.status(flat(100), flat(70)), "CONTRIBUTES")
        self.assertEqual(self.status(flat(100), flat(95)), "NO_RESOLVED_EFFECT")

    def test_a_block_that_widens_the_gap_is_no_reason(self):
        self.assertEqual(self.status(flat(100), flat(200)), "NO_RESOLVED_EFFECT")

    def test_one_depth_within_noise_is_enough_to_withhold(self):
        self.assertEqual(self.status([100, 100, 10, 100], flat(0)), "NOT_SEPARATED")
        self.assertEqual(self.status(flat(100), [0, 0, 95, 0]), "NO_RESOLVED_EFFECT")

    def test_half_is_asked_at_every_depth_not_on_average(self):
        # The average keeps exactly half, two depths keep nine tenths.
        self.assertEqual(self.status(flat(100), [90, 90, 10, 10], [5] * 4), "CONTRIBUTES")
        self.assertEqual(self.status([200, 100, 100, 100], [100, 50, 50, 50], [5] * 4), "EXPLAINS")

    def test_malformed_rows_hold(self):
        for args in (([], [], []), (flat(100), [0] * 3), (flat(100), flat(0), [10] * 3), (flat(100), []), (flat(100), flat(float("nan"))), (flat(float("inf")), flat(0))):
            self.assertEqual(self.status(*args), "HOLD_INCOMPLETE")

    def test_a_worse_better_move_is_not_separated(self):
        self.assertEqual(self.status(flat(-100), flat(-10)), "NOT_SEPARATED")

    def test_missing_scores_hold(self):
        for args in ((flat(100), [None, 0, 0, 0]), ([None] + [100] * 3, flat(0)), (flat(100), flat(0), [None] + [10] * 3)):
            self.assertEqual(self.status(*args), "HOLD_INCOMPLETE")


class ProposalTests(unittest.TestCase):
    def test_codes(self):
        b = chess.Board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
        self.assertEqual([R.code(b, chess.Move.from_uci(m)) for m in ("e1g1", "e1c1", "a1a8")], ["wKe1h1", "wKe1a1", "wRa1a8"])
        b.turn = chess.BLACK
        self.assertEqual(R.code(b, chess.Move.from_uci("e8g8")), "bKe8h8")
        self.assertEqual(R.pushes(chess.BLACK, chess.C5), ["bPc6c5", "bPc7c5"])
        self.assertEqual(R.pushes(chess.WHITE, chess.D5), ["wPd4d5"])

    def test_families_from_two_lines(self):
        b = chess.Board("r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3")
        out = R.proposals(b, ["g8f6", "e1g1", "f8c5"], ["f7f6", "d2d4", "e5d4"])
        self.assertEqual({k: v["san"] for k, v in out.items()}, {"CASTLING": "O-O", "FOLLOW_UP": "Bc5", "REPLY": "d4", "BREAK": "d4"})
        self.assertEqual(out["REPLY"]["moves"], ["wPd3d4", "wPd2d4"])
        # A push that touches no enemy pawn is not a break; captures are not either.
        self.assertNotIn("BREAK", R.proposals(b, ["g8f6"], ["f7f6", "a2a3", "a7a6"]))
        with self.assertRaisesRegex(ValueError, "ILLEGAL"):
            R.proposals(b, ["e2e4"], ["f7f6"])


class RecaptureTests(unittest.TestCase):
    def test_taking_back_is_no_reason(self):
        board = chess.Board("r1bqkbnr/pppp1ppp/2n5/4p3/3PP3/5N2/PPP2PPP/RNBQKB1R b KQkq - 0 3")
        trade = ["e5d4", "f3d4", "g8f6", "b1c3"]
        self.assertTrue(R.recapture(board, trade, 1))
        self.assertFalse(R.recapture(board, trade, 2))
        self.assertFalse(R.recapture(board, ["d7d6", "d4e5", "d6e5"], 1))  # takes, but nothing was taken before
        self.assertTrue(R.recapture(board, ["d7d6", "d4e5", "d6e5"], 2))
        self.assertFalse(R.explained([{"status": "EXPLAINS", "recapture": True}]))
        self.assertTrue(R.explained([{"status": "EXPLAINS", "recapture": True}, {"status": "EXPLAINS", "recapture": False}]))


class CheckTests(unittest.TestCase):
    """Fake engine: f6 is worse by 100, all of it through White's d4."""
    FEN = "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3"

    def run_check(self, pair, worse=-100):
        calls = []

        @contextlib.contextmanager
        def make(moves=()):
            calls.append(tuple(moves))
            yield tuple(moves), {"fake": True}

        def observe(engine, fen, moves, depth):
            if fen.split()[1] == "w":  # after the better move d4 costs White 70
                return {"cp": -70 if len(moves) == 1 else 0, "exact": True}
            score = {"g8f6": 0, "f7f6": 0 if "wPd2d4" in engine else worse}
            best = max((m.uci() for m in moves), key=score.get)
            line = {"g8f6": ["g8f6", "e1g1", "f8c5"], "f7f6": ["f7f6", "d2d4", "e5d4"]}[best]
            return {"cp": score[best], "best": best, "exact": True, "pv": line}
        old, R.observe = R.observe, observe
        try:
            return R.check(make, self.FEN, pair), calls
        finally:
            R.observe = old

    def test_only_the_responsible_move_is_named_in_either_order(self):
        for pair in (["g8f6", "f7f6"], ["f7f6", "g8f6"]):
            report, calls = self.run_check(pair)
            self.assertEqual((report["better"], report["status"]), ("g8f6", "SEPARATED"))
            self.assertEqual({k: v["status"] for k, v in report["reasons"].items()},
                             {"REPLY": "EXPLAINS", "BREAK": "EXPLAINS", "FOLLOW_UP": "NO_RESOLVED_EFFECT", "CASTLING": "NO_RESOLVED_EFFECT"})
            # Unblocked once, each distinct option once, then the reply after the better move.
            self.assertEqual((len(calls), report["reasons"]["REPLY"]["after_better"]["fate"]), (5, "ANSWERED"))
        text = R.markdown(report)
        self.assertEqual(text.count("d4"), 1)
        self.assertIn("+100cp에서 +0cp", text)
        self.assertIn("Nf6 뒤에 이 수를 두면 상대가 약 70cp 손해를 봅니다", text)
        reply = report["reasons"]["REPLY"]
        for fate, words in (("GONE", "둘 수 없습니다"), ("STILL_GOOD", "상대의 좋은 수입니다"), ("UNCLEAR", ""), ("HOLD_INCOMPLETE", "")):
            said = R.sentence("REPLY", {**reply, "after_better": {"fate": fate, "cost_cp": [None]}}, report)
            self.assertIn(words, said)
            self.assertEqual(said.endswith("+0cp가 됩니다."), not words)

    def test_equal_moves_get_no_invented_reason(self):
        report, calls = self.run_check(["g8f6", "f7f6"], worse=0)
        self.assertEqual((report["status"], report["reasons"], len(calls)), ("NOT_SEPARATED", {}, 1))
        self.assertIn("만들어 내지 않습니다", R.markdown(report))


class FurtherTests(unittest.TestCase):
    """Fake engine: f6 is worse by 100 unless every move of one cause is forbidden."""
    LINES = {"g8f6": ["g8f6", "d2d3", "f8c5", "e1g1", "e8g8", "c2c3", "d7d6"], "f7f6": ["f7f6", "d2d4", "e5d4", "f3d4", "f8c5", "d4c6"]}

    def run_check(self, *causes, deeper=True):
        calls = []

        @contextlib.contextmanager
        def make(moves=()):
            calls.append(tuple(moves))
            yield tuple(moves), {}

        def observe(engine, fen, moves, depth):
            if fen.split()[1] == "w":
                return {"cp": 0, "exact": True}
            gone = any(set(c) <= set(engine) for c in causes)
            score = {"g8f6": 0, "f7f6": 0 if gone else -100}
            best = max((m.uci() for m in moves), key=score.get)
            line = ["f7f6", "b1c3"] if best == "f7f6" and "wPd2d4" in engine else self.LINES[best]
            return {"cp": score[best], "best": best, "exact": True, "pv": line}
        with unittest.mock.patch.object(R, "observe", observe):
            return R.check(make, CheckTests.FEN, ["g8f6", "f7f6"], deeper=deeper), calls

    def named(self, report):
        return [(o["family"], o["ply"]) for o in report["further"] if o["status"] == "EXPLAINS"]

    def test_a_later_move_is_named_with_its_place(self):
        report, _ = self.run_check(["wNf3d4"])
        self.assertEqual(self.named(report), [("LATER_REPLY", 3)])
        text = R.markdown(report)
        self.assertIn("f6 수순에서 상대의 2번째 수 Nxd4", text)
        self.assertNotIn("혼자 설명하는 것은 없습니다", text)
        report, _ = self.run_check(["bPd7d6", "bPd6d6"], ["bPd7d6"])
        self.assertEqual(self.named(report), [("LATER_FOLLOW", 6)])
        self.assertIn("Nf6 수순에서 이쪽의 4번째 수 d6", R.markdown(report))

    def test_two_replies_are_named_only_together(self):
        report, _ = self.run_check(["wPd2d4", "wNb1c3"])
        self.assertEqual(self.named(report), [("TWO_REPLIES", 1)])
        text = R.markdown(report)
        self.assertIn("응수 두 가지, d4와 Nc3", text)
        self.assertNotIn(" d4,", text.partition("(막아도")[2])  # not listed as useless as well

    def test_silence_stays_silence(self):
        report, _ = self.run_check()
        self.assertEqual(self.named(report), [])
        self.assertIn("혼자 설명하는 것은 없습니다", R.markdown(report))

    def test_no_further_moves_are_tried_when_an_early_move_explains_or_a_survey_asks(self):
        found = {"WINS": {"yes": True, "points": 1}, "THREATENS": {"yes": False}}
        with unittest.mock.patch("c3x_move_strength.explain", return_value=found) as asked:
            early, calls = self.run_check(["wPd2d4"])
            self.assertEqual(asked.call_count, 1)  # reply and break are the same move
            plain, fewer = self.run_check(["wPd2d4"], deeper=False)
            self.assertEqual((asked.call_count, calls), (1, fewer))
        self.assertIn("폰 하나만큼 더 얻고", R.markdown(early))
        self.assertNotIn("strength", plain["reasons"]["REPLY"])
        self.assertNotIn("further", early)
        self.assertNotIn("further", self.run_check(deeper=False)[0])


class FateTests(unittest.TestCase):
    FEN = "4k3/8/8/2n5/8/8/3PP3/4K3 w - - 0 1"

    def fate(self, better, codes, cost=(0, 0)):
        """Fake engine: the asked reply scores -cost, any other move 0."""
        @contextlib.contextmanager
        def make(moves=()):
            yield None, {}

        def observe(engine, fen, moves, depth):
            asked = len(moves) == 1
            return {"cp": -cost[depth] if asked else 0, "exact": cost[depth] is not None}
        with unittest.mock.patch.object(R, "observe", observe):
            return R.fate(make, self.FEN, better, codes, (0, 1))["fate"]

    def test_fates(self):
        self.assertEqual(self.fate("d2d4", ["bNc5d3"], (60, 80)), "ANSWERED")
        self.assertEqual(self.fate("d2d4", ["bNc5d3"], (10, 20)), "STILL_GOOD")
        self.assertEqual(self.fate("d2d4", ["bNc5d3"], (10, 80)), "UNCLEAR")
        self.assertEqual(self.fate("d2d4", ["bNc5e5"]), "GONE")
        # The same squares for another piece are another move.
        self.assertEqual(self.fate("d2d4", ["bBc5d3"]), "GONE")


class BishopTests(unittest.TestCase):
    FEN = "4k3/pp3ppp/8/8/8/3P4/PB3PPP/4K3 w - - 0 1"

    def rows(self, pair, gain):
        # Boards come as bishop, knight, rook for the first and second move.
        return B.check(None, self.FEN, pair, values=lambda exe, boards: [0, -gain, 0, 0, 0, 0])

    def test_sign_threshold_and_direction(self):
        # g2g3 puts a pawn on the dark bishop's colour, h2h3 takes one off it.
        self.assertEqual([r["same_colour_pawns"] for r in self.rows(["h2h3", "g2g3"], 9)], [[1, 3]])
        self.assertEqual((self.rows(["h2h3", "g2g3"], 9)[0]["status"], self.rows(["h2h3", "g2g3"], 9)[0]["favours"]), ("CONFIRMED", "h2h3"))
        self.assertEqual(self.rows(["h2h3", "g2g3"], 4)[0]["status"], "WITHHELD_NOT_CONFIRMED")
        self.assertEqual(self.rows(["h2h3", "g2g3"], -9)[0]["status"], "WITHHELD_NOT_CONFIRMED")

    def test_blocked_diagonal_and_equal_colour_are_not_colour_claims(self):
        self.assertEqual(self.rows(["d3d4", "h2h3"], 99)[0]["status"], "WITHHELD_GEOMETRY_DIFFERS")
        self.assertEqual(self.rows(["e1d1", "f2f4"], 99), [])
        self.assertEqual(self.rows(["b2c3", "h2h3"], 99), [])


class NativeTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("C3X_STOCKFISH"), "C3X_STOCKFISH unset: HOLD")
    def test_stock_engine_is_refused(self):
        with self.assertRaisesRegex(ValueError, "CANNOT_BLOCK"):
            R.run(os.environ["C3X_STOCKFISH"], CheckTests.FEN, ["g8f6", "f7f6"])

    @unittest.skipUnless(os.environ.get("C3X_CASTLING_ENGINE"), "C3X_CASTLING_ENGINE unset: HOLD")
    def test_built_engine_end_to_end(self):
        report = R.run(os.environ["C3X_CASTLING_ENGINE"], CheckTests.FEN, ["f7f6", "g8f6"], (8, 9, 10))
        self.assertTrue(report["capability"]["pass"])
        self.assertEqual(report["better"], "g8f6")


if __name__ == "__main__":
    unittest.main()
