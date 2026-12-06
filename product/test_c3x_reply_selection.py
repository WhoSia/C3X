import unittest
import chess
from c3x_reply_selection import rank_replies

B5 = "r1bqr1k1/pp1n1pbp/2p2np1/3p4/3Pp3/1PN1P1P1/PBPNQPBP/2KR3R b - - 1 11"

class ReplyRankingTests(unittest.TestCase):
    def test_complete_and_deterministic(self):
        b = chess.Board(B5)
        rows = rank_replies(b,"b7b5","b5b4","c3",chess.KNIGHT)
        child = b.copy(); child.push_uci("b7b5")
        self.assertEqual({r["reply"] for r in rows},{m.uci() for m in child.legal_moves})
        self.assertEqual(len(rows),39)
        self.assertEqual(rows,rank_replies(b,"b7b5","b5b4","c3",chess.KNIGHT))
        self.assertEqual(b.fen(),B5)
        self.assertEqual(rows[0]["features"][0],1)

    def test_exclusion_and_validation(self):
        b=chess.Board(B5)
        rows=rank_replies(b,"b7b5","b5b4","c3",chess.KNIGHT,["h2h3"])
        self.assertEqual(len(rows),38)
        self.assertNotIn("h2h3",[x["reply"] for x in rows])
        with self.assertRaises(ValueError):
            rank_replies(b,"b7b5","b5b4","c3",chess.KNIGHT,["0000"])

    def test_terminal_candidate(self):
        b=chess.Board()
        for u in ["f2f3","e7e5","g2g4"]: b.push_uci(u)
        self.assertEqual(rank_replies(b,"d8h4","h4h2","g2",chess.PAWN),[])

if __name__=="__main__":
    unittest.main()
