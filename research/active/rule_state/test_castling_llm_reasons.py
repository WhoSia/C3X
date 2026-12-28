import unittest

import chess

import llm_reasons as L

FEN = "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3"


class ClaimCode(unittest.TestCase):
    def test_well_formed(self):
        b = chess.Board(FEN)
        self.assertEqual(L.claim_code(b, {"side": "Black", "piece": "n", "from": "G8", "to": "f6"}), "bNg8f6")

    def test_castling_takes_rook(self):
        b = chess.Board(FEN)
        self.assertEqual(L.claim_code(b, {"side": "white", "piece": "K", "from": "e1", "to": "g1"}), "wKe1h1")

    def test_malformed(self):
        b = chess.Board(FEN)
        for bad in ({}, {"side": "w", "piece": "N", "from": "g1", "to": "f3"}, {"side": "white", "piece": "X", "from": "g1", "to": "f3"},
                    {"side": "white", "piece": "N", "from": "g9", "to": "f3"}, {"side": "white", "piece": "N", "from": "f3", "to": "f3"}):
            self.assertIsNone(L.claim_code(b, bad))


class Helpers(unittest.TestCase):
    def test_random_reply_is_stable_and_avoids(self):
        a = L.random_reply(FEN, "g8f6", set())
        self.assertEqual(a, L.random_reply(FEN, "g8f6", set()))
        self.assertNotEqual(L.random_reply(FEN, "g8f6", {a}), a)

    def test_recapture(self):
        fen = "rnbqkbnr/ppp2ppp/8/3pp3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 0 3"
        self.assertTrue(L.is_recapture(fen, "e4d5", "bQd8d5"))
        self.assertFalse(L.is_recapture(fen, "f3e5", "bQd8d5"))

    def test_san_line(self):
        self.assertEqual(L.san_line(FEN, ["g8f6", "d2d3", "f8c5"]), "3...Nf6 4.d3 Bc5")

    def test_summarize_reading(self):
        def row(b, l, c="NO_RESOLVED_EFFECT"):
            g = lambda s: {"status": s, "recapture": False, "same_move": False}
            return {"BLIND": g(b), "LINES": g(l), "CONTROL": {"status": c}}
        rows = [row("EXPLAINS", "EXPLAINS")] * 10 + [row("NO_RESOLVED_EFFECT", "EXPLAINS")] * 10 + [row("NO_RESOLVED_EFFECT", "NO_RESOLVED_EFFECT")] * 10
        s = L.summarize(rows)
        self.assertEqual(s["BLIND"]["confirmed"], 10)
        self.assertEqual(s["LINES"]["confirmed"], 20)
        self.assertEqual(s["reading"]["lines"], "helps")
        self.assertTrue(s["reading"]["usable"])
        self.assertTrue(s["reading"]["control_ok"])


if __name__ == "__main__":
    unittest.main()
