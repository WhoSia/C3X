import unittest

import chess
import only_reply as W

O = W.O


def row(status="ONLY", look="QUIET", found="PUNISHES", seen=3, loss=100, elo=2300, second=None):
    return {"status": status, "look": look, "found": found, "seen": seen, "loss_cp": [loss] * 3, "elo": elo, **({"second_engine": second} if second else {})}


def many(n, hits, **k):
    """n rows with the hits spread evenly over both halves of loss and Elo."""
    return [row(found="PUNISHES" if i < hits else "FAILS", loss=100 + 100 * (i % 2), elo=2200 + 200 * (i // 2 % 2), **k) for i in range(n)]


class OnlyReplyTests(unittest.TestCase):
    def card(self, best, first, second):
        """measure() with given scores: A for the mover, best and second reply for the opponent."""
        table = iter([(best, ["g1f3"]), (first, ["d8h4"]), (first, ["d8h4"]), (second, ["b8c6"])])
        old, O.scores = O.scores, lambda *a: next(table)
        try:
            board = chess.Board("rnbqkbnr/pppp1ppp/8/4p3/8/5P2/PPPPP1PP/RNBQKBNR w KQkq - 0 2")
            return O.measure(None, board, chess.Move.from_uci("g2g4"))
        finally:
            O.scores = old

    def test_only_several_unclear(self):
        got = self.card([0] * 3, [200] * 3, [99] * 3)
        self.assertEqual((got["status"], got["look"]), ("ONLY", "FORCING"))
        self.assertIn("바로 Qh4#로 받아야", O.words(got))
        self.assertIsNone(O.words(got, "b8c6"))
        self.assertEqual(O.words(got, "d8h4"), O.words(got))
        self.assertEqual(self.card([0] * 3, [200] * 3, [100] * 3)["status"], "SEVERAL")
        self.assertEqual(self.card([0] * 3, [200] * 3, [99, 100, 99])["status"], "UNCLEAR")
        self.assertEqual(self.card([0] * 3, [200, 79, 200], [0] * 3)["status"], "NO_LOSS")
        self.assertEqual(self.card([0, None, 0], [200] * 3, [0] * 3)["status"], "HOLD")

    def test_no_sentence_for_a_recapture_or_several(self):
        self.assertIsNone(O.words({"status": "ONLY", "look": "RECAPTURE", "reply_san": "Qxd7"}))
        self.assertIsNone(O.words({"status": "ONLY", "look": "FORCING", "trade": True, "reply_san": "Nxe4"}))
        self.assertIsNone(O.words({"status": "SEVERAL", "look": "QUIET", "reply_san": "Qd7"}))

    def test_looks(self):
        b = chess.Board("r1bqkbnr/pppp1ppp/2n5/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 2 3")
        look = lambda m, r: O.look(b, chess.Move.from_uci(m), chess.Move.from_uci(r))
        self.assertEqual([look("b5c6", "d7c6"), look("b5a4", "a7a6"), look("f3e5", "c6e5"), look("f3g5", "d8g5")], ["RECAPTURE", "QUIET", "RECAPTURE", "FORCING"])
        self.assertEqual([look("d2d3", "c6d4"), look("f3g5", "h7h6"), look("f3g5", "f7f6")], ["QUIET"] * 3)
        self.assertEqual(O.look(chess.Board("4k3/8/8/3n4/8/8/R7/4K3 w - - 0 1"), chess.Move.from_uci("a2a5"), chess.Move.from_uci("d5c7")), "ESCAPE")
        self.assertEqual(O.look(chess.Board("4k3/8/8/3n4/8/8/R7/4K3 w - - 0 1"), chess.Move.from_uci("a2a5"), chess.Move.from_uci("e8d7")), "QUIET")
        self.assertEqual(O.look(chess.Board("4k3/8/8/3n4/8/8/R7/4K3 w - - 0 1"), chess.Move.from_uci("a2a8"), chess.Move.from_uci("e8d7")), "ESCAPE")

    def test_quiet_verdicts(self):
        easy = many(100, 80, look="FORCING")
        self.assertEqual(W.contrast(easy, many(100, 50))["verdict"], "HARD")
        self.assertEqual(W.contrast(easy, many(59, 10))["verdict"], "HOLD")
        self.assertEqual(W.contrast(many(1000, 800), many(1000, 800))["verdict"], "EQUAL")
        # The other direction is no evidence that quiet replies are hard.
        self.assertEqual(W.contrast(many(100, 50), easy)["verdict"], "NOT_SHOWN")

    def test_unclear_answers_are_not_counted(self):
        self.assertEqual(W.rate([row(), row(found="FAILS"), row(found="UNCLEAR")]), (1, 2))

    def test_trust_needs_the_second_engine(self):
        yes, no = {"asked": True, "yes": True}, {"asked": True, "yes": False}
        rows = many(100, 50, second=yes) + many(200, 100, status="SEVERAL")
        self.assertEqual([W.summary(rows)[k] for k in ("use", "trust")], ["USEFUL", "TRUST"])
        rows = many(100, 50, second=no) + many(200, 100, status="SEVERAL")
        self.assertEqual(W.summary(rows)["trust"], "NOT_TRUSTED")
        self.assertEqual(W.summary(rows[:299])["use"], "HOLD")
        self.assertEqual(W.summary(many(300, 100, look="RECAPTURE"))["use"], "MARGINAL")

    def test_the_elo_is_that_of_the_opponent(self):
        text = '[White "A"]\n[Black "B"]\n[WhiteElo "2000"]\n[BlackElo "2500"]\n\n' + "1. Nf3 Nf6 2. Ng1 Ng8 " * 1 + " ".join(f"{i}. {w} {b}" for i, (w, b) in enumerate([("Nf3", "Nf6"), ("Ng1", "Ng8")] * 8, 3)) + " *"
        g = W.parse(text)
        self.assertEqual((g["elo"][chess.WHITE], g["elo"][chess.BLACK]), (2500, 2000))


if __name__ == "__main__":
    unittest.main()
