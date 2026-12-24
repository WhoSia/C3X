import unittest

import chess

import c3x_reply_purpose as P

M = chess.Move.from_uci


class ReplyPurposeTests(unittest.TestCase):
    def test_links_come_from_the_board(self):
        def link(fen, x, t, reply=None):
            at = chess.Board(fen)
            on = P.after(at, M(x), M(reply)) if reply else P.passed(P.after(at, M(x)))
            return P.link(at, M(x), M(t), on)
        self.assertEqual(link("6k1/8/8/4r3/8/8/6P1/K7 b - - 0 1", "e5g5", "g5g2"), "SAME_PIECE")
        self.assertEqual(link("6k1/8/8/4b3/3n4/2R5/8/7K b - - 0 1", "d4f5", "e5c3"), "LINE_OPENED")
        self.assertEqual(link("6k1/3q4/8/8/8/5N2/8/3Q2BK b - - 0 1", "g8h8", "d7d1"), None)
        self.assertEqual(link("6k1/q7/8/4p3/3N4/5N2/1B6/6K1 b - - 0 1", "e5d4", "a7g1"), None)
        self.assertEqual(link("6k1/8/8/6q1/8/7n/6P1/6K1 b - - 0 1", "h3f4", "g5g2"), "SQUARE_COVERED")
        self.assertEqual(link("4r1k1/6b1/8/8/8/2N5/4R3/6K1 b - - 0 1", "g7c3", "e8e2"), "GUARD_TAKEN")

    def test_a_capture_that_is_taken_back_keeps_nothing(self):
        at = chess.Board("6k1/8/4p3/3p4/4P3/8/8/6K1 w - - 0 1")
        self.assertIsNone(P.keeps(at, M("e4d5"), ["e4d5", "e6d5"]))
        at = chess.Board("6k1/8/8/3p4/4P3/8/8/6K1 w - - 0 1")
        self.assertEqual(P.keeps(at, M("e4d5"), ["e4d5", "g8f7", "g1f2"]), 1)
        self.assertIsNone(P.keeps(at, M("g1f2"), ["g1f2", "d5e4"]))

    def test_only_a_ban_that_restores_the_move_is_told(self):
        board, line = chess.Board("6k1/8/8/4r3/8/8/P5P1/K7 w - - 0 1"), ["a2a3", "e5g5", "a3a4", "g5g2"]
        real = P.threat
        P.threat = lambda engine, at, x: None
        try:
            class Session:
                def __enter__(self): return None, None
                def __exit__(self, *a): return False
            ask = lambda yes: P.purpose(lambda moves=(): Session(), board, M("a2a3"), line, 1, {}, (), closes=lambda codes: {"yes": yes, "left_cp": []})
            self.assertIsNone(ask(False)["kind"])
            self.assertEqual(len(ask(False)["tried"]), 1)
            got = ask(True)
        finally:
            P.threat = real
        self.assertEqual((got["kind"], got["san"], got["link"]), ("NEXT", "Rxg2", "SAME_PIECE"))
        self.assertEqual(P.words(got, None, None), "뒤따르는 Rxg2까지 있어야 통합니다")
        self.assertIsNone(P.words({"kind": None}, None, None))


if __name__ == "__main__":
    unittest.main()
