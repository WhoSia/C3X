import contextlib
import os
import unittest

import chess

import c3x_move_idea as M

START = chess.STARTING_FEN
OPERA = "rn2kb1r/p3qppp/2p2n2/1p2p1B1/2B1P3/1QN5/PPP2PPP/R3K2R w KQkq - 0 10"


def shape(*head, deep=-100):
    """Gap curve: the given first depths, then deep up to 14."""
    values = list(head) + [deep] * (14 - len(head))
    return {d: v for d, v in enumerate(values, 1)}


class ProfileTests(unittest.TestCase):
    def test_mistake_that_looks_good_early(self):
        p = M.profile(shape(-5, 10, 20, 30, -90))
        self.assertEqual((p["kind"], p["loss_cp"], p["pull_until"], p["seen_from"]), ("MISTAKE", 100, 4, 5))

    def test_a_single_good_depth_is_no_pull(self):
        self.assertIsNone(M.profile(shape(-50, -50, -50, 30, -90))["pull_until"])

    def test_plain_bad_move_and_noise(self):
        self.assertEqual((M.profile(shape())["pull_until"], M.profile(shape())["kind"]), (None, "MISTAKE"))
        self.assertEqual(M.profile({**shape(), 13: -10})["kind"], "INACCURACY")
        self.assertEqual(M.profile(shape(deep=-20))["kind"], "SOUND")
        self.assertEqual(M.profile({**shape(), 3: None})["kind"], "HOLD")

    def test_decided_positions_are_not_mistakes(self):
        self.assertEqual(M.profile(shape(), value=400, best=500)["kind"], "STILL_WINNING")
        self.assertEqual(M.profile(shape(), value=-500, best=-400)["kind"], "ALREADY_LOST")

    def test_hidden_good_move(self):
        self.assertEqual(M.profile(shape(*[-300] * 6, deep=80))["hidden_until"], 6)
        self.assertIsNone(M.profile(shape(deep=80))["hidden_until"])

    def test_restoring_needs_half_the_loss_at_every_depth(self):
        self.assertTrue(M.restored(shape(), shape(deep=-40)))
        self.assertFalse(M.restored(shape(), shape(deep=-60)))
        self.assertFalse(M.restored(shape(), {**shape(deep=0), 13: -90}))


class FakeEngine:
    """Scores by first move; a table may depend on blocked moves and turn."""
    def __init__(self, table):
        self.table, self.calls = table, []

    def make(self, blocked=()):
        self.calls.append(tuple(blocked))

        @contextlib.contextmanager
        def open_():
            yield tuple(blocked), {}
        return open_()

    def curve(self, blocked, board, moves, depth=M.DEPTH):
        rows = {}
        for d in range(1, depth + 1):
            score = {m.uci(): self.table(board, m.uci(), d, blocked) for m in moves}
            best = max(score, key=score.get)
            rows[d] = (score[best], [best] + self.line(board, best, d))
        return rows

    def line(self, board, uci, d):
        return {"b7b5": ["c4b5", "c6b5"] if d < 9 else ["c3b5", "c6b5", "c4b5"]}.get(uci, [])


class ExplainTests(unittest.TestCase):
    BEFORE = "rn2kb1r/pp2qppp/2p2n2/4p1B1/2B1P3/1QN5/PPP2PPP/R3K2R b KQkq - 3 9"

    def explain(self, table):
        fake, old = FakeEngine(table), M.curve
        M.curve = fake.curve
        try:
            return M.explain(fake.make, self.BEFORE, "b7b5"), fake
        finally:
            M.curve = old

    def table(self, refuted):
        def score(board, uci, d, blocked):
            if uci == "b7b5":
                return 20 if d < 9 or "wNc3b5" in blocked and refuted else -160
            if uci == "b5c4":
                return 300
            return 0
        return score

    def test_aim_pull_and_oversight(self):
        r, _ = self.explain(self.table(True))
        self.assertEqual((r["kind"], r["pull_until"], r["threat"]["san"], r["oversight"]["san"]), ("MISTAKE", 8, "bxc4", "Nxb5"))
        self.assertIn("bxc4를 보고 두었고 Nxb5를 놓쳤을 수 있습니다", M.comment(r))

    def test_no_oversight_when_forbidding_changes_nothing(self):
        r, _ = self.explain(self.table(False))
        self.assertIsNone(r["oversight"])
        self.assertNotIn("놓쳤을", M.comment(r))

    def test_a_trap_alone_is_no_statement_about_the_player(self):
        r, _ = self.explain(self.table(True))
        r.update(threat=None, pull_until=None, trap={"bait_san": "Bxb5", "san": "cxb5", "cost_cp": 300, "best_reply_san": "Nxb5"})
        text = M.comment(r)
        self.assertIn("솔깃한 Bxb5로 받으면", text)
        self.assertNotIn("수 있습니다", text)

    def test_no_motive_is_invented(self):
        r, _ = self.explain(lambda board, uci, d, blocked: -160 if uci == "b7b5" else 0)
        self.assertEqual((r["pull_until"], r["threat"]), (None, None))
        self.assertIn("말할 수 없습니다", M.comment(r))

    def test_a_follow_up_that_was_already_there_is_not_the_aim(self):
        # b8d7 wins just as much before the move as after it.
        r, _ = self.explain(lambda board, uci, d, blocked: 300 if uci == "b8d7" and "bNb8d7" not in blocked else -160 if uci == "b7b5" else 0)
        self.assertIsNone(r["threat"])

    def test_expected_recapture_is_not_an_oversight(self):
        board = chess.Board(self.BEFORE)
        self.assertIsNone(M.oversight(None, board, chess.Move.from_uci("b7b5"), shape(), ["b7b5", "c4b5"], ["b7b5", "c4b5", "c6b5"]))

    def trap(self, costs, spared):
        """After 9...b5 the bait c4b5 tempts at low depth; c6b5 punishes it."""
        def score(board, uci, d, blocked):
            if uci == "c4b5":
                return 50 if d <= 6 else 0 if "bPc6b5" in blocked and spared else -costs
            return 10 if uci == "c3b5" else -900
        fake, old = FakeEngine(score), M.curve
        M.curve = lambda blocked, board, moves, depth=M.DEPTH: {d: (v, [l[0], "c6b5"]) for d, (v, l) in fake.curve(blocked, board, moves, depth).items()}
        try:
            return M.trap(fake.make, chess.Board(self.BEFORE), chess.Move.from_uci("b7b5"))
        finally:
            M.curve = old

    def test_trap_names_bait_and_punishment(self):
        t = self.trap(300, True)
        self.assertEqual((t["bait_san"], t["san"], t["best_reply_san"], t["cost_cp"]), ("Bxb5", "cxb5", "Nxb5", 310))

    def test_no_trap_when_cheap_or_not_due_to_that_move(self):
        self.assertIsNone(self.trap(100, True))
        self.assertIsNone(self.trap(300, False))

    def test_particles(self):
        self.assertEqual([M.josa(s, "을", "를") for s in ("Nf3", "Qd5", "O-O", "Rd8#", "e8=Q")], ["Nf3을", "Qd5를", "O-O를", "Rd8#를", "e8=Q을"])
        self.assertEqual([M.josa(s, "으로", "로") for s in ("Kxd1", "Nxe7", "Rg8", "Qd3", "Be2")], ["Kxd1로", "Nxe7로", "Rg8로", "Qd3으로", "Be2로"])


class NativeTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("C3X_CASTLING_ENGINE"), "C3X_CASTLING_ENGINE unset: HOLD")
    def test_opera_game_ninth_move(self):
        pgn = "1. e4 e5 2. Nf3 d6 3. d4 Bg4 4. dxe5 Bxf3 5. Qxf3 dxe5 6. Bc4 Nf6 7. Qb3 Qe7 8. Nc3 c6 9. Bg5 b5 10. Nxb5 *"
        r = M.annotate(os.environ["C3X_CASTLING_ENGINE"], pgn, "black", 9)["moves"][0]
        self.assertEqual((r["san"], r["kind"], r["threat"]["san"], r["oversight"]["san"]), ("b5", "MISTAKE", "bxc4", "Nxb5"))

    @unittest.skipUnless(os.environ.get("C3X_STOCKFISH"), "C3X_STOCKFISH unset: HOLD")
    def test_stock_engine_is_refused(self):
        with self.assertRaisesRegex(ValueError, "CANNOT_BLOCK"):
            M.annotate(os.environ["C3X_STOCKFISH"], "1. e4 *")


if __name__ == "__main__":
    unittest.main()
