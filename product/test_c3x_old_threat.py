import unittest
from unittest import mock

import chess
import c3x_old_threat as T

U = chess.Move.from_uci
LAMB = "r4rk1/3bppbp/1q1p1np1/1p1P4/1Q2PN2/2N3P1/PP3PBP/R2R2K1 w - - 4 17"  # 17.a4 Ng4
KNIGHT = "2rbb1k1/2q2pp1/p3p1p1/1pBpP3/1Pr4P/PNP1QPP1/7R/2R3K1 w - - 0 29"  # 29.Nd2 Rxc5


class OldThreatTests(unittest.TestCase):
    def judge(self, fen, b, x, idle, best=(50, 50, 50), lost=(100, 100, 100), threat=("t",)):
        asked = []
        with mock.patch.object(T.O, "scores", lambda e, board, moves: (asked.append((board.turn, moves)), (list(idle), []))[1]), \
                mock.patch.object(T, "threat", lambda *a: threat):
            return T.judge(None, chess.Board(fen), U(b), U(x), list(best), list(lost)), asked

    def card(self, fen, b, x):
        board = chess.Board(fen)
        at = board.copy(); at.push(U(b))
        return {"fen": fen, "move": b, "san": board.san(U(b)), "reply": x, "reply_san": at.san(U(x)), "status": "ONLY"}

    def test_standing_threat(self):
        got, asked = self.judge(LAMB, "a2a4", "f6g4", (30, 30, 30))
        self.assertEqual((got["status"], got["sign"]), ("STOOD", "PREPARES"))  # exactly 80 cp is enough
        self.assertEqual(asked, [(chess.BLACK, [U("f6g4")])])
        self.assertEqual(T.words(self.card(LAMB, "a2a4", "f6g4"), got), "Ng4는 이 수를 두기 전부터 위협이었는데, a4는 그 위협을 막지 못합니다")

    def test_a_good_move_that_threatens_nothing_is_no_threat(self):
        got, _ = self.judge(LAMB, "a2a4", "f6g4", (200, 200, 200), threat=None)
        self.assertEqual((got["status"], got["sign"]), ("STOOD", None))
        self.assertIsNone(T.words(self.card(LAMB, "a2a4", "f6g4"), got))

    def test_half_of_a_large_loss_and_the_depths(self):
        for idle, lost, status in (((30, 29, 30), (100,) * 3, "UNCLEAR"), ((29,) * 3, (100,) * 3, "NEW"), ((149,) * 3, (400,) * 3, "NEW"), ((150,) * 3, (400,) * 3, "STOOD"), ((30, None, 30), (100,) * 3, "HOLD")):
            self.assertEqual(self.judge(LAMB, "a2a4", "f6g4", idle, lost=lost)[0]["status"], status)

    def test_new_threat_needs_a_visible_cause(self):
        got, _ = self.judge(KNIGHT, "b3d2", "c4c5", (-90,) * 3)
        self.assertEqual((got["status"], got["sign"]), ("NEW", "UNGUARDED"))
        self.assertIn("b3의 나이트가 c5를 지키고 있었습니다", T.words(self.card(KNIGHT, "b3d2", "c4c5"), got))
        got, _ = self.judge(LAMB, "a2a4", "f6g4", (-90,) * 3)
        self.assertEqual((got["status"], got["sign"]), ("NEW", None))
        self.assertIsNone(T.words(self.card(LAMB, "a2a4", "f6g4"), got))

    def test_opened_line_is_impossible_before(self):
        fen = "4r1k1/8/8/8/8/8/4N3/4K2R w - - 0 1"
        pinned = "3r2k1/8/8/8/3N4/8/8/3QK3 w - - 0 1"
        got, asked = self.judge(pinned, "d4f3", "d8d1", (0,) * 3)
        self.assertEqual((got["status"], got["legal"], got["sign"], asked), ("NEW", False, "OPENED", []))
        self.assertIn("나이트가 비키면서 길이 열렸습니다", T.words(self.card(pinned, "d4f3", "d8d1"), got))
        self.assertIsNone(T.how(chess.Board(fen), U("h1h2"), U("e8e2")))

    def test_nothing_to_ask(self):
        self.assertEqual(self.judge(LAMB, "g2h3", "d7h3", (0,) * 3)[0]["status"], "TAKEN")
        self.assertEqual(self.judge(LAMB, "c3b5", "d7b5", (0,) * 3)[0]["status"], "TRADE")
        self.assertEqual(self.judge(LAMB, "f4g6", "d7a4", (0,) * 3)[0]["status"], "NEW")
        check = "4k3/8/8/8/8/8/4r3/R3K3 w - - 0 1"
        self.assertEqual(self.judge(check, "e1d1", "e2h2", (0,) * 3)[0]["status"], "CHECK")
        passant = "4k3/8/8/8/3p4/8/4P3/4K3 w - - 0 1"
        self.assertEqual(self.judge(passant, "e2e4", "d4e3", (0,) * 3)[0]["status"], "TAKEN")

    def test_words_need_a_loss(self):
        got = {"status": "STOOD", "sign": "TAKES"}
        self.assertIsNone(T.words({**self.card(LAMB, "a2a4", "f6g4"), "status": "UNCLEAR"}, got))
        self.assertIsNone(T.words(self.card(LAMB, "a2a4", "f6g4"), None))


if __name__ == "__main__":
    unittest.main()
