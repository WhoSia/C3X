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

    def test_taking_back_and_leaving_check_are_no_point(self):
        class Session:
            def __enter__(self): return None, None
            def __exit__(self, *a): return False
        real, P.threat = P.threat, lambda engine, at, x: None
        try:
            told = lambda fen, line: [c[1].uci() for c in P.candidates(lambda moves=(): Session(), chess.Board(fen), M(line[0]), line, 0)]
            self.assertEqual(told("6k1/8/5p2/8/8/5N1n/8/6K1 b - - 0 1", ["h3g5", "f3g5", "f6g5"]), [])
            self.assertEqual(told("6k1/8/8/8/8/8/7r/R5K1 b - - 0 1", ["h2h7", "a1a8", "g8g7"]), [])
            self.assertEqual(told("6k1/8/8/8/8/8/7r/R5K1 b - - 0 1", ["h2h7", "a1a2", "g8g7"]), ["g8g7"])
        finally:
            P.threat = real

    def test_the_second_move_gets_its_tactic(self):
        # The knight is given up for the fork: 27...Na3+ 28.bxa3 Nc3+.
        got = {"kind": "NEXT", "san": "Nc3+", "uci": "a4c3", "fen": "1rr3k1/6pp/p2p1p1P/3P4/nq2Q1P1/PN1B1P2/P7/1KB4R b - - 0 28", "link": None}
        self.assertEqual(P.words(got, None, None), "뒤따르는 Nc3+까지 있어야 통합니다. Nc3+는 b1 킹과 e4 퀸을 함께 공격합니다")
        got = {"kind": "THREAT", "san": "Qxf7#", "uci": "f8f7", "fen": "5Q2/3b1pR1/3pk3/p1q1p3/1p2P3/nP3P2/7P/3NK3 w - - 1 38", "link": "SQUARE_COVERED"}
        self.assertEqual(P.words(got, None, None), "f7을 받쳐 다음에 Qxf7#를 노립니다 (외통)")
        got = {"kind": "THREAT", "san": "h1=R", "uci": "h2h1r", "fen": "6k1/8/8/8/8/8/7p/K7 b - - 0 1", "link": "SAME_PIECE"}
        self.assertEqual(P.words(got, None, None), "다음에 폰의 승격을 노립니다")


if __name__ == "__main__":
    unittest.main()
