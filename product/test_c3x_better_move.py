import unittest

import chess
import chess.engine

import c3x_better_move as B

M = chess.Move.from_uci


class BetterMoveTests(unittest.TestCase):
    def stop(self, fen, a, x):
        got = B.stopped(chess.Board(fen), M(a), M(x))
        return got and (got[0], [chess.square_name(s) for s in got[1]])

    def test_a_guarded_square_keeps_the_king_out(self):
        fen = "8/6kp/2r1p3/p5P1/2B5/P7/5K2/R7 w - - 0 42"
        self.assertEqual(self.stop(fen, "c4d3", "g7g6"), ("GUARDED", ["d3"]))
        self.assertIsNone(self.stop(fen, "c4e2", "g7g6"))

    def test_taken_closed_pinned_check(self):
        self.assertEqual(self.stop("4k3/8/8/3n4/8/8/3R4/4K3 w - - 0 1", "d2d5", "d5e3")[0], "PIECE_TAKEN")
        self.assertEqual(self.stop("4k3/8/8/r7/8/2N5/8/4K3 w - - 0 1", "c3b5", "a5e5")[0], "WAY_CLOSED")
        self.assertEqual(self.stop("4k3/4n3/8/8/8/8/8/R3K3 w - - 0 1", "a1a8", "e7d5")[0], "CHECK")
        self.assertEqual(self.stop("4k3/4r3/8/8/8/8/R7/3K4 w - - 0 1", "a2e2", "e7d7")[0], "PINNED")

    def test_a_target_that_left(self):
        # Evergreen Game after 15.Ne4: 15...d2 leaves the square where Bxd3 would take.
        fen = "1r2k2r/pbppnppp/1bn3q1/4P3/Q1B1N3/B1Pp1N2/P4PPP/R3R1K1 b k - 0 15"
        board = chess.Board(fen)
        self.assertEqual(B.missed(board, M("d3d2"), M("g6f5"), M("c4d3")), ("TARGET_GONE", [chess.D3]))
        self.assertIsNone(B.missed(board, M("e8g8"), M("g6f5"), M("c4d3")))
        text = B.words({"status": "EXPLAINED", "fen": fen, "better": "d3d2", "worse": "g6f5", "san": ["d2", "Qf5"],
                        "reason": {"uci": "c4d3", "san": "Bxd3", "how": {"kind": "TARGET_GONE", "squares": ["d3"], "reply": None}}})
        self.assertEqual(text, "Qf5에는 **Bxd3**이 걸립니다. 지키는 기물이 없는 폰을 잡습니다. d2라면 폰이 먼저 d3에서 비켜나 잡히지 않습니다.")

    def test_a_counter_threat_is_told_as_one(self):
        text = B.words({"status": "EXPLAINED", "fen": "1r4k1/q2bppbp/3p2p1/3P4/2N1P1n1/Br4P1/4QPBP/3RR1K1 w - - 2 26", "better": "h2h3", "worse": "a3c1", "san": ["h3", "Bc1"],
                        "reason": {"uci": "g7d4", "san": "Bd4", "how": {"kind": "ANSWERED", "squares": ["h3"], "reply": "hxg4"}}})
        self.assertEqual(text, "Bc1에는 **Bd4**가 좋은 응수가 됩니다. h3라면 h3 폰이 g4 나이트를 노리므로 그 수를 둘 틈이 없습니다. 두면 hxg4로 잡힙니다.")

    def test_the_reply_says_what_it_threatens(self):
        card = {"status": "EXPLAINED", "fen": "r1bqkbnr/pppp1ppp/2n5/8/4p3/3P4/PPPQPPPP/RNB1KBNR w KQkq - 0 4", "better": "d3e4", "worse": "g1f3", "san": ["dxe4", "Nf3"],
                "reason": {"uci": "c6d4", "san": "Nd4", "how": None}}
        threat = {"kind": "THREAT", "san": "exf3", "uci": "e4f3", "fen": "r1bqkbnr/pppp1ppp/8/8/3np3/3P1N2/PPPQPPPP/RNB1KB1R b KQkq - 2 5", "link": None}
        self.assertEqual(B.words({**card, "serves": threat}), "Nf3에는 **Nd4**가 좋은 응수가 됩니다. 다음에 exf3을 노립니다 (f3 나이트 잡기).")
        for silent in ({"kind": "TAKES", "piece": "폰", "points": 1}, {"kind": None}, None):
            self.assertEqual(B.words({**card, "serves": silent}), "Nf3에는 **Nd4**가 좋은 응수가 됩니다.")
        self.assertIsNone(B.serves(None, {"status": "NO_REPLY_FOUND"}))

    def test_a_recapture_is_never_wanted(self):
        class Engine:
            """Always proposes the first two of a fixed list that are legal."""
            def analyse(self, board, limit, multipv=1, game=None):
                score = chess.engine.PovScore(chess.engine.Cp(0), board.turn)
                return [{"pv": [m], "score": score} for m in map(M, ("f3d4", "d1d4", "f1c4", "b1c3")) if m in board.legal_moves][:multipv]
        board = chess.Board("r1bqkbnr/pppp1ppp/2n5/4p3/3PP3/5N2/PPP2PPP/RNBQKB1R b KQkq - 0 3")
        got = {m.uci() for m, _ in B.wanted(Engine(), board, M("g8f6"), M("e5d4")).values()}
        self.assertEqual(got, {"f1c4", "b1c3"})

    def test_words(self):
        card = {"status": "EXPLAINED", "fen": "8/6kp/2r1p3/p5P1/2B5/P7/5K2/R7 w - - 0 42", "better": "c4d3", "worse": "c4e2", "san": ["Bd3", "Be2"],
                "reason": {"uci": "g7g6", "san": "Kg6", "how": {"kind": "GUARDED", "squares": ["d3"], "reply": None}}}
        self.assertEqual(B.words(card), "Be2에는 **Kg6**이 좋은 응수가 됩니다. Bd3라면 d3 비숍이 g6을 지켜 킹이 들어올 수 없습니다.")
        card["reason"]["how"] = None
        self.assertEqual(B.words(card), "Be2에는 **Kg6**이 좋은 응수가 됩니다.")
        self.assertIsNone(B.words({"status": "NO_REPLY_FOUND"}))


if __name__ == "__main__":
    unittest.main()
