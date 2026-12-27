import unittest

import chess
import c3x_half_right as H

FEN = "r4rk1/1b2ppbp/p4qp1/2p5/P1B5/2p1BN2/1P1Q1PPP/2KR3R w - - 0 17"  # 17.bxc3 and 17.Qxc3
U = chess.Move.from_uci


class HalfRightTests(unittest.TestCase):
    def card(self, fen, b, a, best, lost, other):
        """judge() with a given result of the search outside the shared half."""
        asked, old = [], H.scores
        H.scores = lambda engine, board, moves: (asked.extend(moves), (other, [moves[0].uci()]))[1]
        try:
            board = chess.Board(fen)
            got = {"move": b, "better": [a], **H.judge(None, board, U(b), U(a), best, lost)}
        finally:
            H.scores = old
        return board, got, asked

    def test_kinds(self):
        k = lambda fen, a, b: H.kind(chess.Board(fen), U(a), U(b))
        self.assertEqual(k(FEN, "d2c3", "b2c3"), "SQUARE")
        self.assertEqual(k(FEN, "d2e2", "d2c3"), "PIECE")
        self.assertIsNone(k(FEN, "h2h3", "b2c3"))
        # One pawn, one square, two pieces to choose from is neither.
        self.assertIsNone(k("8/P6k/8/8/8/8/7K/8 w - - 0 1", "a7a8q", "a7a8n"))
        castle = "4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1"
        self.assertIsNone(k(castle, "e1g1", "e1e2"))
        self.assertIsNone(k(castle, "h1g1", "e1g1"))

    def test_square_needed_only_if_every_other_square_is_bad(self):
        board, c, asked = self.card(FEN, "b2c3", "d2c3", [248] * 3, [200] * 3, [148] * 3)
        self.assertEqual((c["half"], c["status"]), ("SQUARE", "NEEDED"))  # exactly half is still a loss
        self.assertTrue(asked and all(m.to_square != chess.C3 for m in asked))
        self.assertEqual(len(asked) + 2, board.legal_moves.count())
        self.assertIn("c3에서 잡는 것은 맞지만 폰이 아니라 퀸이어야 합니다", H.words(board, c))
        # Negative controls: another square is as good, or the depths disagree.
        for other, status in (([149] * 3, "FREE"), ([148, 149, 148], "UNCLEAR"), ([148, None, 148], "HOLD")):
            board, c, _ = self.card(FEN, "b2c3", "d2c3", [248] * 3, [200] * 3, other)
            self.assertEqual(c["status"], status)
            self.assertIsNone(H.words(board, c))

    def test_piece(self):
        fen = "2r3k1/1p3ppp/p3pnb1/1qNpP3/3P1B2/QP3P2/P5PP/2R3K1 b - - 0 23"
        board, c, asked = self.card(fen, "f6e8", "f6d7", [0] * 3, [100] * 3, [-200] * 3)
        self.assertEqual((c["half"], c["status"], c["attacked"]), ("PIECE", "NEEDED", True))
        self.assertTrue(asked and all(m.from_square != chess.F6 for m in asked))
        self.assertFalse(H.told(c))  # the knight is attacked by a pawn: nothing new
        calm = "2r3k1/1p3ppp/p3pnb1/1qNp4/3P1B2/QP3P2/P5PP/2R3K1 b - - 0 23"
        board, c, _ = self.card(calm, "f6e8", "f6d7", [0] * 3, [100] * 3, [-200] * 3)
        self.assertTrue(H.told(c))
        self.assertIsNone(H.words(board, c))  # removed after reading: fits unplayed moves as often

    def test_no_choice_and_no_shared_half(self):
        check = "4k3/8/8/8/8/8/4r3/K7 w - - 0 1"
        _, c, asked = self.card(check, "a1b1", "a1b1", [0] * 3, [100] * 3, [0] * 3)
        self.assertEqual((c["status"], asked), (None, []))
        _, c, asked = self.card("k7/8/8/8/8/8/8/K7 w - - 0 1", "a1b1", "a1b2", [0] * 3, [100] * 3, [0] * 3)
        self.assertEqual((c["status"], asked), ("FORCED", []))

    def test_twin_pieces_are_named_by_square(self):
        board, c, _ = self.card("6k1/8/8/8/8/8/K7/3R3R w - - 0 1", "d1e1", "h1e1", [500] * 3, [100] * 3, [400] * 3)
        self.assertIn("e1에 두는 것은 맞지만 d1 룩이 아니라 h1 룩이어야", H.words(board, c))

    def test_measure_says_no_loss(self):
        table, old = iter([([50] * 3, ["d2c3"]), ([0, -40, -40], ["b2c3"])]), H.scores
        H.scores = lambda *a: next(table)
        try:
            self.assertEqual(H.measure(None, chess.Board(FEN), U("b2c3"))["status"], "NO_LOSS")
        finally:
            H.scores = old


if __name__ == "__main__":
    unittest.main()
